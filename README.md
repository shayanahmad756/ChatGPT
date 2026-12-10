# ChatGPT

A conversational assistant powered by LangGraph and Groq, with a React + Vite frontend connected to a FastAPI backend. The existing Streamlit app remains available during the transition.

## Features

- Chat interface built with React and Vite
- FastAPI chat API with streamed replies
- Saved conversations backed by the existing SQLite chat history
- Temporary chats that are not persisted
- DuckDuckGo search with five-minute in-memory result caching
- Existing Streamlit chat interface during migration
- Word-by-word replies
- Conversation memory that survives restarts
- Multiple conversations, separated by chat name
- Optional execution tracing with LangSmith

## Tech stack

| Part | Tool |
|---|---|
| Workflow | LangGraph |
| Model | `openai/gpt-oss-120b` on Groq |
| Frontend | React + Vite |
| API | FastAPI |
| Existing frontend | Streamlit |
| Memory | SQLite |
| Tracing | LangSmith |

## Screenshots

### Chat interface

<img width="959" height="441" alt="image" src="https://github.com/user-attachments/assets/0427045d-82dd-4b8d-9898-49f86fbce98d" />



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

## React + FastAPI application

Start the API from the project root:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open the Vite URL shown in the terminal (usually http://localhost:5173). The frontend proxies API requests to `http://127.0.0.1:8000`.

From the `frontend` directory, build the frontend for production with:

```powershell
npm.cmd run build
```

Run the backend tests from the project root with:

```powershell
python -m unittest discover -s backend/tests -v
```

## Existing Streamlit app

The Streamlit app remains available while the React frontend and API are being integrated.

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
├── backend/
│   ├── app/
│   │   ├── controllers/  # FastAPI route handlers
│   │   ├── core/         # Configuration and environment
│   │   ├── models/       # Request and response schemas
│   │   ├── repositories/ # LangGraph checkpoint access
│   │   ├── services/     # Chat orchestration and graph
│   │   └── main.py       # FastAPI application
│   └── tests/
├── frontend/             # React + Vite application
├── api.py                # Compatibility entry point
├── app.py                # Existing Streamlit frontend
├── chatbot.py            # Compatibility exports and CLI
├── requirements.txt      # Python dependencies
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
