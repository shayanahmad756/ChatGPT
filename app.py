import re
import time

import streamlit as st

from chatbot import graph  # the backend

st.title("My LangGraph chatbot")

# Each chat name is a separate saved conversation
thread_id = st.sidebar.text_input("Chat name", value="chat-1")
config = {"configurable": {"thread_id": thread_id}}

# Load the saved messages from SQLite
for message in graph.get_state(config).values.get("messages", []):
    role = "user" if message.type == "human" else "assistant"
    with st.chat_message(role):
        st.markdown(message.content)

if text := st.chat_input("Type your message"):
    with st.chat_message("user"):
        st.markdown(text)

    with st.chat_message("assistant"):
        def stream_reply():
            new_input = {"messages": [("user", text)]}
            for chunk, _ in graph.stream(new_input, config, stream_mode="messages"):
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