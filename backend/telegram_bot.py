"""
Daisy AI — Telegram Bot Interface

Provides a Telegram bot that accepts goals, reports progress,
and lets users manage autonomous AI tasks from anywhere.
"""

import os
import logging
import asyncio
from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv

# Load env
load_dotenv(dotenv_path=Path(__file__).parent / ".env")
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

logger = logging.getLogger("daisy_telegram")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_OWNER_ID = os.getenv("TELEGRAM_OWNER_ID", "")


def _is_owner(user_id: int) -> bool:
    """Check if user is the bot owner. If no owner ID set, allow anyone."""
    if not TELEGRAM_OWNER_ID:
        return True
    try:
        return str(user_id) == str(TELEGRAM_OWNER_ID)
    except (ValueError, TypeError):
        return True


def _progress_bar(progress: int, length: int = 20) -> str:
    """Generate a text-based progress bar."""
    filled = int(length * progress / 100)
    bar = "█" * filled + "░" * (length - filled)
    return f"[{bar}] {progress}%"


def _status_emoji(status: str) -> str:
    """Get emoji for goal status."""
    return {
        "pending": "⏳",
        "planning": "🧠",
        "running": "🔄",
        "paused": "⏸️",
        "completed": "✅",
        "failed": "❌",
        "cancelled": "🚫",
    }.get(status, "❓")


def _format_goal_card(goal: dict, detailed: bool = False) -> str:
    """Format a goal into a readable Telegram message."""
    status = goal.get("status", "unknown")
    emoji = _status_emoji(status)
    progress = goal.get("progress", 0)
    goal_id = goal.get("id", "unknown")
    short_id = goal_id.replace("goal_", "")

    text = f"{emoji} *{goal.get('description', 'No description')[:100]}*\n"
    text += f"📌 ID: `{short_id}` | Status: *{status.upper()}*\n"
    text += f"📊 {_progress_bar(progress)}\n"

    if goal.get("created_at"):
        try:
            created = datetime.fromisoformat(goal["created_at"]).strftime("%b %d, %H:%M UTC")
            text += f"🕐 Created: {created}\n"
        except (ValueError, TypeError):
            pass

    if detailed:
        steps = goal.get("steps", [])
        if steps:
            text += f"\n📋 *Steps ({goal.get('current_step', 0) + 1}/{len(steps)}):*\n"
            for step in steps:
                step_emoji = {
                    "pending": "⬜",
                    "running": "🔵",
                    "completed": "✅",
                    "failed": "❌",
                    "skipped": "⏭️",
                }.get(step.get("status", "pending"), "⬜")
                text += f"  {step_emoji} {step.get('title', 'Step')}\n"

        if goal.get("result_summary"):
            text += f"\n📝 *Summary:*\n{goal['result_summary'][:500]}\n"

        if goal.get("error"):
            text += f"\n⚠️ *Error:* {goal['error'][:200]}\n"

    return text


