"""
Daisy AI — Autonomous Goal Runner Engine

Manages persistent background goals that the AI works on autonomously.
Goals are decomposed into steps, executed sequentially using AI + tools,
and progress is tracked in a JSON database.
"""

import os
import json
import uuid
import asyncio
import logging
import time
from pathlib import Path
from typing import Optional, Callable, Awaitable
from enum import Enum
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone

from dotenv import load_dotenv

# Load env
load_dotenv(dotenv_path=Path(__file__).parent / ".env")
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

logger = logging.getLogger("daisy_goals")

# ============================================================
# Goal Data Models
# ============================================================

class GoalStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


# ============================================================
# JSON Database for Goals
# ============================================================

GOALS_DB_PATH = Path(__file__).parent.parent / "goals.json"


def _load_goals_db() -> dict:
    """Load goals database from disk."""
    if GOALS_DB_PATH.exists():
        try:
            return json.loads(GOALS_DB_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, Exception):
            return {"goals": {}}
    return {"goals": {}}


def _save_goals_db(db: dict):
    """Save goals database to disk."""
    GOALS_DB_PATH.write_text(json.dumps(db, indent=2, default=str), encoding="utf-8")


def _get_goal(goal_id: str) -> Optional[dict]:
    """Get a specific goal from the database."""
    db = _load_goals_db()
    return db["goals"].get(goal_id)


def _update_goal(goal_id: str, updates: dict):
    """Update a specific goal in the database."""
    db = _load_goals_db()
    if goal_id in db["goals"]:
        db["goals"][goal_id].update(updates)
        _save_goals_db(db)


def _create_goal_record(goal_id: str, description: str, source: str = "telegram") -> dict:
    """Create a new goal record."""
    now = datetime.now(timezone.utc).isoformat()
    goal = {
        "id": goal_id,
        "description": description,
        "status": GoalStatus.PENDING.value,
        "source": source,
        "created_at": now,
        "updated_at": now,
        "started_at": None,
        "completed_at": None,
        "progress": 0,
        "steps": [],
        "current_step": 0,
        "total_steps": 0,
        "error": None,
        "result_summary": None,
    }
    db = _load_goals_db()
    db["goals"][goal_id] = goal
    _save_goals_db(db)
    return goal


def get_all_goals() -> list:
    """Get all goals sorted by creation time (newest first)."""
    db = _load_goals_db()
    goals = list(db["goals"].values())
    goals.sort(key=lambda g: g.get("created_at", ""), reverse=True)
    return goals


def get_active_goals() -> list:
    """Get goals that are currently active (pending, planning, running)."""
    active_statuses = {GoalStatus.PENDING.value, GoalStatus.PLANNING.value, GoalStatus.RUNNING.value}
    return [g for g in get_all_goals() if g.get("status") in active_statuses]


# ============================================================
# Goal Runner — Autonomous Execution Engine
# ============================================================

