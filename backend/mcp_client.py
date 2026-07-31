"""
Multi-MCP Client Manager.
Spawns and manages sessions with multiple MCP servers over stdio transport.
Handles tool aggregation, schema conversion, and tool call routing across servers.
"""

import sys
import os
import asyncio
import json
import logging
from typing import Dict, List, Any, Optional
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from backend.config import config

logger = logging.getLogger("MultiMCPClient")
logging.basicConfig(level=logging.INFO)


class MultiMCPClient:
    def __init__(self):
        self.exit_stack = AsyncExitStack()
        self.sessions: Dict[str, ClientSession] = {}
        self.tool_to_server: Dict[str, str] = {}
        self.discovered_tools: List[Dict[str, Any]] = []
        self.execution_logs: List[Dict[str, Any]] = []

    async def initialize(self):
        """
        Connect to all configured MCP servers via stdio transport and discover available tools.
        """
        base_dir = os.path.dirname(os.path.abspath(__file__))
        server_configs = {
            "WeatherServer": os.path.join(base_dir, "servers", "weather_server.py"),
            "SearchServer": os.path.join(base_dir, "servers", "search_server.py"),
            "MathServer": os.path.join(base_dir, "servers", "math_server.py"),
        }

        self.discovered_tools = []
        self.tool_to_server = {}

        for server_name, script_path in server_configs.items():
            if not os.path.exists(script_path):
                logger.error(f"MCP server script not found: {script_path}")
                continue

            try:
                # Set up environment variables with keys
                env = os.environ.copy()
                env["WEATHER_API_KEY"] = config.weather_api_key
                env["TAVILY_API_KEY"] = config.tavily_api_key

                server_params = StdioServerParameters(
                    command=sys.executable,
                    args=[script_path],
                    env=env
                )

                read_stream, write_stream = await self.exit_stack.enter_async_context(
                    stdio_client(server_params)
                )
                session = await self.exit_stack.enter_async_context(
                    ClientSession(read_stream, write_stream)
                )
                await session.initialize()

                self.sessions[server_name] = session

                # Fetch tools list from server
                tools_response = await session.list_tools()
                for tool in tools_response.tools:
                    schema = getattr(tool, "input_schema", getattr(tool, "inputSchema", {}))
                    if hasattr(schema, "model_dump"):
                        schema = schema.model_dump()

                    tool_info = {
                        "name": tool.name,
                        "description": tool.description or "",
                        "input_schema": schema,
                        "server_name": server_name
                    }
                    self.discovered_tools.append(tool_info)
                    self.tool_to_server[tool.name] = server_name
                    logger.info(f"Registered MCP tool '{tool.name}' from {server_name}")

            except Exception as e:
                logger.error(f"Failed to connect to MCP Server '{server_name}': {e}")

        return self.discovered_tools

    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Route and execute a tool call on the appropriate MCP server.
        """
        import time
        from datetime import datetime

        start_time = time.time()
        timestamp_str = datetime.now().strftime("%H:%M:%S")

        server_name = self.tool_to_server.get(tool_name)
        if not server_name or server_name not in self.sessions:
            err_res = {
                "status": "error",
                "message": f"Tool '{tool_name}' is not registered with any active MCP server."
            }
            self.execution_logs.append({
                "timestamp": timestamp_str,
                "tool_name": tool_name,
                "server_name": server_name or "Unknown",
                "arguments": arguments,
                "status": "error",
                "latency_sec": 0.0,
                "output": err_res
            })
            return err_res

        session = self.sessions[server_name]
        try:
            # Pass dynamic API keys if tool accepts them and they are present in config
            if tool_name == "get_weather" and config.weather_api_key and "api_key" not in arguments:
                arguments["api_key"] = config.weather_api_key
            elif tool_name == "tavily_search" and config.tavily_api_key and "api_key" not in arguments:
                arguments["api_key"] = config.tavily_api_key

            result = await session.call_tool(tool_name, arguments)
            duration = round(time.time() - start_time, 3)
            
            # Unpack response content
            content_list = []
            for item in result.content:
                if hasattr(item, "text"):
                    content_list.append(item.text)
                else:
                    content_list.append(str(item))

            combined_text = "\n".join(content_list)
            
            # Attempt parsing JSON output if available
            try:
                parsed_json = json.loads(combined_text)
                ret = {
                    "status": "success",
                    "server_name": server_name,
                    "tool_name": tool_name,
                    "result_json": parsed_json,
                    "raw_output": combined_text
                }
            except json.JSONDecodeError:
                ret = {
                    "status": "success",
                    "server_name": server_name,
                    "tool_name": tool_name,
                    "raw_output": combined_text
                }

            self.execution_logs.append({
                "timestamp": timestamp_str,
                "tool_name": tool_name,
                "server_name": server_name,
                "arguments": arguments,
                "status": "success",
                "latency_sec": duration,
                "output": ret.get("result_json") or combined_text
            })
            return ret

        except Exception as e:
            duration = round(time.time() - start_time, 3)
            logger.error(f"Execution error on tool '{tool_name}' ({server_name}): {e}")
            err_ret = {
                "status": "error",
                "server_name": server_name,
                "tool_name": tool_name,
                "message": f"Error executing tool '{tool_name}': {str(e)}"
            }
            self.execution_logs.append({
                "timestamp": timestamp_str,
                "tool_name": tool_name,
                "server_name": server_name,
                "arguments": arguments,
                "status": "error",
                "latency_sec": duration,
                "output": err_ret
            })
            return err_ret

    async def get_tools_openai_format(self) -> List[Dict[str, Any]]:
        """
        Convert discovered MCP tools into OpenAI / Ollama JSON tool specifications.
        """
        openai_tools = []
        for tool in self.discovered_tools:
            openai_tools.append({
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["input_schema"]
                }
            })
        return openai_tools

    async def shutdown(self):
        """Clean up and close all MCP server sessions."""
        try:
            await self.exit_stack.aclose()
        except Exception as e:
            logger.warning(f"Error during MultiMCPClient shutdown: {e}")
