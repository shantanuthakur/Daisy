import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

# Load .env from root directory or parent directory
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")
load_dotenv()

# ============================================================
# 1. NVIDIA MODEL
# ============================================================

llm = ChatNVIDIA(
    model="nvidia/nemotron-3-ultra-550b-a55b",
    api_key=os.getenv("NVIDIA_API_KEY"),
    temperature=1,
    top_p=0.95,
    max_tokens=8192,
    reasoning_budget=8192,
    chat_template_kwargs={
        "enable_thinking": True
    },
)


# ============================================================
# 2. TOOLS
# ============================================================

@tool
def calculator(expression: str) -> str:
    """
    Calculate a mathematical expression.
    Example: 25 * 40
    """

    try:
        # Basic demo calculator.
        # We will replace this with a safer implementation later.
        result = eval(
            expression,
            {"__builtins__": {}},
            {}
        )

        return str(result)

    except Exception as e:
        return f"Calculator error: {e}"


# ============================================================
# 3. AGENT
# ============================================================

SYSTEM_PROMPT = """
You are Daisy AI, an intelligent coding and research assistant.

You are helpful, careful, and practical.

Your job is to help me with:
- programming
- research
- calculations
- files
- project work
- writing
- debugging

Rules:

1. Think carefully before answering.
2. Use tools when they are useful.
3. Never pretend you performed an action that you did not perform.
4. Explain important assumptions.
5. Never expose API keys, passwords, or secrets.
6. Ask before performing destructive actions.
"""

agent = create_react_agent(
    model=llm,
    tools=[calculator],
    prompt=SYSTEM_PROMPT,
)


# ============================================================
# 4. CHAT LOOP
# ============================================================

if __name__ == "__main__":
    print()
    print("=" * 60)
    print("        DAISY AI AGENT (CLI Mode)")
    print("=" * 60)
    print()
    print("Type 'exit' to quit.")
    print()

    while True:

        user_input = input("You: ")

        if user_input.lower().strip() in ["exit", "quit"]:
            print("Goodbye!")
            break

        try:

            result = agent.invoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": user_input,
                        }
                    ]
                }
            )

            answer = result["messages"][-1].content

            print()
            print("Agent:", answer)
            print()

        except Exception as e:

            print()
            print("ERROR:", e)
            print()
