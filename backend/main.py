"""
FastAPI Backend Application for Multi-MCP Pipeline.
Exposes REST endpoints for Streamlit frontend interaction and handles MCP lifecycle.
"""

import sys
import os
from typing import Dict, List, Any, Optional
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.config import config
from backend.mcp_client import MultiMCPClient
from backend.llm_provider import LLMOrchestrator

# Global references
mcp_client = MultiMCPClient()
orchestrator = LLMOrchestrator(mcp_client)


import logging

logger = logging.getLogger("FastAPIApp")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager: Initialize MCP client and servers on startup, close on shutdown."""
    logger.info("Initializing Multi-MCP Client and launching MCP Servers...")
    tools = await mcp_client.initialize()
    logger.info(f"Discovered {len(tools)} MCP tools across active servers.")
    yield
    logger.info("Shutting down Multi-MCP Client sessions...")
    await mcp_client.shutdown()


app = FastAPI(
    title="Multi-MCP Client-Server API",
    description="Backend service managing Model Context Protocol (MCP) servers and LLM tool execution.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for Streamlit / external clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic Schemas
class MessageItem(BaseModel):
    role: str = Field(..., description="Role: 'user', 'assistant', 'system', or 'tool'")
    content: str = Field(..., description="Text message content")


class ChatRequest(BaseModel):
    messages: List[MessageItem]
    provider: Optional[str] = Field("ollama", description="LLM provider: 'ollama', 'groq', 'openai'")
    model_name: Optional[str] = Field(None, description="Specific model identifier")
    api_keys: Optional[Dict[str, str]] = Field(None, description="Optional dynamic API keys override")


class ConfigUpdateRequest(BaseModel):
    weather_api_key: Optional[str] = None
    tavily_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    ollama_base_url: Optional[str] = None
    ollama_model: Optional[str] = None
    openai_model: Optional[str] = None
    groq_model: Optional[str] = None


@app.get("/")
async def root():
    return {
        "service": "Multi-MCP Pipeline Backend",
        "status": "running",
        "docs": "/docs",
        "active_mcp_servers": list(mcp_client.sessions.keys()),
        "discovered_tools_count": len(mcp_client.discovered_tools)
    }


@app.get("/api/health")
async def health_check():
    """Return backend health status and active MCP server statuses."""
    return {
        "status": "healthy",
        "mcp_servers": {
            server_name: "active" if session else "disconnected"
            for server_name, session in mcp_client.sessions.items()
        },
        "tools_discovered": [t["name"] for t in mcp_client.discovered_tools],
        "config": config.to_dict()
    }


@app.get("/api/tools")
async def list_tools():
    """List all registered MCP tools and their detailed schemas."""
    return {
        "status": "success",
        "count": len(mcp_client.discovered_tools),
        "tools": mcp_client.discovered_tools
    }


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    """
    Process conversation request through LLM and execute any requested MCP tools.
    """
    if not request.messages:
        raise HTTPException(status_code=400, detail="Messages payload cannot be empty.")

    # Update runtime config if keys are passed in request
    if request.api_keys:
        config.update_from_dict(request.api_keys)

    formatted_msgs = [{"role": m.role, "content": m.content} for m in request.messages]

    result = await orchestrator.process_chat(
        messages=formatted_msgs,
        provider=request.provider,
        model_name=request.model_name
    )
    return result


class DirectToolExecuteRequest(BaseModel):
    tool_name: str = Field(..., description="Name of the MCP tool to query directly (e.g. get_weather, tavily_search, calculate_bodmas)")
    arguments: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Arguments dictionary for the tool")


@app.post("/api/tools/execute")
async def execute_tool_directly(req: DirectToolExecuteRequest):
    """Directly query/execute an individual MCP tool with custom input arguments."""
    result = await mcp_client.execute_tool(req.tool_name, req.arguments or {})
    return result


@app.get("/api/logs")
async def get_execution_logs():
    """Retrieve history log stream of all MCP tool executions."""
    return {
        "status": "success",
        "count": len(mcp_client.execution_logs),
        "logs": list(reversed(mcp_client.execution_logs))
    }


@app.delete("/api/logs")
async def clear_execution_logs():
    """Clear execution log history."""
    mcp_client.execution_logs.clear()
    return {"status": "cleared", "count": 0}


@app.post("/api/config")
async def update_config(req: ConfigUpdateRequest):
    """Dynamically update backend API keys and model configurations."""
    config.update_from_dict(req.model_dump(exclude_unset=True))
    return {
        "status": "updated",
        "config": config.to_dict()
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
