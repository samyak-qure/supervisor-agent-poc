"""
Supervisor Agent - Uses run_ag_ui for AG-UI protocol streaming.

Note: MCP tool results come as complete values, not streamed chunks.
The joke agent streams internally, but returns the full result.
"""

import asyncio
import json
import os
from datetime import datetime

from ag_ui.core import EventType, RunAgentInput, UserMessage
from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.ag_ui import run_ag_ui
from pydantic_ai.mcp import MCPServerStreamableHTTP
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings

load_dotenv()

# ============ CONFIGURATION (Replace with your values) ============
PORTKEY_API_KEY = os.getenv("PORTKEY_API_KEY")
PORTKEY_BASE_URL = "https://api.portkey.ai/v1"
MODEL_SLUG = "@openrouter-09cb28/google/gemini-2.5-flash"
WORKER_MCP_URL = "http://localhost:8001/mcp"
# ===================================================================


def timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def print_event(event_type: str, content: str, color: str = "white"):
    """Print event with color and timestamp."""
    colors = {
        "green": "\033[92m",
        "blue": "\033[94m",
        "yellow": "\033[93m",
        "cyan": "\033[96m",
        "magenta": "\033[95m",
        "red": "\033[91m",
        "white": "\033[97m",
        "gray": "\033[90m",
        "reset": "\033[0m",
    }
    c = colors.get(color, colors["white"])
    print(f"{c}[{timestamp()}] {event_type}: {content}\033[0m")


def parse_sse_event(event_str: str) -> dict | None:
    """Parse SSE format event string."""
    line = event_str.strip()
    if line.startswith("data: "):
        event_data = line[6:]
    else:
        event_data = line
    if not event_data:
        return None
    return json.loads(event_data)


async def create_supervisor_agent() -> Agent:
    """Create the supervisor agent with MCP toolset."""
    worker_mcp = MCPServerStreamableHTTP(url=WORKER_MCP_URL)

    portkey_client = AsyncOpenAI(
        api_key=PORTKEY_API_KEY,
        base_url=PORTKEY_BASE_URL,
    )

    supervisor = Agent(
        model=OpenAIChatModel(
            model_name=MODEL_SLUG,
            provider=OpenAIProvider(openai_client=portkey_client),
        ),
        system_prompt="""You are a supervisor agent. You don't know anything about jokes.
When users ask for jokes, delegate to the tell_joke tool.""",
        model_settings=ModelSettings(temperature=0.1),
        toolsets=[worker_mcp],
    )

    return supervisor


async def main():
    print("\n" + "=" * 60)
    print("SUPERVISOR AGENT - AG-UI STREAMING POC")
    print("=" * 60)
    print("\nMake sure joke_agent_server.py is running on port 8001\n")

    user_message = "Tell me a joke about programming"
    print(f"USER: {user_message}\n")
    print("-" * 60)
    print("AG-UI EVENT STREAM:")
    print("-" * 60 + "\n")

    # Create AG-UI run input
    run_input = RunAgentInput(
        thread_id="demo-thread",
        run_id="demo-run",
        messages=[UserMessage(id="msg-1", content=user_message)],
        state={},
        tools=[],
        context=[],
        forwarded_props={},
    )

    # Buffer for tool call arguments
    tool_args_buffers: dict[str, list[str]] = {}
    tool_names: dict[str, str] = {}

    supervisor = await create_supervisor_agent()

    # Stream using run_ag_ui
    async with supervisor:
        async for event_str in run_ag_ui(
            supervisor, run_input, accept="text/event-stream"
        ):
            event = parse_sse_event(event_str)
            if not event:
                continue

            event_type = event.get("type")

            # Handle each AG-UI event type
            if event_type == EventType.RUN_STARTED:
                print_event("RUN_STARTED", f"thread={event.get('threadId')}", "green")

            elif event_type == EventType.TEXT_MESSAGE_START:
                print_event("TEXT_MESSAGE_START", f"role={event.get('role')}", "blue")

            elif event_type == EventType.TEXT_MESSAGE_CONTENT:
                delta = event.get("delta", "")
                print(f"\033[94m{delta}\033[0m", end="", flush=True)

            elif event_type == EventType.TEXT_MESSAGE_END:
                print()  # newline
                print_event("TEXT_MESSAGE_END", "", "blue")

            elif event_type == EventType.TOOL_CALL_START:
                tool_id = event.get("toolCallId")
                tool_name = event.get("toolCallName")
                tool_names[tool_id] = tool_name
                tool_args_buffers[tool_id] = []
                print_event(
                    "TOOL_CALL_START", f"{tool_name} (id={tool_id[:8]}...)", "yellow"
                )

            elif event_type == EventType.TOOL_CALL_ARGS:
                # Buffer args - don't print yet
                tool_id = event.get("toolCallId")
                delta = event.get("delta", "")
                if tool_id in tool_args_buffers:
                    tool_args_buffers[tool_id].append(delta)

            elif event_type == EventType.TOOL_CALL_END:
                tool_id = event.get("toolCallId")
                tool_name = tool_names.get(tool_id, "unknown")
                # Print complete buffered args
                complete_args = "".join(tool_args_buffers.get(tool_id, []))
                print_event("TOOL_CALL_ARGS", f"{complete_args}", "cyan")
                print_event("TOOL_CALL_END", f"{tool_name}", "yellow")

            elif event_type == EventType.TOOL_CALL_RESULT:
                tool_id = event.get("toolCallId")
                tool_name = tool_names.get(tool_id, "unknown")
                result = event.get("content", "")
                print_event("TOOL_RESULT", f"{tool_name}:", "magenta")
                print(f"\033[95m{result}\033[0m")

            elif event_type == EventType.RUN_FINISHED:
                print_event("RUN_FINISHED", "", "green")

            elif event_type == EventType.RUN_ERROR:
                print_event("RUN_ERROR", event.get("message", "Unknown error"), "red")

            else:
                # Log other events
                print_event("EVENT", f"{event_type}", "gray")

    print("\n" + "-" * 60)
    print_event("DEMO_COMPLETE", "Supervisor finished", "green")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
