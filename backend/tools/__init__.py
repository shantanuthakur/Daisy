"""
File tools for the LangGraph agent.
"""

from langchain_core.tools import tool
from pathlib import Path

PROJECTS_DIR = Path(__file__).parent.parent.parent / "projects"


@tool
def read_file(project_id: str, file_path: str) -> str:
    """Read the contents of a file in a project.
    
    Args:
        project_id: The project identifier.
        file_path: Relative path to the file within the project.
    """
    fp = PROJECTS_DIR / project_id / file_path
    if not fp.exists():
        return f"Error: File '{file_path}' not found in project '{project_id}'"
    return fp.read_text(errors="replace")


@tool
def write_file(project_id: str, file_path: str, content: str) -> str:
    """Create or overwrite a file in a project.
    
    Args:
        project_id: The project identifier.
        file_path: Relative path to the file within the project.
        content: The full content to write to the file.
    """
    fp = PROJECTS_DIR / project_id / file_path
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(content)
    return f"File '{file_path}' written successfully ({len(content)} chars)"


@tool
def edit_file(project_id: str, file_path: str, old_text: str, new_text: str) -> str:
    """Replace specific text in a file.
    
    Args:
        project_id: The project identifier.
        file_path: Relative path to the file.
        old_text: The exact text to find and replace.
        new_text: The text to replace it with.
    """
    fp = PROJECTS_DIR / project_id / file_path
    if not fp.exists():
        return f"Error: File '{file_path}' not found"
    content = fp.read_text()
    if old_text not in content:
        return f"Error: Text not found in '{file_path}'"
    new_content = content.replace(old_text, new_text, 1)
    fp.write_text(new_content)
    return f"File '{file_path}' edited successfully"


@tool
def delete_file(project_id: str, file_path: str) -> str:
    """Delete a file from a project.
    
    Args:
        project_id: The project identifier.
        file_path: Relative path to the file.
    """
    fp = PROJECTS_DIR / project_id / file_path
    if not fp.exists():
        return f"Error: File '{file_path}' not found"
    fp.unlink()
    return f"File '{file_path}' deleted"


@tool
def rename_file(project_id: str, old_path: str, new_path: str) -> str:
    """Rename or move a file within a project.
    
    Args:
        project_id: The project identifier.
        old_path: Current relative path.
        new_path: New relative path.
    """
    old_fp = PROJECTS_DIR / project_id / old_path
    new_fp = PROJECTS_DIR / project_id / new_path
    if not old_fp.exists():
        return f"Error: File '{old_path}' not found"
    new_fp.parent.mkdir(parents=True, exist_ok=True)
    old_fp.rename(new_fp)
    return f"Renamed '{old_path}' -> '{new_path}'"


@tool
def list_files(project_id: str) -> str:
    """List all files in a project.
    
    Args:
        project_id: The project identifier.
    """
    base = PROJECTS_DIR / project_id
    if not base.exists():
        return f"Error: Project '{project_id}' not found"
    files = []
    for f in sorted(base.rglob("*")):
        if f.is_file() and not f.name.startswith("."):
            files.append(str(f.relative_to(base)))
    return "\n".join(files) if files else "(empty project)"


def get_file_tools():
    """Return all file tools for the agent."""
    return [read_file, write_file, edit_file, delete_file, rename_file, list_files]
