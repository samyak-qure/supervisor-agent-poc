"""
Joke Agent MCP Server - Worker agent exposed via MCP.

Note: MCP tool results don't stream through pydantic-ai - the tool
collects all chunks internally and returns the complete response.
"""

import os

from dotenv import load_dotenv
from fastmcp import FastMCP
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

load_dotenv()

# ============ CONFIGURATION (Replace with your values) ============
PORTKEY_API_KEY = os.getenv("PORTKEY_API_KEY")
PORTKEY_BASE_URL = "https://api.portkey.ai/v1"
MODEL_SLUG = "@openrouter-09cb28/google/gemini-2.5-flash"
# ===================================================================

mcp = FastMCP("JokeAgent")

# Create the worker agent
portkey_client = AsyncOpenAI(
    api_key=PORTKEY_API_KEY,
    base_url=PORTKEY_BASE_URL,
)

joke_agent = Agent(
    model=OpenAIChatModel(
        model_name=MODEL_SLUG,
        provider=OpenAIProvider(openai_client=portkey_client),
    ),
    system_prompt="You are a hilarious comedian. Tell short, funny jokes.",
)


@mcp.tool()
async def tell_joke(topic: str) -> str:
    """
    Tell a joke about the given topic.

    Args:
        topic: The topic to tell a joke about
    """
    # full_response = ""

    # # Stream from worker agent (internally)
    # async with joke_agent.run_stream(f"Tell me a joke about {topic}") as stream:
    #     async for chunk in stream.stream_text():
    #         full_response += chunk
    #         print(f"[STREAMING]: {chunk}", end="", flush=True)

    # print()  # newline after streaming
    # return full_response
    output = await joke_agent.run(f"Tell me a joke about {topic}")
    return output.output


if __name__ == "__main__":
    print("Starting Joke Agent MCP Server on http://localhost:8001/mcp")
    print("Press Ctrl+C to stop")
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8001)
