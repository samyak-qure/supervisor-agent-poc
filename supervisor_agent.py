"""
Supervisor Agent - FastAPI app that returns AG-UI events as SSE streams.
"""

import os
from contextlib import asynccontextmanager

from ag_ui.core import RunAgentInput, UserMessage
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.ag_ui import run_ag_ui
from pydantic_ai.mcp import MCPServerStreamableHTTP
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings

load_dotenv()

PORTKEY_API_KEY = os.getenv("PORTKEY_API_KEY")
PORTKEY_BASE_URL = "https://api.portkey.ai/v1"
MODEL_SLUG = "@openrouter-09cb28/google/gemini-2.5-flash"
WORKER_MCP_URL = "http://localhost:8001/mcp"

supervisor: Agent | None = None


async def create_supervisor_agent() -> Agent:
    worker_mcp = MCPServerStreamableHTTP(url=WORKER_MCP_URL)

    portkey_client = AsyncOpenAI(
        api_key=PORTKEY_API_KEY,
        base_url=PORTKEY_BASE_URL,
    )

    return Agent(
        model=OpenAIChatModel(
            model_name=MODEL_SLUG,
            provider=OpenAIProvider(openai_client=portkey_client),
        ),
        system_prompt="""You are a supervisor agent. You don't know anything about jokes.
When users ask for jokes, delegate to the tell_joke tool.""",
        model_settings=ModelSettings(temperature=0.1),
        toolsets=[worker_mcp],
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global supervisor
    supervisor = await create_supervisor_agent()
    async with supervisor:
        yield


app = FastAPI(title="Supervisor Agent", lifespan=lifespan)


class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default-thread"


@app.post("/chat")
async def chat(request: ChatRequest):
    run_input = RunAgentInput(
        thread_id=request.thread_id,
        run_id=f"run-{os.urandom(4).hex()}",
        messages=[UserMessage(id="msg-1", content=request.message)],
        state={},
        tools=[],
        context=[],
        forwarded_props={},
    )

    async def event_stream():
        async for event_str in run_ag_ui(
            supervisor, run_input, accept="text/event-stream"
        ):
            yield event_str + "\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("supervisor_agent:app", host="0.0.0.0", port=8000, reload=True)
