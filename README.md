# NexusAI — Intelligent AI Coding Agent App

NexusAI is a modern, premium AI agent web application designed for coding, research, file management, and terminal operations. It combines the sleek chat interface of **ChatGPT**, the full-featured code editor experience of **VS Code**, and an **autonomous AI research agent** powered by **NVIDIA Nemotron** and **LangGraph**.

---

## 🌟 Key Features

- **3-Panel Layout**:
  - **Left Sidebar**: Chat history, projects management, and project file tree.
  - **Center Chat Area**: Markdown responses with syntax highlighting, streaming AI output, agent activity panel, prompt chips, file attachment.
  - **Right Code Editor**: CodeMirror 6 code editor with tabbed interface, language auto-detection, and diff viewer to preview changes before applying.
- **Interactive Terminal**: Integrated terminal panel to execute development commands directly from the UI.
- **Drag & Drop File Upload**: Drop files anywhere on the app to automatically add them to your active project workspace.
- **Dark / Light Mode**: Beautiful dark-first glassmorphic theme with a sleek light mode toggle.
- **Full File Operations (CRUD)**: Create, read, edit, rename, and delete project files via API and AI agent tools.
- **Modular Backend Architecture**: FastAPI WebSocket server wrapping a LangGraph agent powered by NVIDIA Nemotron. Easily swap AI models or add web search tools.

---

## 📁 Directory Structure

```text
Ai-Agent/
├── .env                   # Environment variables (NVIDIA_API_KEY)
├── .gitignore             # Git ignore configuration
├── README.md              # Project documentation
│
├── frontend/              # Frontend (Vite + Vanilla JS/CSS + CodeMirror)
│   ├── index.html         # Main HTML layout shell
│   ├── package.json       # Node.js dependencies
│   ├── vite.config.js     # Vite configuration with API & WebSocket proxy
│   └── src/
│       ├── main.js        # App boot & event wiring
│       ├── components/    # UI Components (Sidebar, ChatPanel, CodeEditor, Terminal, etc.)
│       ├── services/      # REST API, WebSocket client & FileManager
│       ├── styles/        # CSS Design system & animations
│       └── utils/         # Event bus, Markdown parser, LocalStorage helpers
│
├── backend/               # Backend (FastAPI + LangGraph + Nemotron)
│   ├── main.py            # Standalone CLI agent script (LangGraph + Nemotron)
│   ├── server.py          # FastAPI application server with WebSocket & REST endpoints
│   ├── agent.py           # LangGraph Nemotron agent wrapper with streaming
│   ├── requirements.txt   # Python dependencies
│   └── tools/             # AI Agent Tools
│       ├── file_tools.py  # File CRUD tools for agent
│       ├── web_tools.py   # Web search & webpage scraper stubs
│       └── terminal_tools.py # Subprocess command runner tool
│
└── projects/              # User project workspaces storage directory
```

---

## ⚙️ Prerequisites

- **Node.js**: `v18.0.0` or higher
- **npm**: `v9.0.0` or higher
- **Python**: `3.10` or higher
- **NVIDIA API Key**: Required for Nemotron AI features (set in `.env`).

---

## 🚀 Quick Start Guide

### 1. Environment Setup

Ensure your `.env` file exists in the root directory:

```env
NVIDIA_API_KEY=your_nvidia_api_key_here
```

### 2. Frontend Setup & Run

Open a terminal window and run:

```bash
cd frontend

# Install Node.js dependencies
npm install

# Start the Vite development server
npm run dev
```

The frontend will be available at: **`http://localhost:5173`**

### 3. Backend Setup & Run

Open a second terminal window in the root directory and run:

```bash
# Activate your Python virtual environment (if using one)
source .venv/bin/activate

# Install Python dependencies
pip install -r backend/requirements.txt

# Run the FastAPI backend server
python3 -m backend.server
```

The backend server will run on **`http://localhost:8000`**.

> **Note:** The frontend has a built-in proxy in `vite.config.js` that forwards `/api` and `/ws` to `localhost:8000`. If the backend is not running, the frontend gracefully falls back to interactive demo mode!

---

## 🧪 How to Check & Verify Everything Works

Follow these steps to verify all components of the application:

1. **Verify UI Layout & Theme**:
   - Open `http://localhost:5173`.
   - Toggle Dark/Light mode using the sun/moon icon in the top right.
   - Click the sidebar toggle button to collapse/expand the left sidebar.

2. **Verify Code Editor**:
   - Click **New Project** in the sidebar and enter a name (e.g. `MyProject`).
   - Notice the file tree appears. Click `main.py` in the file tree.
   - Edit code in the right-hand CodeMirror panel. Tabs will indicate dirty/saved state.

3. **Verify Drag & Drop**:
   - Drag any `.js`, `.py`, or `.txt` file from your desktop into the browser window.
   - The drop overlay will trigger and open the file in the editor and file tree.

4. **Verify Terminal**:
   - Click the **Terminal** icon in the top right header (or run a command at the bottom).
   - Type commands like `ls`, `pwd`, or `node --version` in the terminal input line and hit Enter.

5. **Verify AI Chat & WebSocket Streaming**:
   - Type a prompt in the chat input (or click a prompt chip like *"Build a REST API"*).
   - Watch the agent activity status indicator and the real-time typewriter response stream in the chat window.
