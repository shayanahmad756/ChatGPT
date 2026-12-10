"""Compatibility exports for the existing Streamlit app and CLI."""

from backend.app.services.graph_service import (
    builder,
    chat,
    close_checkpointer_connection,
    graph,
    llm,
    temporary_graph,
    tools,
    web_search,
)

__all__ = [
    "builder",
    "chat",
    "close_checkpointer_connection",
    "graph",
    "llm",
    "temporary_graph",
    "tools",
    "web_search",
]


if __name__ == "__main__":
    config = {"configurable": {"thread_id": "chat-1"}}
    while True:
        text = input("You: ").strip()
        if text.lower() in ("exit", "quit", "bye"):
            break
        if text:
            result = graph.invoke({"messages": [("user", text)]}, config)
            print("Bot:", result["messages"][-1].content)