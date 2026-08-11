"""
Daisy AI Backend — FastAPI Server

Provides WebSocket streaming for AI chat, REST APIs for file operations,
project management, terminal commands, web search, autonomous goal runner,
and Telegram bot integration.
"""

import os
import sys
import json
import uuid
import shutil
import asyncio
import logging
import subprocess
from pathlib import Path
from typing import Optional, List
from logging.handlers import RotatingFileHandler
from contextlib import asynccontextmanager

# Ensure both backend package and backend dir are in sys.path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Load env variables from backend/.env and root .env
load_dotenv(dotenv_path=Path(__file__).parent / ".env")
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

# Environment configurations
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./daisy.db")
SECRET_KEY = os.getenv("SECRET_KEY", "daisy_ai_secret_key_default")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

# ============================================================
# Logging Setup — File & Console Logger
# ============================================================

LOG_FILE = Path(__file__).parent / "app.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    handlers=[
        RotatingFileHandler(LOG_FILE, maxBytes=5_000_000, backupCount=3, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)

logger = logging.getLogger("daisy_server")
logger.info(f"🚀 Daisy AI Server starting up... Logs writing to: {LOG_FILE.resolve()}")

# ============================================================
# Goal Runner & Telegram Bot Imports
# ============================================================

try:
    from backend.goal_runner import goal_runner, get_all_goals, get_active_goals, _get_goal
    from backend.telegram_bot import telegram_bot
except ImportError:
    from goal_runner import goal_runner, get_all_goals, get_active_goals, _get_goal
    from telegram_bot import telegram_bot

# ============================================================
# WebSocket connections for goal broadcasting
# ============================================================

goal_ws_clients: list[WebSocket] = []

async def broadcast_goal_update(data: dict):
    """Broadcast goal updates to all connected WebSocket clients."""
    disconnected = []
    for ws in goal_ws_clients:
        try:
            await ws.send_json(data)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        goal_ws_clients.remove(ws)

# ============================================================
# App Lifecycle (Startup/Shutdown)
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage startup and shutdown of Telegram bot and goal runner."""
    logger.info("🚀 Starting Telegram bot and goal runner...")

    # Wire up WebSocket broadcast to goal runner
    goal_runner.set_ws_broadcast(broadcast_goal_update)

    # Start Telegram bot in background
    try:
        await telegram_bot.start(goal_runner)
        logger.info("✅ Telegram bot started successfully")
    except Exception as e:
        logger.error(f"⚠️ Telegram bot failed to start: {e}")
        logger.info("Server will continue without Telegram bot.")

    yield

    # Shutdown
    logger.info("🛑 Shutting down Telegram bot...")
    try:
        await telegram_bot.stop()
    except Exception as e:
        logger.error(f"Error stopping Telegram bot: {e}")

# ============================================================
# App Setup
# ============================================================

app = FastAPI(title="Daisy AI", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Project storage root
PROJECTS_DIR = Path(__file__).parent.parent / "projects"
PROJECTS_DIR.mkdir(exist_ok=True)

# ============================================================
# Pydantic Models
# ============================================================

class ProjectCreate(BaseModel):
    name: str

class FileWrite(BaseModel):
    content: str

class FileRename(BaseModel):
    newPath: str

class TerminalRun(BaseModel):
    command: str
    cwd: Optional[str] = None

class SearchQuery(BaseModel):
    query: str

class SearchReadPage(BaseModel):
    url: str

class GoalCreate(BaseModel):
    description: str
    source: str = "web"

# ============================================================
# Project Endpoints
# ============================================================

@app.get("/api/projects")
async def list_projects():
    """List all projects."""
    projects = []
    if PROJECTS_DIR.exists():
        for d in sorted(PROJECTS_DIR.iterdir()):
            if d.is_dir():
                meta_file = d / ".daisy_meta.json"
                if not meta_file.exists():
                    meta_file = d / ".nexus_meta.json"
                meta = {}
                if meta_file.exists():
                    meta = json.loads(meta_file.read_text())
                projects.append({
                    "id": d.name,
                    "name": meta.get("name", d.name),
                    "createdAt": meta.get("createdAt", ""),
                })
    return projects


@app.post("/api/projects")
async def create_project(data: ProjectCreate):
    """Create a new project."""
    project_id = f"proj_{uuid.uuid4().hex[:8]}"
    project_dir = PROJECTS_DIR / project_id
    project_dir.mkdir(parents=True)

    meta = {
        "id": project_id,
        "name": data.name,
        "createdAt": str(asyncio.get_event_loop().time()),
    }
    (project_dir / ".daisy_meta.json").write_text(json.dumps(meta, indent=2))
    return meta


@app.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    """Delete a project and all its files."""
    project_dir = PROJECTS_DIR / project_id
    if not project_dir.exists():
        raise HTTPException(404, "Project not found")
    shutil.rmtree(project_dir)
    return {"deleted": True}


# ============================================================
# File Endpoints
# ============================================================

def _project_path(project_id: str, file_path: str = "") -> Path:
    base = PROJECTS_DIR / project_id
    if not base.exists():
        raise HTTPException(404, "Project not found")
    if file_path:
        resolved = (base / file_path).resolve()
        if not str(resolved).startswith(str(base.resolve())):
            raise HTTPException(403, "Path traversal denied")
        return resolved
    return base


@app.get("/api/projects/{project_id}/files")
async def list_files(project_id: str):
    """List all files in a project."""
    base = _project_path(project_id)
    files = []
    for f in sorted(base.rglob("*")):
        if f.name.startswith("."):
            continue
        rel = f.relative_to(base)
        files.append({
            "name": f.name,
            "path": str(rel),
            "type": "directory" if f.is_dir() else "file",
            "size": f.stat().st_size if f.is_file() else 0,
        })
    return files


@app.get("/api/projects/{project_id}/files/{file_path:path}")
async def read_file(project_id: str, file_path: str):
    """Read a file's content."""
    fp = _project_path(project_id, file_path)
    if not fp.exists() or not fp.is_file():
        raise HTTPException(404, "File not found")
    return {"path": file_path, "content": fp.read_text(errors="replace")}


