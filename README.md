# Supervisor Agent POC - MCP Streaming with AG-UI

Demonstrates **true MCP streaming** with **AG-UI protocol** output.

## Architecture

```
User
  │
  ▼
Supervisor Agent (Pydantic AI + run_ag_ui)
  │
  │  AG-UI events: RUN_STARTED, TEXT_MESSAGE_*, TOOL_CALL_*, etc.
  │
  │  MCP tool call via MCPServerStreamableHTTP
  ▼
MCP Server (FastMCP, streamable-http)
  │
  ▼
Worker Agent (Joke Agent)
  │
  ├─ yield {"type": "progress", "chunk": "..."}
  ├─ yield {"type": "progress", "chunk": "..."}
  ▼
Streams through MCP → TOOL_CALL_RESULT
```

## Key Patterns

**Worker MCP Tool (yields to stream):**
```python
@mcp.tool()
async def tell_joke(topic: str):
    async with worker_agent.run_stream(...) as stream:
        async for chunk in stream.stream_text():
            yield {"type": "progress", "chunk": chunk}
    yield {"type": "done"}
```

**Supervisor using run_ag_ui:**
```python
run_input = RunAgentInput(
    thread_id="demo-thread",
    run_id="demo-run",
    messages=[UserMessage(id="msg-1", content=user_message)],
)

async for event_str in run_ag_ui(supervisor, run_input, accept="text/event-stream"):
    event = parse_sse_event(event_str)
    # Handle AG-UI events...
```

## Setup

Configure in both files:
```python
PORTKEY_API_KEY = "your-key"
PORTKEY_BASE_URL = "https://api.portkey.ai/v1"
MODEL_SLUG = "google/gemini-2.5-flash"
```

## Run

**Terminal 1 - Worker MCP Server:**
```bash
python poc/joke_agent_server.py
```

**Terminal 2 - Supervisor:**
```bash
python poc/supervisor_agent.py
```

## Expected Output

```
============================================================
SUPERVISOR AGENT - AG-UI STREAMING POC
============================================================

USER: Tell me a joke about programming

------------------------------------------------------------
AG-UI EVENT STREAM:
------------------------------------------------------------

[12:34:56.100] RUN_STARTED: thread=demo-thread
[12:34:56.200] TOOL_CALL_START: tell_joke (id=abc123...)
[12:34:56.800] TOOL_CALL_ARGS: {"topic": "programming"}
[12:34:56.801] TOOL_CALL_END: tell_joke
[12:34:57.500] TOOL_RESULT: tell_joke:
[{"type": "progress", "chunk": "Why"}, {"type": "progress", "chunk": " do"}...]
[12:34:57.600] TEXT_MESSAGE_START: role=assistant
That's a classic programmer joke!
[12:34:57.800] TEXT_MESSAGE_END:
[12:34:57.801] RUN_FINISHED:

------------------------------------------------------------
[12:34:57.802] DEMO_COMPLETE: Supervisor finished
============================================================
```

## AG-UI Events

| Event | Description |
|-------|-------------|
| `RUN_STARTED` | Agent run begins |
| `TEXT_MESSAGE_START` | Assistant message begins |
| `TEXT_MESSAGE_CONTENT` | Streamed text chunks |
| `TEXT_MESSAGE_END` | Assistant message ends |
| `TOOL_CALL_START` | Tool invocation begins |
| `TOOL_CALL_ARGS` | Buffered, emitted at end |
| `TOOL_CALL_END` | Tool call complete |
| `TOOL_CALL_RESULT` | Result from MCP tool |
| `RUN_FINISHED` | Agent run complete |
