# LangGraph Chatbot

A chatbot built with LangGraph and Streamlit, powered by the Groq API. Replies appear word by word, and conversations are saved locally in SQLite.

## Features

- Chat interface built with Streamlit
- Word-by-word replies
- Conversation memory that survives restarts
- Multiple conversations, separated by chat name
- Optional execution tracing with LangSmith

## Tech stack

| Part | Tool |
|---|---|
| Workflow | LangGraph |
| Model | `openai/gpt-oss-120b` on Groq |
| Frontend | Streamlit |
| Memory | SQLite |
| Tracing | LangSmith |

## Screenshots

### Chat interface

<img width="959" height="437" alt="image" src="https://github.com/user-attachments/assets/6ffbb030-d8db-49d1-8f17-ea5fdb0136f7" />


### Conversation memory
<img width="959" height="434" alt="image" src="https://github.com/user-attachments/assets/cc8f19f7-accc-464f-a3cd-9ec51ff88948" />


## Getting started

### Prerequisites

- Python 3.10 or newer
- Git
- A Groq API key
- A LangSmith API key (optional)

### Installation (Windows PowerShell)

```powershell
git clone https://github.com/YOUR_USERNAME/langgraph-chatbot.git
cd langgraph-chatbot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configuration

Create a file named `.env` in the project folder:

```
GROQ_API_KEY=your_groq_key

# Optional: LangSmith tracing
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_key
LANGSMITH_PROJECT=langgraph-chatbot
```

Leave out the LangSmith lines if you don't want tracing. Never commit this file.

## Usage

Run the web app:

```powershell
python -m streamlit run app.py
```

Then open http://localhost:8501.

Or chat in the terminal (type `exit` to quit):

```powershell
python chatbot.py
```

## Project structure

```
langgraph-chatbot/
├── app.py             # Streamlit frontend
├── chatbot.py         # LangGraph backend and memory
├── requirements.txt   # Dependencies
├── screenshots/       # Images used in this README
├── .gitignore
└── README.md
```

## How it works

```
START → chat → END
```

The `chat` node sends the conversation history to the model. LangGraph saves each conversation to `chat_memory.db`, identified by its chat name.

## Limitations

- The full history is sent with every message, so very long chats can hit token limits.
- There is no user login. Anyone using the app can open any chat name.