class DaisyTelegramBot:
    """Telegram bot interface for Daisy AI goal management."""

    def __init__(self):
        self._application = None
        self._goal_runner = None
        self._chat_id = None  # Store the owner's chat ID for notifications

    async def _send_notification(self, goal_id: str, message: str, goal_data: dict = None):
        """Send a progress notification to the bot owner."""
        if not self._chat_id or not self._application:
            return

        try:
            # Truncate message if too long for Telegram (4096 char limit)
            if len(message) > 3800:
                message = message[:3800] + "\n\n_(truncated)_"

            await self._application.bot.send_message(
                chat_id=self._chat_id,
                text=f"🤖 *Daisy AI Update*\n\n{message}",
                parse_mode="Markdown",
            )
        except Exception as e:
            logger.error(f"Failed to send Telegram notification: {e}")

    async def start(self, goal_runner):
        """Start the Telegram bot."""
        if not TELEGRAM_BOT_TOKEN:
            logger.warning("TELEGRAM_BOT_TOKEN not set — Telegram bot disabled")
            return

        self._goal_runner = goal_runner

        # Set up progress callback
        goal_runner.set_progress_callback(self._send_notification)

        try:
            from telegram import Update, BotCommand
            from telegram.ext import (
                ApplicationBuilder,
                CommandHandler,
                MessageHandler,
                ContextTypes,
                filters,
            )
        except ImportError:
            logger.error("python-telegram-bot not installed. Run: pip install python-telegram-bot[ext]")
            return

        # Build the application
        self._application = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
        app = self._application

        # ── Command Handlers ──

        async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                await update.message.reply_text("⛔ Unauthorized. This bot is private.")
                return

            # Store chat ID for notifications
            self._chat_id = update.effective_chat.id

            await update.message.reply_text(
                "🌸 *Welcome to Daisy AI!*\n\n"
                "I'm your autonomous coding agent. Give me a goal and I'll work on it "
                "continuously — even while you sleep! 🌙\n\n"
                "*Commands:*\n"
                "• `/goal <description>` — Create a new goal\n"
                "• `/goals` — List all goals\n"
                "• `/status` — Show active goals with progress\n"
                "• `/progress <id>` — Detailed progress of a goal\n"
                "• `/pause <id>` — Pause a running goal\n"
                "• `/resume <id>` — Resume a paused goal\n"
                "• `/cancel <id>` — Cancel a goal\n"
                "• `/help` — Show this help message\n\n"
                "💡 *Example:*\n"
                "`/goal Build a REST API with Flask that has user authentication`\n\n"
                "🔔 I'll send you updates as I work through each step!",
                parse_mode="Markdown",
            )

        async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id
            await update.message.reply_text(
                "🌸 *Daisy AI — Commands*\n\n"
                "• `/goal <description>` — Create a new goal for me to work on\n"
                "• `/goals` — List all goals (active + completed)\n"
                "• `/status` — Show active goals with progress bars\n"
                "• `/progress <id>` — Detailed view of a specific goal\n"
                "• `/pause <id>` — Pause a running goal\n"
                "• `/resume <id>` — Resume a paused goal\n"
                "• `/cancel <id>` — Cancel a goal\n"
                "• `/help` — Show this message\n\n"
                "📌 _Goal IDs are the short codes shown in goal listings_",
                parse_mode="Markdown",
            )

        async def cmd_goal(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                await update.message.reply_text("⛔ Unauthorized.")
                return

            self._chat_id = update.effective_chat.id
            description = " ".join(context.args) if context.args else ""

            if not description:
                await update.message.reply_text(
                    "❓ Please provide a goal description.\n\n"
                    "*Usage:* `/goal Build a portfolio website with React`",
                    parse_mode="Markdown",
                )
                return

            await update.message.reply_text(
                f"🚀 *Goal received!*\n\n"
                f"📝 _{description}_\n\n"
                f"I'm starting to plan and execute this. "
                f"You'll receive updates as I progress! 🧠",
                parse_mode="Markdown",
            )

            # Create and start the goal
            goal = await self._goal_runner.create_goal(description, source="telegram")
            await update.message.reply_text(
                f"📌 Goal ID: `{goal['id'].replace('goal_', '')}`\n"
                f"Use `/progress {goal['id'].replace('goal_', '')}` to check detailed status.",
                parse_mode="Markdown",
            )

        async def cmd_goals(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id

            from backend.goal_runner import get_all_goals
            goals = get_all_goals()

            if not goals:
                await update.message.reply_text(
                    "📭 No goals yet!\n\nUse `/goal <description>` to create one.",
                    parse_mode="Markdown",
                )
                return

            text = "🌸 *All Goals:*\n\n"
            for goal in goals[:10]:  # Show max 10
                text += _format_goal_card(goal) + "\n"

            if len(goals) > 10:
                text += f"\n_(showing 10 of {len(goals)} goals)_"

            await update.message.reply_text(text, parse_mode="Markdown")

        async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id

            from backend.goal_runner import get_active_goals
            active = get_active_goals()

            if not active:
                await update.message.reply_text(
                    "✨ No active goals right now!\n\nUse `/goal <description>` to create one.",
                    parse_mode="Markdown",
                )
                return

            text = "🔄 *Active Goals:*\n\n"
            for goal in active:
                text += _format_goal_card(goal) + "\n"

            await update.message.reply_text(text, parse_mode="Markdown")

        async def cmd_progress(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id

            if not context.args:
                await update.message.reply_text(
                    "❓ Usage: `/progress <goal_id>`",
                    parse_mode="Markdown",
                )
                return

            goal_id_input = context.args[0]
            # Accept both with and without prefix
            goal_id = goal_id_input if goal_id_input.startswith("goal_") else f"goal_{goal_id_input}"

            from backend.goal_runner import _get_goal
            goal = _get_goal(goal_id)

            if not goal:
                await update.message.reply_text(f"❓ Goal `{goal_id_input}` not found.", parse_mode="Markdown")
                return

            text = "📊 *Goal Details:*\n\n" + _format_goal_card(goal, detailed=True)
            await update.message.reply_text(text, parse_mode="Markdown")

        async def cmd_pause(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id

            if not context.args:
                await update.message.reply_text("❓ Usage: `/pause <goal_id>`", parse_mode="Markdown")
                return

            goal_id_input = context.args[0]
            goal_id = goal_id_input if goal_id_input.startswith("goal_") else f"goal_{goal_id_input}"

            success = await self._goal_runner.pause_goal(goal_id)
            if success:
                await update.message.reply_text(f"⏸️ Goal `{goal_id_input}` paused.", parse_mode="Markdown")
            else:
                await update.message.reply_text(f"❓ Cannot pause goal `{goal_id_input}`. It may not be running.", parse_mode="Markdown")

        async def cmd_resume(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id

            if not context.args:
                await update.message.reply_text("❓ Usage: `/resume <goal_id>`", parse_mode="Markdown")
                return

            goal_id_input = context.args[0]
            goal_id = goal_id_input if goal_id_input.startswith("goal_") else f"goal_{goal_id_input}"

            success = await self._goal_runner.resume_goal(goal_id)
            if success:
                await update.message.reply_text(f"▶️ Goal `{goal_id_input}` resumed.", parse_mode="Markdown")
            else:
                await update.message.reply_text(f"❓ Cannot resume goal `{goal_id_input}`. It may not be paused.", parse_mode="Markdown")

        async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id

            if not context.args:
                await update.message.reply_text("❓ Usage: `/cancel <goal_id>`", parse_mode="Markdown")
                return

            goal_id_input = context.args[0]
            goal_id = goal_id_input if goal_id_input.startswith("goal_") else f"goal_{goal_id_input}"

            success = await self._goal_runner.cancel_goal(goal_id)
            if success:
                await update.message.reply_text(f"🚫 Goal `{goal_id_input}` cancelled.", parse_mode="Markdown")
            else:
                await update.message.reply_text(f"❓ Goal `{goal_id_input}` not found.", parse_mode="Markdown")

        async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
            """Handle plain text messages as goals."""
            if not _is_owner(update.effective_user.id):
                return
            self._chat_id = update.effective_chat.id

            text = update.message.text.strip()
            if not text:
                return

            await update.message.reply_text(
                f"💡 *Tip:* Use `/goal {text}` to create a goal,\n"
                f"or `/help` to see all commands.",
                parse_mode="Markdown",
            )

        # Register handlers
        app.add_handler(CommandHandler("start", cmd_start))
        app.add_handler(CommandHandler("help", cmd_help))
        app.add_handler(CommandHandler("goal", cmd_goal))
        app.add_handler(CommandHandler("goals", cmd_goals))
        app.add_handler(CommandHandler("status", cmd_status))
        app.add_handler(CommandHandler("progress", cmd_progress))
        app.add_handler(CommandHandler("pause", cmd_pause))
        app.add_handler(CommandHandler("resume", cmd_resume))
        app.add_handler(CommandHandler("cancel", cmd_cancel))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

        # Set bot commands for Telegram menu
        try:
            await app.bot.set_my_commands([
                BotCommand("goal", "Create a new goal for AI to work on"),
                BotCommand("goals", "List all goals"),
                BotCommand("status", "Show active goals with progress"),
                BotCommand("progress", "Detailed progress of a goal"),
                BotCommand("pause", "Pause a running goal"),
                BotCommand("resume", "Resume a paused goal"),
                BotCommand("cancel", "Cancel a goal"),
                BotCommand("help", "Show help and commands"),
            ])
        except Exception as e:
            logger.warning(f"Could not set bot commands: {e}")

        logger.info("🤖 Telegram bot initialized — starting polling...")

        # Start polling in background
        await app.initialize()
        await app.start()
        await app.updater.start_polling(drop_pending_updates=True)

        logger.info("✅ Telegram bot is now polling for messages!")

    async def stop(self):
        """Stop the Telegram bot."""
        if self._application:
            try:
                await self._application.updater.stop()
                await self._application.stop()
                await self._application.shutdown()
                logger.info("Telegram bot stopped.")
            except Exception as e:
                logger.error(f"Error stopping Telegram bot: {e}")


# Singleton instance
telegram_bot = DaisyTelegramBot()
