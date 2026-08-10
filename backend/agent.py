"""
Daisy AI Agent — NVIDIA Nemotron & LLaMA Chat Engine.

Provides real-time streaming for AI responses, thinking reasoning tokens,
and automatic high-availability model fallback when worker queues are full.
"""

import os
import sys
import asyncio
import logging
from typing import AsyncGenerator
from dotenv import load_dotenv
from pathlib import Path

# Ensure both backend package and backend dir are in sys.path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load .env files from backend directory and root directory
load_dotenv(dotenv_path=Path(__file__).parent / ".env")
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

logger = logging.getLogger("daisy_agent")

SYSTEM_PROMPT = """You are Daisy AI, an intelligent coding and research assistant powered by NVIDIA AI endpoints.

You help with:
- Writing, debugging, and refactoring code
- Explaining concepts, architecture, and algorithms
- Research and web browsing
- File management and project organization
- Running terminal commands

Rules:
1. Think carefully before answering.
2. Provide clear, well-formatted responses with code examples.
3. Never expose API keys, passwords, or secrets.
4. Use clear markdown formatting for all responses.
"""

# Priority list of models to try if the primary model hits queue limits (ResourceExhausted / 429)
FALLBACK_MODELS = [
    os.getenv("NVIDIA_MODEL_NAME", "nvidia/nemotron-3-ultra-550b-a55b"),
    "nvidia/llama-3.1-nemotron-70b-instruct",
    "meta/llama-3.3-70b-instruct",
]


def _get_openai_client():
    """Initialize OpenAI client pointing to NVIDIA API endpoint."""
    api_key = os.getenv("NVIDIA_API_KEY")
    base_url = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")

    if not api_key or api_key == "your_nvidia_api_key_here":
        return None

    try:
        from openai import OpenAI
        return OpenAI(base_url=base_url, api_key=api_key)
    except Exception as e:
        print(f"OpenAI client creation failed: {e}")
        return None


async def get_agent_response(message: str) -> AsyncGenerator[dict, None]:
    """
    Stream agent response as an async generator of chunks.
    Automatically retries with high-availability fallback models if worker limit is reached.
    """
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key or api_key == "your_nvidia_api_key_here":
        yield {
            "type": "token",
            "content": "⚠️ NVIDIA API Key not configured. Please set `NVIDIA_API_KEY` in `backend/.env` to enable live Nemotron AI models.\n",
        }
        return

    client = _get_openai_client()
    if client is None:
        yield {"type": "token", "content": "⚠️ Could not initialize OpenAI client for NVIDIA endpoints.\n"}
        return

    max_tokens = int(os.getenv("NVIDIA_MAX_TOKENS", "16384"))
    reasoning_budget = int(os.getenv("NVIDIA_REASONING_BUDGET", "16384"))
    temperature = float(os.getenv("NVIDIA_TEMPERATURE", "1.0"))
    top_p = float(os.getenv("NVIDIA_TOP_P", "0.95"))

    # De-duplicate fallback model list
    models_to_try = []
    for m in FALLBACK_MODELS:
        if m and m not in models_to_try:
            models_to_try.append(m)

    last_exception = None

    for model_name in models_to_try:
        logger.info(f"Initiating request to model: {model_name}")
        yield {"type": "activity", "text": f"Connecting to {model_name.split('/')[-1]}..."}

        def _create_completion(target_model):
            kwargs = {
                "model": target_model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": message},
                ],
                "temperature": temperature,
                "top_p": top_p,
                "max_tokens": min(max_tokens, 4096),
                "stream": True,
            }
            # Only add extra_body for thinking models like nemotron-3-ultra
            if "nemotron-3-ultra" in target_model:
                kwargs["extra_body"] = {
                    "chat_template_kwargs": {"enable_thinking": True},
                    "reasoning_budget": reasoning_budget,
                }
            return client.chat.completions.create(**kwargs)

        try:
            completion = await asyncio.to_thread(_create_completion, model_name)
            reasoning_active = False
            has_emitted_tokens = False

            for chunk in completion:
                if not chunk.choices:
                    continue

                delta = chunk.choices[0].delta

                # Extract reasoning content ("Thinking..." phase)
                reasoning = getattr(delta, "reasoning_content", None)
                if reasoning:
                    if not reasoning_active:
                        reasoning_active = True
                        logger.info(f"Model {model_name} emitted reasoning tokens")
                        yield {"type": "activity", "text": "Thinking & Analyzing..."}

                # Extract response content
                if delta.content is not None and delta.content != "":
                    has_emitted_tokens = True
                    yield {"type": "token", "content": delta.content}
                    await asyncio.sleep(0.001)

            if has_emitted_tokens:
                logger.info(f"Successfully finished streaming response from {model_name}")
                return

        except Exception as e:
            err_str = str(e)
            last_exception = e
            logger.warning(f"Error on model {model_name}: {err_str}")
            # If rate limit / worker limit reached (33/32), try next fallback model in loop
            if "ResourceExhausted" in err_str or "request limit reached" in err_str or "429" in err_str or "overloaded" in err_str:
                logger.info(f"Switching fallback model away from {model_name}")
                yield {"type": "activity", "text": f"Worker limit reached on {model_name.split('/')[-1]}... switching to high-availability model..."}
                await asyncio.sleep(0.5)
                continue
            else:
                logger.error(f"Non-retryable model error: {err_str}")
                yield {"type": "token", "content": f"\n\n⚠️ NVIDIA API Error ({model_name}): {err_str}"}
                return

    if last_exception:
        yield {"type": "token", "content": f"\n\n⚠️ NVIDIA API Limit: Server workers are currently busy. Please retry in a few seconds.\n(Details: {str(last_exception)})"}
