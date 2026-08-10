"""
Terminal tool for the LangGraph agent.
"""

import subprocess
from langchain_core.tools import tool
from pathlib import Path

PROJECTS_DIR = Path(__file__).parent.parent.parent / "projects"


@tool
def run_command(command: str, project_id: str = "") -> str:
    """Run a shell command and return its output.
    
    Args:
        command: The shell command to execute.
        project_id: Optional project ID to set working directory.
    """
    cwd = PROJECTS_DIR
    if project_id:
        project_dir = PROJECTS_DIR / project_id
        if project_dir.exists():
            cwd = project_dir

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=str(cwd),
        )

        output = ""
        if result.stdout:
            output += result.stdout
        if result.stderr:
            output += f"\nSTDERR:\n{result.stderr}"
        if result.returncode != 0:
            output += f"\n(Exit code: {result.returncode})"

        return output.strip() or "(no output)"

    except subprocess.TimeoutExpired:
        return "Error: Command timed out (30 second limit)"
    except Exception as e:
        return f"Error: {str(e)}"


def get_terminal_tools():
    """Return all terminal tools for the agent."""
    return [run_command]
