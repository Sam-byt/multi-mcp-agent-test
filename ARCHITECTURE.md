# 🏗️ Technical Architecture & Design Document: Multi-MCP Pipeline

This document explains the technical architecture, design patterns, protocol details, and execution pipeline of the **Multi-MCP Client-Server System**.

---

## 1. Executive Summary & Concept

The **Model Context Protocol (MCP)** is an open standard developed to standardize how AI models interact with external tools, APIs, databases, and contextual data sources.

Instead of writing tightly coupled, monolithic integrations for every API, MCP separates responsibility into:
- **MCP Servers**: Light, isolated micro-services exposing specific capabilities (tools, resources, prompts).
- **MCP Client**: An orchestrator that manages server subprocesses, discovers tool capabilities, translates schemas into standard LLM format, routes calls, and returns synthesized answers.

This project implements a complete **Multi-MCP Client-Server Architecture** running over **stdio (JSON-RPC 2.0)** transport with a **FastAPI backend** and **Streamlit frontend**.

---

## 2. System Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Frontend as Streamlit UI
    participant Backend as FastAPI Server
    participant Manager as Multi-MCP Client Manager
    participant LLM as LLM Provider (Ollama / Groq / OpenAI)
    participant Weather as Weather MCP Server
    participant Search as Tavily Search MCP Server
    participant Math as BODMAS Math MCP Server

    User->>Frontend: Submit prompt ("Check Tokyo weather & calculate 25*4")
    Frontend->>Backend: POST /api/chat (messages, provider, keys)
    Backend->>Manager: Pass messages & active config
    Manager->>LLM: Send messages + Aggregated MCP Tool Schemas
    
    alt LLM selects Weather Tool
        LLM-->>Manager: Tool Call Request: get_weather("Tokyo")
        Manager->>Weather: Stdio JSON-RPC: call_tool("get_weather")
        Weather-->>Manager: Return Weather JSON Output
    else LLM selects Math Tool
        LLM-->>Manager: Tool Call Request: calculate_bodmas("25*4")
        Manager->>Math: Stdio JSON-RPC: call_tool("calculate_bodmas")
        Math-->>Manager: Return Math JSON Output
    end

    Manager->>LLM: Append Tool Result to Conversation & Re-query
    LLM-->>Manager: Return Final Synthesized Response
    Manager-->>Backend: Return Response + Execution Trace
    Backend-->>Frontend: JSON Response + Execution Trace
    Frontend->>User: Render Answer + Interactive Trace Cards
```

---

## 3. Core Components Breakdown

```
+-------------------------------------------------------------------+
|                        Streamlit Frontend                         |
|  - Provider Selector (Ollama / Groq / OpenAI)                    |
|  - Interactive Chat History & Live MCP Server Trace Telemetry     |
+-------------------------------------------------------------------+
                                 | (HTTP REST)
                                 v
+-------------------------------------------------------------------+
|                         FastAPI Backend                           |
|  - Lifecycle Management (/api/health, /api/tools, /api/chat)      |
+-------------------------------------------------------------------+
                                 |
                                 v
+-------------------------------------------------------------------+
|                     Multi-MCP Client Manager                      |
|  - Spawns Stdio Subprocess Sessions                               |
|  - Tool Discovery & Namespaced Server Routing                     |
+-------------------------------------------------------------------+
        | (Stdio JSON-RPC)       | (Stdio JSON-RPC)       | (Stdio JSON-RPC)
        v                        v                        v
+---------------+        +---------------+        +---------------+
| Weather MCP   |        | Tavily Search |        | BODMAS Math   |
| Server        |        | MCP Server    |        | MCP Server    |
+---------------+        +---------------+        +---------------+
```

---

## 4. Multi-MCP Client Session & Protocol Flow

### Step 1: Subprocess Spawning & Session Initialization
The `MultiMCPClient` initializes async subprocesses for each server script:
```python
server_params = StdioServerParameters(
    command=sys.executable,
    args=["backend/servers/weather_server.py"],
    env=env
)
```
Communication occurs over `stdin` and `stdout` using standard **JSON-RPC 2.0**.

### Step 2: Tool Discovery & Schema Translation
Upon connection, the client issues `initialize()` followed by `list_tools()`.
Each tool's JSON schema (Pydantic / FastMCP) is converted into the standard OpenAI Function format:
```json
{
  "type": "function",
  "function": {
    "name": "calculate_bodmas",
    "description": "Perform accurate mathematical calculations following BODMAS principle",
    "parameters": {
      "type": "object",
      "properties": {
        "expression": {"type": "string"}
      },
      "required": ["expression"]
    }
  }
}
```

### Step 3: Execution Loop & Re-synthesis
1. User prompt sent to LLM alongside tool schemas.
2. LLM generates a response with `tool_calls`.
3. Client executes `call_tool(tool_name, arguments)` on target MCP Server.
4. Tool returns structured data (`CallToolResult`).
5. Client appends tool execution result with `role: "tool"` back to conversation payload.
6. LLM processes tool result to generate a final natural language response.

---

## 5. Detailed Breakdown of the 3 MCP Servers

### 1. Weather MCP Server (`backend/servers/weather_server.py`)
- **Exposed Tool**: `get_weather(location: str, units: str, api_key: str)`
- **Mechanism**: Calls OpenWeatherMap REST API when key is available; provides realistic dynamic mock fallback when unconfigured.

### 2. Tavily Search MCP Server (`backend/servers/search_server.py`)
- **Exposed Tool**: `tavily_search(query: str, search_depth: str, max_results: int)`
- **Mechanism**: Connects to Tavily Web Search API to retrieve curated snippets, scores, and direct answers.

### 3. BODMAS Math MCP Server (`backend/servers/math_server.py`)
- **Exposed Tool**: `calculate_bodmas(expression: str)`
- **Mechanism**: Safe AST evaluation supporting BODMAS order:
  $$\text{Brackets ()} \longrightarrow \text{Exponents (\^{} or **)} \longrightarrow \text{Division (/) \& Multiplication (*)} \longrightarrow \text{Addition (+) \& Subtraction (-)}$$
- Replaces `^` with `**`, parses node trees recursively, prevents arbitrary code execution, and returns step-by-step order explanation.

---

## 6. How to Extend with New MCP Servers

Adding a new MCP server to this pipeline requires only 3 simple steps:
1. **Create the Server**: Define a new FastMCP server file in `backend/servers/my_new_server.py`.
2. **Register in Client**: Add the server name and file path to `server_configs` dictionary in `backend/mcp_client.py`.
3. **Restart Backend**: The Multi-MCP manager automatically discovers and registers all new tools on startup!
