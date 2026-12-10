import sqlite3
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, MessagesState, START, END

load_dotenv()  # Groq and LangSmith keys from .env

llm = ChatGroq(model="openai/gpt-oss-120b")


def chat(state: MessagesState):
    # state["messages"] holds the whole conversation so far
    response = llm.invoke(state["messages"])
    return {"messages": [response]}  # added to the history, not replacing it


builder = StateGraph(MessagesState)
builder.add_node("chat", chat)
builder.add_edge(START, "chat")
builder.add_edge("chat", END)

# The database file is created next to this script
db_path = Path(__file__).with_name("chat_memory.db")
connection = sqlite3.connect(db_path, check_same_thread=False)
graph = builder.compile(checkpointer=SqliteSaver(connection))


if __name__ == "__main__":
    config = {"configurable": {"thread_id": "chat-1"}}
    while True:
        text = input("You: ").strip()
        if text.lower() in ("exit", "quit", "bye"):
            break
        if text:
            result = graph.invoke({"messages": [("user", text)]}, config)
            print("Bot:", result["messages"][-1].content)