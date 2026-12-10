import re
import time
import uuid

import streamlit as st

from chatbot import graph  # the backend

st.set_page_config(page_title="ChaiGPT", page_icon="☕")
st.title("ChaiGPT")

def new_chat():
    st.session_state.thread_id = f"chat-{uuid.uuid4().hex[:8]}"


def saved_chats():
    # every thread_id stored in SQLite, most recently used first
    ids = (c.config["configurable"]["thread_id"] for c in graph.checkpointer.list(None))
    return list(dict.fromkeys(ids))


def chat_title(chat_id):
    state = graph.get_state({"configurable": {"thread_id": chat_id}})
    for message in state.values.get("messages", []):
        if message.type == "human":
            return message.content[:30]  # the first question
    return chat_id


if "thread_id" not in st.session_state:
    chats = saved_chats()
    if chats:
        st.session_state.thread_id = chats[0]  # reopen the latest chat
    else:
        new_chat()

st.sidebar.button("➕ New chat", on_click=new_chat, use_container_width=True)
sidebar_list = st.sidebar.container()  # filled at the end of the script

config = {"configurable": {"thread_id": st.session_state.thread_id}}


def describe(call):
    if call["name"] == "web_search":
        return f"🔎 Searched the web: {call['args'].get('query', '')}"
    return f"🛠️ Used tool: {call['name']}"


# Load the saved messages from SQLite
used = []  # tools used since the last answer
for message in graph.get_state(config).values.get("messages", []):
    if message.type == "human":
        used = []
        with st.chat_message("user"):
            st.markdown(message.content)
    elif message.type == "ai":
        used += [describe(call) for call in message.tool_calls]
        if message.content:
            with st.chat_message("assistant"):
                for line in used:
                    st.caption(line)
                st.markdown(message.content)
            used = []

if text := st.chat_input("Type your message"):
    with st.chat_message("user"):
        st.markdown(text)

    with st.chat_message("assistant"):
        tool_area = st.container()  # tool activity appears above the answer

        def stream_reply():
            new_input = {"messages": [("user", text)]}
            boxes = {}
            for mode, data in graph.stream(
                new_input, config, stream_mode=["updates", "messages"]
            ):
                if mode == "updates":
                    # the model asked for a tool: show it before it runs
                    for message in data.get("chat", {}).get("messages", []):
                        for call in message.tool_calls:
                            boxes[call["id"]] = tool_area.status(describe(call))
                    # the tool finished: mark it done
                    for message in data.get("tools", {}).get("messages", []):
                        if box := boxes.get(message.tool_call_id):
                            box.write(message.content[:500] + "...")
                            box.update(state="complete")
                    continue

                chunk, metadata = data
                if metadata["langgraph_node"] != "chat":
                    continue  # skip raw search results
                # split into words, keeping spaces and new lines
                for word in re.split(r"(\s+)", chunk.content):
                    if word:
                        yield word
                        if not word.isspace():
                            time.sleep(0.05)  # bigger number = slower typing

        try:
            st.write_stream(stream_reply)
        except Exception as error:
            st.error(f"Could not get a reply: {error}")

# Drawn last, so a brand new chat appears right after its first reply
with sidebar_list:
    st.caption("Your chats")
    for chat_id in saved_chats():
        current = chat_id == st.session_state.thread_id
        st.button(
            chat_title(chat_id),
            key=chat_id,
            type="primary" if current else "secondary",
            use_container_width=True,
            on_click=st.session_state.update,
            kwargs={"thread_id": chat_id},
        )