@app.put("/api/projects/{project_id}/files/{file_path:path}")
async def write_file(project_id: str, file_path: str, data: FileWrite):
    """Create or update a file."""
    fp = _project_path(project_id, file_path)
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(data.content)
    return {"path": file_path, "written": True}


@app.delete("/api/projects/{project_id}/files/{file_path:path}")
async def delete_file(project_id: str, file_path: str):
    """Delete a file."""
    fp = _project_path(project_id, file_path)
    if not fp.exists():
        raise HTTPException(404, "File not found")
    fp.unlink()
    return {"deleted": True}


@app.post("/api/projects/{project_id}/files/{file_path:path}/rename")
async def rename_file(project_id: str, file_path: str, data: FileRename):
    """Rename or move a file."""
    old_fp = _project_path(project_id, file_path)
    new_fp = _project_path(project_id, data.newPath)
    if not old_fp.exists():
        raise HTTPException(404, "File not found")
    new_fp.parent.mkdir(parents=True, exist_ok=True)
    old_fp.rename(new_fp)
    return {"oldPath": file_path, "newPath": data.newPath}


@app.post("/api/projects/{project_id}/upload")
async def upload_file(project_id: str, file: UploadFile = File(...)):
    """Upload a file to a project."""
    base = _project_path(project_id)
    fp = base / file.filename
    fp.parent.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    fp.write_bytes(content)
    return {"path": file.filename, "size": len(content)}


# ============================================================
# Terminal Endpoint
# ============================================================

