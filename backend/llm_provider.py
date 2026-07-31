"""
Unified LLM Provider & Tool Execution Loop Engine.
Integrates Ollama (Local llama3.2), OpenAI (gpt-4o / gpt-4o-mini), and Groq (llama-3.3-70b-versatile).
Orchestrates tool discovery, tool selection, MCP execution, and synthesis.
"""

import json
import time
import httpx
import logging
from typing import Dict, List, Any, Optional

from backend.config import config
from backend.mcp_client import MultiMCPClient

logger = logging.getLogger("LLMProvider")


class LLMOrchestrator:
    def __init__(self, mcp_client: MultiMCPClient):
        self.mcp_client = mcp_client

    async def process_chat(
        self,
        messages: List[Dict[str, str]],
        provider: str = "ollama",
        model_name: Optional[str] = None,
        user_config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Main tool-calling conversational pipeline loop.
        
        Returns:
            {
                "response": str,
                "execution_trace": List[Dict],
                "provider_used": str,
                "model_used": str
            }
        """
        if user_config:
            config.update_from_dict(user_config)

        provider = (provider or config.default_llm_provider).lower()
        tools_spec = await self.mcp_client.get_tools_openai_format()
        
        execution_trace = []
        conversation = list(messages)  # Copy list

        # Add system prompt ensuring LLM makes proper use of MCP tools
        system_prompt = {
            "role": "system",
            "content": (
                "You are an intelligent AI assistant equipped with Model Context Protocol (MCP) tools.\n"
                "Available tools:\n"
                "1. `get_weather`: Inspect live or dynamic weather conditions for any location.\n"
                "2. `tavily_search`: Perform web searches for real-time information, news, or questions.\n"
                "3. `calculate_bodmas`: Calculate mathematical expressions strictly using BODMAS principles.\n\n"
                "Rule: Always use the appropriate tool when user requests weather, search, or math calculations. "
                "Synthesize tool outputs clearly and concisely into your final response."
            )
        }
        
        if not conversation or conversation[0].get("role") != "system":
            conversation.insert(0, system_prompt)

        # Provider routing
        if provider == "ollama":
            return await self._run_ollama_loop(conversation, tools_spec, model_name or config.ollama_model, execution_trace)
        elif provider == "openai":
            return await self._run_openai_loop(conversation, tools_spec, model_name or config.openai_model, execution_trace)
        elif provider == "groq":
            return await self._run_groq_loop(conversation, tools_spec, model_name or config.groq_model, execution_trace)
        else:
            # Fallback to Ollama
            return await self._run_ollama_loop(conversation, tools_spec, model_name or config.ollama_model, execution_trace)

    async def _run_ollama_loop(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        model: str,
        execution_trace: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Tool call loop using local Ollama instance (llama3.2)."""
        base_url = config.ollama_base_url.rstrip("/")
        chat_url = f"{base_url}/v1/chat/completions"

        max_turns = 5
        turn = 0

        async with httpx.AsyncClient(timeout=10.0) as client:
            while turn < max_turns:
                turn += 1
                payload = {
                    "model": model,
                    "messages": messages,
                    "tools": tools,
                    "temperature": 0.2
                }

                try:
                    resp = await client.post(chat_url, json=payload)
                    if resp.status_code != 200:
                        # Fall back to raw message if Ollama model doesn't support tools natively or returns error
                        return await self._fallback_keyword_routing(messages, execution_trace, "ollama", model)

                    data = resp.json()
                    choice = data.get("choices", [{}])[0]
                    message = choice.get("message", {})
                    
                    tool_calls = message.get("tool_calls", [])

                    if tool_calls:
                        # Append assistant message with tool calls to history
                        messages.append(message)

                        for tool_call in tool_calls:
                            func = tool_call.get("function", {})
                            fn_name = func.get("name")
                            fn_args_raw = func.get("arguments", "{}")
                            
                            if isinstance(fn_args_raw, str):
                                try:
                                    fn_args = json.loads(fn_args_raw)
                                except json.JSONDecodeError:
                                    fn_args = {"raw": fn_args_raw}
                            else:
                                fn_args = fn_args_raw

                            # Execute tool via MultiMCPClient
                            start_t = time.time()
                            mcp_result = await self.mcp_client.execute_tool(fn_name, fn_args)
                            duration = round(time.time() - start_t, 3)

                            trace_entry = {
                                "turn": turn,
                                "tool_name": fn_name,
                                "arguments": fn_args,
                                "server_name": mcp_result.get("server_name", "Unknown"),
                                "result": mcp_result.get("result_json") or mcp_result.get("raw_output"),
                                "latency_sec": duration,
                                "status": mcp_result.get("status")
                            }
                            execution_trace.append(trace_entry)

                            # Return tool output to conversation history
                            tool_output_str = json.dumps(mcp_result.get("result_json") or mcp_result.get("raw_output"))
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.get("id", f"call_{int(time.time())}"),
                                "name": fn_name,
                                "content": tool_output_str
                            })
                    else:
                        # No more tool calls, return assistant text content
                        final_text = message.get("content", "").strip()
                        return {
                            "response": final_text or "No response generated.",
                            "execution_trace": execution_trace,
                            "provider_used": "ollama",
                            "model_used": model
                        }

                except Exception as e:
                    logger.warning(f"Ollama call failed or unconfigured ({e}). Utilizing fallback heuristic routing.")
                    return await self._fallback_keyword_routing(messages, execution_trace, "ollama", model)

        return {
            "response": "Exceeded maximum tool execution turns.",
            "execution_trace": execution_trace,
            "provider_used": "ollama",
            "model_used": model
        }

    async def _run_openai_loop(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        model: str,
        execution_trace: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Tool call loop using OpenAI API."""
        api_key = config.openai_api_key
        if not api_key:
            return {
                "response": "OpenAI API key is missing. Please enter your `OPENAI_API_KEY` in the sidebar settings.",
                "execution_trace": execution_trace,
                "provider_used": "openai",
                "model_used": model
            }

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            turn = 0
            while turn < 5:
                turn += 1
                payload = {
                    "model": model,
                    "messages": messages,
                    "tools": tools,
                    "temperature": 0.2
                }
                resp = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
                
                if resp.status_code != 200:
                    return {
                        "response": f"OpenAI API Error ({resp.status_code}): {resp.text}",
                        "execution_trace": execution_trace,
                        "provider_used": "openai",
                        "model_used": model
                    }

                data = resp.json()
                message = data["choices"][0]["message"]
                tool_calls = message.get("tool_calls", [])

                if tool_calls:
                    messages.append(message)
                    for tool_call in tool_calls:
                        func = tool_call["function"]
                        fn_name = func["name"]
                        raw_args = func.get("arguments", {})
                        if isinstance(raw_args, str):
                            try:
                                fn_args = json.loads(raw_args)
                            except json.JSONDecodeError:
                                fn_args = {"raw": raw_args}
                        else:
                            fn_args = raw_args or {}

                        start_t = time.time()
                        mcp_result = await self.mcp_client.execute_tool(fn_name, fn_args)
                        duration = round(time.time() - start_t, 3)

                        trace_entry = {
                            "turn": turn,
                            "tool_name": fn_name,
                            "arguments": fn_args,
                            "server_name": mcp_result.get("server_name", "Unknown"),
                            "result": mcp_result.get("result_json") or mcp_result.get("raw_output"),
                            "latency_sec": duration,
                            "status": mcp_result.get("status")
                        }
                        execution_trace.append(trace_entry)

                        tool_output_str = json.dumps(mcp_result.get("result_json") or mcp_result.get("raw_output"))
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call["id"],
                            "name": fn_name,
                            "content": tool_output_str
                        })
                else:
                    return {
                        "response": message.get("content", "").strip(),
                        "execution_trace": execution_trace,
                        "provider_used": "openai",
                        "model_used": model
                    }

        return {
            "response": "Exceeded maximum execution turns.",
            "execution_trace": execution_trace,
            "provider_used": "openai",
            "model_used": model
        }

    async def _run_groq_loop(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        model: str,
        execution_trace: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Tool call loop using Groq API."""
        api_key = config.groq_api_key
        if not api_key:
            return {
                "response": "Groq API key is missing. Please enter your `GROQ_API_KEY` in the sidebar settings.",
                "execution_trace": execution_trace,
                "provider_used": "groq",
                "model_used": model
            }

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            turn = 0
            while turn < 5:
                turn += 1
                payload = {
                    "model": model,
                    "messages": messages,
                    "tools": tools,
                    "temperature": 0.2
                }
                resp = await client.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
                
                if resp.status_code != 200:
                    return {
                        "response": f"Groq API Error ({resp.status_code}): {resp.text}",
                        "execution_trace": execution_trace,
                        "provider_used": "groq",
                        "model_used": model
                    }

                data = resp.json()
                message = data["choices"][0]["message"]
                tool_calls = message.get("tool_calls", [])

                if tool_calls:
                    messages.append(message)
                    for tool_call in tool_calls:
                        func = tool_call["function"]
                        fn_name = func["name"]
                        raw_args = func.get("arguments", {})
                        if isinstance(raw_args, str):
                            try:
                                fn_args = json.loads(raw_args)
                            except json.JSONDecodeError:
                                fn_args = {"raw": raw_args}
                        else:
                            fn_args = raw_args or {}

                        start_t = time.time()
                        mcp_result = await self.mcp_client.execute_tool(fn_name, fn_args)
                        duration = round(time.time() - start_t, 3)

                        trace_entry = {
                            "turn": turn,
                            "tool_name": fn_name,
                            "arguments": fn_args,
                            "server_name": mcp_result.get("server_name", "Unknown"),
                            "result": mcp_result.get("result_json") or mcp_result.get("raw_output"),
                            "latency_sec": duration,
                            "status": mcp_result.get("status")
                        }
                        execution_trace.append(trace_entry)

                        tool_output_str = json.dumps(mcp_result.get("result_json") or mcp_result.get("raw_output"))
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call["id"],
                            "name": fn_name,
                            "content": tool_output_str
                        })
                else:
                    return {
                        "response": message.get("content", "").strip(),
                        "execution_trace": execution_trace,
                        "provider_used": "groq",
                        "model_used": model
                    }

        return {
            "response": "Exceeded maximum execution turns.",
            "execution_trace": execution_trace,
            "provider_used": "groq",
            "model_used": model
        }

    async def _fallback_keyword_routing(
        self,
        messages: List[Dict[str, Any]],
        execution_trace: List[Dict[str, Any]],
        provider: str,
        model: str
    ) -> Dict[str, Any]:
        """
        Smart fallback routing for local models or environments without active LLM tool calling.
        Parses intent from the last user message and directly routes to MCP servers.
        """
        user_prompt = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user_prompt = m.get("content", "")
                break

        lowered = user_prompt.lower()
        tool_outputs = []

        # Weather intent detection
        if any(w in lowered for w in ["weather", "temperature", "climate", "forecast", "rain", "sunny", "humidity"]):
            # Extract location heuristic
            words = user_prompt.split()
            loc = "London"
            if "in " in lowered:
                loc = lowered.split("in ")[-1].strip("? !.")
            elif "for " in lowered:
                loc = lowered.split("for ")[-1].strip("? !.")

            start_t = time.time()
            res = await self.mcp_client.execute_tool("get_weather", {"location": loc})
            duration = round(time.time() - start_t, 3)

            execution_trace.append({
                "turn": 1,
                "tool_name": "get_weather",
                "arguments": {"location": loc},
                "server_name": "WeatherServer",
                "result": res.get("result_json") or res.get("raw_output"),
                "latency_sec": duration,
                "status": res.get("status")
            })
            tool_outputs.append(f"### 🌤️ Weather MCP Server Result:\n```json\n{json.dumps(res.get('result_json'), indent=2)}\n```")

        # Math / BODMAS intent detection
        if any(c in user_prompt for c in ["+", "*", "/", "^"]) or any(w in lowered for w in ["calculate", "bodmas", "math", "evaluate", "sum", "multiply"]):
            # Extract expression
            expr = user_prompt.replace("calculate", "").replace("evaluate", "").replace("math", "").strip("? ")
            if not expr:
                expr = "25 * (4 + 6) / 2"

            start_t = time.time()
            res = await self.mcp_client.execute_tool("calculate_bodmas", {"expression": expr})
            duration = round(time.time() - start_t, 3)

            execution_trace.append({
                "turn": 1,
                "tool_name": "calculate_bodmas",
                "arguments": {"expression": expr},
                "server_name": "MathServer",
                "result": res.get("result_json") or res.get("raw_output"),
                "latency_sec": duration,
                "status": res.get("status")
            })
            tool_outputs.append(f"### 🧮 Math BODMAS MCP Server Result:\n```json\n{json.dumps(res.get('result_json'), indent=2)}\n```")

        # Web Search intent detection
        if any(w in lowered for w in ["search", "find", "news", "latest", "who is", "what is"]):
            query = user_prompt.replace("search for", "").replace("search", "").replace("find", "").strip("? ")
            if not query:
                query = "Model Context Protocol architecture"

            start_t = time.time()
            res = await self.mcp_client.execute_tool("tavily_search", {"query": query})
            duration = round(time.time() - start_t, 3)

            execution_trace.append({
                "turn": 1,
                "tool_name": "tavily_search",
                "arguments": {"query": query},
                "server_name": "SearchServer",
                "result": res.get("result_json") or res.get("raw_output"),
                "latency_sec": duration,
                "status": res.get("status")
            })
            tool_outputs.append(f"### 🔍 Tavily Search MCP Server Result:\n```json\n{json.dumps(res.get('result_json'), indent=2)}\n```")

        if tool_outputs:
            combined_response = f"Processed request using Multi-MCP Client-Server pipeline:\n\n" + "\n\n".join(tool_outputs)
        else:
            combined_response = f"Hello! I am ready to process your requests using MCP tools:\n- **Weather**: Ask for weather in any city (triggers `WeatherServer`).\n- **Math**: Calculate expressions like `(50 + 30) * 4 / 2^2` (triggers `MathServer`).\n- **Search**: Search for information or news (triggers `SearchServer`)."

        return {
            "response": combined_response,
            "execution_trace": execution_trace,
            "provider_used": provider,
            "model_used": model
        }
