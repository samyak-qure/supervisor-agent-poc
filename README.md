# Supervisor Agent POC

A supervisor agent that delegates work to MCP-based worker agents and streams results back as **Server-Sent Events (SSE)** using the **AG-UI protocol**.

Built with FastAPI, Pydantic AI, and FastMCP.

## Architecture

```
Client (curl / browser / frontend)
  │
  │  POST /chat  {"message": "..."}
  │
  ▼
Supervisor Agent (FastAPI + Pydantic AI)      :8000
  │
  │  SSE stream of AG-UI events
  │  (RUN_STARTED, TEXT_MESSAGE_*, TOOL_CALL_*, etc.)
  │
  │  MCP tool call via Streamable HTTP
  ▼
Joke Agent MCP Server (FastMCP)               :8001
  │
  ▼
Worker Agent (Pydantic AI)
  │
  ▼
LLM (Gemini via Portkey)
```

## Setup

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

### Install dependencies

```bash
uv sync
```

### Configure environment

Create a `.env` file:

```
PORTKEY_API_KEY=your-portkey-api-key
```

## Run

**Terminal 1 — Start the worker MCP server:**

```bash
python joke_agent_server.py
# Listening on http://localhost:8001/mcp
```

**Terminal 2 — Start the supervisor FastAPI server:**

```bash
python supervisor_agent.py
# Listening on http://localhost:8000
```

## API

### `POST /chat`

Send a message and receive an SSE stream of AG-UI events.

**Request body:**

| Field       | Type   | Default            | Description          |
|-------------|--------|--------------------|----------------------|
| `message`   | string | *(required)*       | The user message     |
| `thread_id` | string | `"default-thread"` | Conversation thread  |

**Example:**

```bash
curl -N -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me a joke about programming"}'
```

**Response** — an SSE stream of AG-UI events:

```
data: {"type":"RUN_STARTED","threadId":"default-thread","runId":"run-a1b2c3d4"}

data: {"type":"TOOL_CALL_START","toolCallId":"...","toolCallName":"tell_joke"}

data: {"type":"TOOL_CALL_ARGS","toolCallId":"...","delta":"{\"topic\":\"programming\"}"}

data: {"type":"TOOL_CALL_END","toolCallId":"..."}

data: {"type":"TOOL_CALL_RESULT","toolCallId":"...","content":"Why do programmers..."}

data: {"type":"TEXT_MESSAGE_START","messageId":"...","role":"assistant"}

data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"...","delta":"Here's a"}

data: {"type":"TEXT_MESSAGE_CONTENT","messageId":"...","delta":" joke for you..."}

data: {"type":"TEXT_MESSAGE_END","messageId":"..."}

data: {"type":"RUN_FINISHED","threadId":"default-thread","runId":"run-a1b2c3d4"}
```

### `GET /health`

Returns `{"status": "ok"}`.

## AG-UI Event Types

| Event                  | Description                    |
|------------------------|--------------------------------|
| `RUN_STARTED`          | Agent run begins               |
| `TEXT_MESSAGE_START`   | Assistant message begins       |
| `TEXT_MESSAGE_CONTENT` | Streamed text chunk            |
| `TEXT_MESSAGE_END`     | Assistant message ends         |
| `TOOL_CALL_START`      | Tool invocation begins         |
| `TOOL_CALL_ARGS`       | Tool arguments (streamed)      |
| `TOOL_CALL_END`        | Tool call complete             |
| `TOOL_CALL_RESULT`     | Result returned from MCP tool  |
| `RUN_FINISHED`         | Agent run complete             |
| `RUN_ERROR`            | Agent run failed               |

## Project Structure

```
├── supervisor_agent.py    # FastAPI app — supervisor with SSE streaming
├── joke_agent_server.py   # FastMCP server — joke worker agent
├── pyproject.toml
└── .env                   # PORTKEY_API_KEY
```
