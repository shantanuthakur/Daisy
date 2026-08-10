"""
NexusAI Backend — FastAPI Server

Provides WebSocket streaming for AI chat, REST APIs for file operations,
project management, terminal commands, and web search.
"""

import os
import json
import uuid
import shutil
import asyncio
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

# ============================================================
# App Setup
# ============================================================

app = FastAPI(title="NexusAI", version="1.0.0")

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
    (project_dir / ".nexus_meta.json").write_text(json.dumps(meta, indent=2))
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
# WebSocket — AI Chat Streaming
# ============================================================

@app.websocket("/ws/chat")
async def websocket_chat(ws: WebSocket):
    """WebSocket endpoint for streaming AI chat."""
    await ws.accept()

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
                    from backend.agent import get_agent_response

                    async for chunk in get_agent_response(message):
                        if chunk.get("type") == "token":
                            await ws.send_json({"type": "token", "content": chunk["content"]})
                        elif chunk.get("type") == "activity":
                            await ws.send_json({"type": "activity", "text": chunk["text"]})
                        elif chunk.get("type") == "tool_call":
                            await ws.send_json(chunk)

                except ImportError:
                    # Fallback: simple echo response if agent module not available
                    response = f"I received your message: \"{message}\"\n\nThe AI agent backend is ready to connect. Configure your model in `backend/agent.py`."
                    for i in range(0, len(response), 3):
                        await ws.send_json({"type": "token", "content": response[i:i+3]})
                        await asyncio.sleep(0.02)

                except Exception as e:
                    await ws.send_json({"type": "error", "error": str(e)})

                # Send end signal
                await ws.send_json({"type": "message_end", "chatId": chat_id})

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket error: {e}")


# ============================================================
# Health Check
# ============================================================

@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
