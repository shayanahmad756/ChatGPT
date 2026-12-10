import logging
import sqlite3
import threading
import time
from collections import OrderedDict
from datetime import date
from typing import Any

from ddgs import DDGS
from ddgs.exceptions import DDGSException, TimeoutException
from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from backend.app.core.config import PROJECT_ROOT

logger = logging.getLogger(__name__)
DDGS_TIMEOUT_SECONDS = 6
DDGS_MAX_RESULTS = 3
DDGS_MAX_SNIPPET_CHARS = 500
SEARCH_CACHE_TTL_SECONDS = 300
SEARCH_CACHE_MAX_ENTRIES = 128
_search_cache: OrderedDict[str, tuple[float, str]] = OrderedDict()
_search_cache_lock = threading.Lock()


@tool
def web_search(query: str) -> str:
    """Search the web for current or recent information."""
    cache_key = " ".join(query.casefold().split())
    if not cache_key:
        return "A search query is required."

    cached_result = _get_cached_search(cache_key)
    if cached_result is not None:
        return cached_result

    result, cacheable = _run_search(query)
    if cacheable:
        _cache_search(cache_key, result)
    return result


def _run_search(query: str) -> tuple[str, bool]:
    try:
        results = _ddgs_search(query)
    except Exception as error:
        if not _is_transient_search_error(error):
            return _search_failure(error)
        logger.warning("DuckDuckGo search hit a transient error; retrying once.")
        try:
            results = _ddgs_search(query)
        except Exception as retry_error:
            return _search_failure(retry_error)

    if not results:
        return "No search results were found.", False

    formatted_results = "\n\n".join(
        f"{result.get('title', '')}\n"
        f"{result.get('href', '')}\n"
        f"{str(result.get('body', ''))[:DDGS_MAX_SNIPPET_CHARS]}"
        for result in results[:DDGS_MAX_RESULTS]
    )
    return formatted_results, True


def _ddgs_search(query: str) -> list[dict[str, Any]]:
    return DDGS(timeout=DDGS_TIMEOUT_SECONDS).text(
        query,
        max_results=DDGS_MAX_RESULTS,
    )


def _is_transient_search_error(error: Exception) -> bool:
    pending: list[BaseException] = [error]
    visited: set[int] = set()
    transient_error_names = {
        "ConnectError",
        "ConnectionError",
        "DNSError",
        "DNSTimeoutError",
        "TimeoutError",
    }

    while pending:
        current = pending.pop()
        if id(current) in visited:
            continue
        visited.add(id(current))

        if isinstance(current, (TimeoutException, TimeoutError, ConnectionError)):
            return True
        if type(current).__name__ in transient_error_names:
            return True

        if current.__cause__ is not None:
            pending.append(current.__cause__)
        if current.__context__ is not None:
            pending.append(current.__context__)
        pending.extend(
            argument
            for argument in current.args
            if isinstance(argument, BaseException)
        )

    return False


def _search_failure(error: Exception) -> tuple[str, bool]:
    if isinstance(error, DDGSException) and "no results found" in str(error).casefold():
        return "No search results were found.", False
    logger.error("DuckDuckGo search failed (%s).", type(error).__name__)
    return f"Search failed: {error}", False


def _get_cached_search(cache_key: str) -> str | None:
    now = time.monotonic()
    with _search_cache_lock:
        cached = _search_cache.get(cache_key)
        if cached is None:
            return None
        expires_at, result = cached
        if expires_at <= now:
            del _search_cache[cache_key]
            return None
        _search_cache.move_to_end(cache_key)
        return result


def _cache_search(cache_key: str, result: str) -> None:
    expires_at = time.monotonic() + SEARCH_CACHE_TTL_SECONDS
    with _search_cache_lock:
        _search_cache[cache_key] = (expires_at, result)
        _search_cache.move_to_end(cache_key)
        while len(_search_cache) > SEARCH_CACHE_MAX_ENTRIES:
            _search_cache.popitem(last=False)


tools = [web_search]
llm = ChatGroq(model="openai/gpt-oss-120b").bind_tools(tools)


def chat(state: MessagesState):
    system = SystemMessage(
        f"Today is {date.today()}. Use web_search for current information. "
        "Use one concise search query per answer and do not launch duplicate searches."
    )
    response = llm.invoke([system] + state["messages"])
    return {"messages": [response]}


builder = StateGraph(MessagesState)
builder.add_node("chat", chat)
builder.add_node("tools", ToolNode(tools))
builder.add_edge(START, "chat")
builder.add_conditional_edges("chat", tools_condition)
builder.add_edge("tools", "chat")

# Keep using the existing project-root database when the code lives in this package.
db_path = PROJECT_ROOT / "chat_memory.db"
connection = sqlite3.connect(db_path, check_same_thread=False)
graph = builder.compile(checkpointer=SqliteSaver(connection))
temporary_graph = builder.compile()


def close_checkpointer_connection() -> None:
    connection.close()