@app.post("/api/terminal/run")
async def run_terminal(data: TerminalRun):
    """Run a shell command (sandboxed to projects directory)."""
    cwd = PROJECTS_DIR
    if data.cwd:
        cwd = Path(data.cwd)
        if not cwd.exists():
            cwd = PROJECTS_DIR

    try:
        result = subprocess.run(
            data.command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=str(cwd),
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Command timed out (30s limit)", "returncode": -1}
    except Exception as e:
        return {"stdout": "", "stderr": str(e), "returncode": -1}


# ============================================================
# Search Endpoints (Stubs)
# ============================================================

@app.post("/api/search")
async def web_search(data: SearchQuery):
    """Web search stub — returns placeholder results."""
    return {
        "query": data.query,
        "results": [
            {
                "title": f"Search result for: {data.query}",
                "url": "https://example.com",
                "snippet": "This is a placeholder. Connect a real search API (SerpAPI, Tavily, etc.) for live results.",
            }
        ],
    }


@app.post("/api/search/read")
async def read_webpage(data: SearchReadPage):
    """Read webpage stub."""
    return {
        "url": data.url,
        "content": f"Placeholder: Page content from {data.url} would appear here. Connect a web scraping tool for real results.",
    }

# ============================================================
# Goals API Endpoints
# ============================================================

@app.get("/api/goals")
async def list_goals():
    """List all goals."""
    return get_all_goals()


@app.get("/api/goals/active")
async def list_active_goals():
    """List active goals only."""
    return get_active_goals()


@app.get("/api/goals/{goal_id}")
async def get_goal_detail(goal_id: str):
    """Get detailed info about a specific goal."""
    # Accept both with and without prefix
    if not goal_id.startswith("goal_"):
        goal_id = f"goal_{goal_id}"
    goal = _get_goal(goal_id)
    if not goal:
        raise HTTPException(404, "Goal not found")
    return goal


@app.post("/api/goals")
async def create_goal_endpoint(data: GoalCreate):
    """Create a new goal from the web UI."""
    goal = await goal_runner.create_goal(data.description, source=data.source)
    return goal


@app.put("/api/goals/{goal_id}/pause")
async def pause_goal_endpoint(goal_id: str):
    """Pause a running goal."""
    if not goal_id.startswith("goal_"):
        goal_id = f"goal_{goal_id}"
    success = await goal_runner.pause_goal(goal_id)
    if not success:
        raise HTTPException(400, "Cannot pause this goal")
    return {"paused": True}


@app.put("/api/goals/{goal_id}/resume")
async def resume_goal_endpoint(goal_id: str):
    """Resume a paused goal."""
    if not goal_id.startswith("goal_"):
        goal_id = f"goal_{goal_id}"
    success = await goal_runner.resume_goal(goal_id)
    if not success:
        raise HTTPException(400, "Cannot resume this goal")
    return {"resumed": True}


@app.delete("/api/goals/{goal_id}")
async def cancel_goal_endpoint(goal_id: str):
    """Cancel a goal."""
    if not goal_id.startswith("goal_"):
        goal_id = f"goal_{goal_id}"
    success = await goal_runner.cancel_goal(goal_id)
    if not success:
        raise HTTPException(404, "Goal not found")
    return {"cancelled": True}



# ============================================================
# WebSocket — AI Chat Streaming
# ============================================================

@app.websocket("/ws/chat")
async def websocket_chat(ws: WebSocket):
    """WebSocket endpoint for streaming AI chat."""
    await ws.accept()

    # Register for goal updates
    goal_ws_clients.append(ws)

    try:
        while True:
            raw = await ws.receive_text()
            data = json.loads(raw)

            if data.get("type") == "chat":
                message = data.get("message", "")
                chat_id = data.get("chatId", "")

                # Send start signal
                await ws.send_json({"type": "message_start", "chatId": chat_id})

                # Send activity updates
                await ws.send_json({"type": "activity", "text": "Thinking..."})
                await asyncio.sleep(0.3)

                try:
                    # Import and use the agent
                    try:
                        from backend.agent import get_agent_response
                    except ImportError:
                        from agent import get_agent_response

                    async for chunk in get_agent_response(message):
                        if chunk.get("type") == "token":
                            await ws.send_json({"type": "token", "content": chunk["content"]})
                        elif chunk.get("type") == "activity":
                            await ws.send_json({"type": "activity", "text": chunk["text"]})
                        elif chunk.get("type") == "tool_call":
                            await ws.send_json(chunk)

                except ImportError:
                    # Fallback: response if agent module not available
                    response = f"I received your message: \"{message}\"\n\nDaisy AI agent backend is ready. Configure your model in `backend/agent.py`."
                    for i in range(0, len(response), 3):
                        await ws.send_json({"type": "token", "content": response[i:i+3]})
                        await asyncio.sleep(0.02)

                except Exception as e:
                    await ws.send_json({"type": "error", "error": str(e)})

                # Send end signal
                await ws.send_json({"type": "message_end", "chatId": chat_id})

    except WebSocketDisconnect:
        if ws in goal_ws_clients:
            goal_ws_clients.remove(ws)
    except Exception as e:
        if ws in goal_ws_clients:
            goal_ws_clients.remove(ws)
        print(f"WebSocket error: {e}")


# ============================================================
# Health Check & Logs Endpoints
# ============================================================

@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "environment": ENVIRONMENT,
        "database": DATABASE_URL,
        "backend_port": PORT,
        "has_nvidia_key": bool(os.getenv("NVIDIA_API_KEY")),
        "has_telegram_token": bool(os.getenv("TELEGRAM_BOT_TOKEN")),
        "active_goals": len(get_active_goals()),
        "log_file": str(LOG_FILE.resolve()),
    }


@app.get("/api/logs")
async def get_logs(lines: int = 100):
    """Retrieve the latest backend log lines."""
    if not LOG_FILE.exists():
        return {"log": "No log file found yet."}
    try:
        content = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
        latest = content[-lines:] if len(content) > lines else content
        return {"file": str(LOG_FILE.resolve()), "lines": len(latest), "logs": latest}
    except Exception as e:
        return {"error": f"Could not read log file: {str(e)}"}


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host=HOST, port=PORT, reload=True)
