"""
NexusAI Agent — LangGraph + NVIDIA Nemotron wrapper.

Provides an async generator interface for streaming AI responses
to the WebSocket handler in server.py.
"""

import os
import asyncio
from typing import AsyncGenerator
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


def _create_agent():
    """Create the LangGraph agent with NVIDIA Nemotron model."""
    try:
        from langchain_nvidia_ai_endpoints import ChatNVIDIA
        from langchain_core.tools import tool
        from langgraph.prebuilt import create_react_agent

        llm = ChatNVIDIA(
            model="nvidia/nemotron-3-ultra-550b-a55b",
            api_key=os.getenv("NVIDIA_API_KEY"),
            temperature=1,
            top_p=0.95,
            max_tokens=8192,
            reasoning_budget=8192,
            chat_template_kwargs={"enable_thinking": True},
        )

        # Import tools
        from backend.tools.file_tools import get_file_tools
        from backend.tools.web_tools import get_web_tools

        tools = [*get_file_tools(), *get_web_tools()]

        system_prompt = """You are NexusAI, an intelligent coding assistant.

You help with:
- Writing, debugging, and refactoring code
- Explaining concepts and algorithms
- Research and web browsing
- File management and project organization
- Running terminal commands

Rules:
1. Think carefully before answering.
2. Use tools when they are useful.
3. Provide clear, well-formatted responses with code examples.
4. Never expose API keys, passwords, or secrets.
5. Ask before performing destructive actions.
6. Use markdown formatting for clear responses.
"""

        agent = create_react_agent(
            model=llm,
            tools=tools,
            prompt=system_prompt,
        )

        return agent
    except Exception as e:
        print(f"Agent creation failed: {e}")
        return None


# Global agent instance (lazy loaded)
_agent = None


def get_agent():
    global _agent
    if _agent is None:
        _agent = _create_agent()
    return _agent


async def get_agent_response(message: str) -> AsyncGenerator[dict, None]:
    """
    Stream agent response as an async generator of chunks.
    Each chunk is a dict with 'type' and relevant data.
    """
    agent = get_agent()

    if agent is None:
        yield {"type": "token", "content": "⚠️ Agent not available. Check your NVIDIA API key and dependencies.\n"}
        return

    yield {"type": "activity", "text": "Processing with Nemotron..."}

    try:
        # Run agent in thread pool since LangGraph is sync
        result = await asyncio.to_thread(
            agent.invoke,
            {"messages": [{"role": "user", "content": message}]}
        )

        answer = result["messages"][-1].content

        # Stream the response character by character for smooth typing effect
        chunk_size = 4
        for i in range(0, len(answer), chunk_size):
            yield {"type": "token", "content": answer[i:i + chunk_size]}
            await asyncio.sleep(0.01)

    except Exception as e:
        yield {"type": "token", "content": f"\n\n⚠️ Error: {str(e)}"}