class GoalRunner:
    """
    Autonomous goal execution engine.

    Takes a high-level goal, uses AI to decompose it into steps,
    then executes each step autonomously using the Nemotron AI.
    """

    def __init__(self):
        self._running_tasks: dict[str, asyncio.Task] = {}
        self._paused_goals: set[str] = set()
        self._progress_callback: Optional[Callable] = None
        self._ws_broadcast: Optional[Callable] = None

    def set_progress_callback(self, callback: Callable):
        """Set callback for progress notifications (e.g., Telegram)."""
        self._progress_callback = callback

    def set_ws_broadcast(self, callback: Callable):
        """Set callback for WebSocket broadcasts to web UI."""
        self._ws_broadcast = callback

    async def _notify_progress(self, goal_id: str, message: str, goal_data: dict = None):
        """Send progress notification via all channels."""
        logger.info(f"Goal {goal_id}: {message}")

        if self._progress_callback:
            try:
                await self._progress_callback(goal_id, message, goal_data)
            except Exception as e:
                logger.error(f"Progress callback error: {e}")

        if self._ws_broadcast:
            try:
                await self._ws_broadcast({
                    "type": "goal_update",
                    "goal_id": goal_id,
                    "message": message,
                    "goal": goal_data or _get_goal(goal_id),
                })
            except Exception as e:
                logger.error(f"WebSocket broadcast error: {e}")

    async def create_goal(self, description: str, source: str = "telegram") -> dict:
        """Create a new goal and start executing it."""
        goal_id = f"goal_{uuid.uuid4().hex[:8]}"
        goal = _create_goal_record(goal_id, description, source)
        logger.info(f"Created goal {goal_id}: {description}")

        # Start execution in background
        task = asyncio.create_task(self._execute_goal(goal_id))
        self._running_tasks[goal_id] = task

        return goal

    async def pause_goal(self, goal_id: str) -> bool:
        """Pause a running goal."""
        goal = _get_goal(goal_id)
        if not goal or goal["status"] not in (GoalStatus.RUNNING.value, GoalStatus.PLANNING.value):
            return False

        self._paused_goals.add(goal_id)
        _update_goal(goal_id, {
            "status": GoalStatus.PAUSED.value,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify_progress(goal_id, "⏸️ Goal paused")
        return True

    async def resume_goal(self, goal_id: str) -> bool:
        """Resume a paused goal."""
        goal = _get_goal(goal_id)
        if not goal or goal["status"] != GoalStatus.PAUSED.value:
            return False

        self._paused_goals.discard(goal_id)
        _update_goal(goal_id, {
            "status": GoalStatus.RUNNING.value,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })

        # Restart execution from where it left off
        task = asyncio.create_task(self._execute_goal(goal_id, resume=True))
        self._running_tasks[goal_id] = task

        await self._notify_progress(goal_id, "▶️ Goal resumed")
        return True

    async def cancel_goal(self, goal_id: str) -> bool:
        """Cancel a goal."""
        goal = _get_goal(goal_id)
        if not goal:
            return False

        # Cancel the running task
        if goal_id in self._running_tasks:
            self._running_tasks[goal_id].cancel()
            del self._running_tasks[goal_id]

        self._paused_goals.discard(goal_id)
        _update_goal(goal_id, {
            "status": GoalStatus.CANCELLED.value,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify_progress(goal_id, "❌ Goal cancelled")
        return True

    def _get_openai_client(self):
        """Get OpenAI client for NVIDIA API."""
        api_key = os.getenv("NVIDIA_API_KEY")
        base_url = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")

        if not api_key or api_key == "your_nvidia_api_key_here":
            return None

        try:
            from openai import OpenAI
            return OpenAI(base_url=base_url, api_key=api_key)
        except Exception as e:
            logger.error(f"OpenAI client error: {e}")
            return None

    async def _call_ai(self, messages: list, model: str = None) -> str:
        """Call the AI model and return the response text."""
        client = self._get_openai_client()
        if not client:
            return "Error: AI client not configured. Set NVIDIA_API_KEY in .env"

        if not model:
            model = os.getenv("NVIDIA_MODEL_NAME", "nvidia/llama-3.1-nemotron-70b-instruct")

        # Use a non-thinking model for reliability in autonomous mode
        fallback_models = [
            "nvidia/llama-3.1-nemotron-70b-instruct",
            "meta/llama-3.3-70b-instruct",
        ]
        if model not in fallback_models:
            models_to_try = [model] + fallback_models
        else:
            models_to_try = fallback_models

        for try_model in models_to_try:
            try:
                def _create():
                    return client.chat.completions.create(
                        model=try_model,
                        messages=messages,
                        temperature=0.7,
                        top_p=0.9,
                        max_tokens=4096,
                        stream=False,
                    )

                response = await asyncio.to_thread(_create)
                content = response.choices[0].message.content
                if content:
                    return content.strip()
            except Exception as e:
                err = str(e)
                logger.warning(f"AI call failed on {try_model}: {err}")
                if "429" in err or "ResourceExhausted" in err or "overloaded" in err:
                    await asyncio.sleep(2)
                    continue
                else:
                    continue

        return "Error: All AI models are currently unavailable. Will retry."

    async def _plan_goal(self, goal_id: str, description: str) -> list:
        """Use AI to decompose a goal into executable steps."""
        _update_goal(goal_id, {
            "status": GoalStatus.PLANNING.value,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify_progress(goal_id, "🧠 Planning steps...")

        planning_prompt = f"""You are Daisy AI, an autonomous coding agent. You need to break down the following goal into clear, actionable steps.

GOAL: {description}

Rules:
1. Break this goal into 3-8 concrete, sequential steps
2. Each step should be independently executable
3. Steps should cover: planning, implementation, testing, and verification
4. Be specific about what files to create, what code to write, what commands to run
5. Format your response as a JSON array of step objects

Respond ONLY with a valid JSON array like this:
[
  {{"step": 1, "title": "Step title", "description": "Detailed description of what to do", "type": "code|research|command|file|review"}},
  {{"step": 2, "title": "Step title", "description": "Detailed description", "type": "code"}}
]

Do NOT include any text outside the JSON array."""

        response = await self._call_ai([
            {"role": "system", "content": "You are a precise task planner. Respond only with valid JSON."},
            {"role": "user", "content": planning_prompt},
        ])

        # Parse the steps from AI response
        try:
            # Try to extract JSON from the response
            response = response.strip()
            if response.startswith("```"):
                # Remove markdown code fence
                lines = response.split("\n")
                response = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
                response = response.strip()

            steps = json.loads(response)
            if not isinstance(steps, list) or len(steps) == 0:
                raise ValueError("Invalid steps format")

            # Normalize steps
            normalized = []
            for i, step in enumerate(steps):
                normalized.append({
                    "step": i + 1,
                    "title": step.get("title", f"Step {i+1}"),
                    "description": step.get("description", ""),
                    "type": step.get("type", "code"),
                    "status": StepStatus.PENDING.value,
                    "output": None,
                    "started_at": None,
                    "completed_at": None,
                    "error": None,
                })
            return normalized

        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse AI plan, creating default steps: {e}")
            # Create a simple default plan
            return [
                {
                    "step": 1,
                    "title": "Analyze the goal",
                    "description": f"Analyze and understand: {description}",
                    "type": "research",
                    "status": StepStatus.PENDING.value,
                    "output": None,
                    "started_at": None,
                    "completed_at": None,
                    "error": None,
                },
                {
                    "step": 2,
                    "title": "Execute the goal",
                    "description": f"Implement the solution for: {description}",
                    "type": "code",
                    "status": StepStatus.PENDING.value,
                    "output": None,
                    "started_at": None,
                    "completed_at": None,
                    "error": None,
                },
                {
                    "step": 3,
                    "title": "Verify and finalize",
                    "description": "Review the work, verify results, and create a summary",
                    "type": "review",
                    "status": StepStatus.PENDING.value,
                    "output": None,
                    "started_at": None,
                    "completed_at": None,
                    "error": None,
                },
            ]

    async def _execute_step(self, goal_id: str, step: dict, goal_description: str, previous_outputs: list) -> str:
        """Execute a single step using AI."""
        now = datetime.now(timezone.utc).isoformat()
        step["status"] = StepStatus.RUNNING.value
        step["started_at"] = now

        # Build context from previous steps
        context = ""
        if previous_outputs:
            context = "\n\nPrevious step results:\n"
            for i, output in enumerate(previous_outputs):
                context += f"\n--- Step {i+1} output ---\n{output[:2000]}\n"

        execution_prompt = f"""You are Daisy AI, an autonomous coding agent executing a step of a larger goal.

OVERALL GOAL: {goal_description}

CURRENT STEP ({step['step']}): {step['title']}
DESCRIPTION: {step['description']}
STEP TYPE: {step['type']}
{context}

Execute this step thoroughly. Provide:
1. Your analysis of what needs to be done
2. The actual work/output (code, research findings, commands, etc.)
3. A brief summary of what was accomplished

Be thorough and produce real, actionable output. If this is a coding step, write complete, working code.
If this is a research step, provide detailed findings.
If this is a review step, provide a comprehensive review.

Important: Provide actual, useful output — not placeholders."""

        response = await self._call_ai([
            {"role": "system", "content": "You are Daisy AI, an autonomous coding agent. Execute each step thoroughly and provide real, actionable output."},
            {"role": "user", "content": execution_prompt},
        ])

        step["output"] = response
        step["status"] = StepStatus.COMPLETED.value
        step["completed_at"] = datetime.now(timezone.utc).isoformat()

        return response

    async def _execute_goal(self, goal_id: str, resume: bool = False):
        """Execute a goal from start to finish."""
        try:
            goal = _get_goal(goal_id)
            if not goal:
                return

            description = goal["description"]

            # Plan the goal (unless resuming with existing steps)
            if not resume or not goal.get("steps"):
                steps = await self._plan_goal(goal_id, description)
                _update_goal(goal_id, {
                    "steps": steps,
                    "total_steps": len(steps),
                    "status": GoalStatus.RUNNING.value,
                    "started_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                })

                step_titles = "\n".join([f"  {s['step']}. {s['title']}" for s in steps])
                await self._notify_progress(
                    goal_id,
                    f"📋 Plan ready — {len(steps)} steps:\n{step_titles}\n\n🚀 Starting execution...",
                    _get_goal(goal_id),
                )
            else:
                steps = goal["steps"]

            # Execute steps sequentially
            previous_outputs = []
            start_step = goal.get("current_step", 0) if resume else 0

            for i in range(start_step, len(steps)):
                # Check if paused or cancelled
                if goal_id in self._paused_goals:
                    _update_goal(goal_id, {"current_step": i})
                    return

                current_goal = _get_goal(goal_id)
                if current_goal and current_goal["status"] == GoalStatus.CANCELLED.value:
                    return

                step = steps[i]
                if step["status"] == StepStatus.COMPLETED.value:
                    previous_outputs.append(step.get("output", ""))
                    continue

                # Update progress
                progress = int(((i) / len(steps)) * 100)
                _update_goal(goal_id, {
                    "current_step": i,
                    "progress": progress,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                })

                await self._notify_progress(
                    goal_id,
                    f"⚙️ Step {i+1}/{len(steps)}: {step['title']}",
                    _get_goal(goal_id),
                )

                try:
                    output = await self._execute_step(goal_id, step, description, previous_outputs)
                    previous_outputs.append(output)

                    # Save step result
                    steps[i] = step
                    _update_goal(goal_id, {
                        "steps": steps,
                        "progress": int(((i + 1) / len(steps)) * 100),
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    })

                    await self._notify_progress(
                        goal_id,
                        f"✅ Step {i+1}/{len(steps)} completed: {step['title']}",
                        _get_goal(goal_id),
                    )

                    # Small delay between steps to avoid rate limits
                    await asyncio.sleep(1)

                except asyncio.CancelledError:
                    step["status"] = StepStatus.SKIPPED.value
                    steps[i] = step
                    _update_goal(goal_id, {"steps": steps})
                    raise

                except Exception as e:
                    step["status"] = StepStatus.FAILED.value
                    step["error"] = str(e)
                    steps[i] = step
                    _update_goal(goal_id, {
                        "steps": steps,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    })
                    await self._notify_progress(
                        goal_id,
                        f"⚠️ Step {i+1} failed: {str(e)[:200]}",
                    )
                    # Continue with next step on non-critical errors
                    previous_outputs.append(f"Error: {str(e)}")
                    continue

            # Generate final summary
            summary_prompt = f"""Summarize what was accomplished for this goal:

GOAL: {description}

Step outputs:
{chr(10).join([f'Step {i+1}: {o[:500]}' for i, o in enumerate(previous_outputs)])}

Provide a brief, clear summary of what was accomplished."""

            result_summary = await self._call_ai([
                {"role": "system", "content": "Provide a concise summary."},
                {"role": "user", "content": summary_prompt},
            ])

            # Mark goal as completed
            _update_goal(goal_id, {
                "status": GoalStatus.COMPLETED.value,
                "progress": 100,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "result_summary": result_summary,
            })

            await self._notify_progress(
                goal_id,
                f"🎉 Goal completed!\n\n📝 Summary:\n{result_summary[:1000]}",
                _get_goal(goal_id),
            )

        except asyncio.CancelledError:
            logger.info(f"Goal {goal_id} was cancelled")

        except Exception as e:
            logger.error(f"Goal {goal_id} failed: {e}", exc_info=True)
            _update_goal(goal_id, {
                "status": GoalStatus.FAILED.value,
                "error": str(e),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })
            await self._notify_progress(goal_id, f"❌ Goal failed: {str(e)[:500]}")

        finally:
            # Clean up task reference
            self._running_tasks.pop(goal_id, None)


# Singleton instance
goal_runner = GoalRunner()
