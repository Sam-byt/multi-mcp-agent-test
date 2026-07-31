"""
Streamlit Frontend Application for Multi-MCP Client-Server Pipeline.
Features modern glassmorphism styling, multi-provider LLM selector, API key drawer,
live MCP server health telemetry, direct MCP tool runner, and real-time execution audit logs.
"""

import streamlit as st
import requests
import json
import os
import time
from datetime import datetime

# Backend URL Configuration
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

# Page Configuration
st.set_page_config(
    page_title="Multi-MCP Client-Server Pipeline",
    page_icon="🔌",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject Custom Modern Glassmorphic CSS Styling
st.markdown("""
<style>
    /* Dark Glassmorphic Styling */
    .stApp {
        background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #0f172a 100%);
        color: #f8fafc;
    }
    
    /* Header Card */
    .header-card {
        background: rgba(30, 41, 59, 0.7);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 20px 24px;
        margin-bottom: 20px;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);
    }
    
    .header-title {
        font-size: 2.2rem;
        font-weight: 800;
        background: linear-gradient(90deg, #6366f1, #a855f7, #ec4899);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    
    .header-subtitle {
        color: #94a3b8;
        font-size: 0.95rem;
        margin-top: 6px;
    }
    
    /* Tool Execution Trace Card */
    .trace-card {
        background: rgba(15, 23, 42, 0.85);
        border-left: 4px solid #6366f1;
        border-radius: 8px;
        padding: 14px;
        margin: 10px 0;
        font-family: 'Courier New', Courier, monospace;
        font-size: 0.9rem;
    }
    
    .server-badge {
        display: inline-block;
        background: #312e81;
        color: #c7d2fe;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 12px;
        margin-right: 8px;
        text-transform: uppercase;
    }
    
    .tool-badge {
        display: inline-block;
        background: #065f46;
        color: #a7f3d0;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 12px;
        margin-right: 8px;
    }
    
    .status-badge-success {
        display: inline-block;
        background: rgba(16, 185, 129, 0.2);
        color: #10b981;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 12px;
        border: 1px solid rgba(16, 185, 129, 0.4);
    }
    
    .status-badge-error {
        display: inline-block;
        background: rgba(239, 68, 68, 0.2);
        color: #ef4444;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 12px;
        border: 1px solid rgba(239, 68, 68, 0.4);
    }
    
    /* Status indicators */
    .status-online {
        color: #10b981;
        font-weight: bold;
    }
    
    .status-offline {
        color: #ef4444;
        font-weight: bold;
    }
    
    /* Log entry card */
    .log-card {
        background: rgba(30, 41, 59, 0.6);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 10px;
        padding: 12px 16px;
        margin-bottom: 10px;
    }
    
    /* Button overrides */
    .stButton>button {
        border-radius: 10px;
        background: linear-gradient(90deg, #4f46e5, #7c3aed);
        color: white;
        border: none;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.4);
    }
</style>
""", unsafe_allow_html=True)


# Initialize Session State
if "messages" not in st.session_state:
    st.session_state.messages = []

if "weather_api_key" not in st.session_state:
    st.session_state.weather_api_key = os.getenv("WEATHER_API_KEY", "")

if "tavily_api_key" not in st.session_state:
    st.session_state.tavily_api_key = os.getenv("TAVILY_API_KEY", "")

if "openai_api_key" not in st.session_state:
    st.session_state.openai_api_key = os.getenv("OPENAI_API_KEY", "")

if "groq_api_key" not in st.session_state:
    st.session_state.groq_api_key = os.getenv("GROQ_API_KEY", "")


# Helper: Fetch Backend Health & Discovered Tools
def get_backend_health():
    try:
        resp = requests.get(f"{BACKEND_URL}/api/health", timeout=3)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        return None
    return None

# Helper: Fetch Tool Logs Stream
def get_execution_logs():
    try:
        resp = requests.get(f"{BACKEND_URL}/api/logs", timeout=3)
        if resp.status_code == 200:
            return resp.json().get("logs", [])
    except Exception:
        return []
    return []


# Sidebar Setup
with st.sidebar:
    st.markdown("### 🔌 Multi-MCP Control Panel")
    st.markdown("---")
    
    # 1. LLM Provider Selector
    st.markdown("#### 🤖 LLM Provider Engine")
    provider_choice = st.radio(
        "Select Active Engine:",
        options=["Ollama (Local)", "Groq (Cloud)", "OpenAI (Cloud)"],
        index=0,
        help="Ollama runs locally with llama3.2. Groq and OpenAI require API keys."
    )
    
    provider_map = {
        "Ollama (Local)": "ollama",
        "Groq (Cloud)": "groq",
        "OpenAI (Cloud)": "openai"
    }
    selected_provider = provider_map[provider_choice]
    
    # 2. Dynamic Model selection based on provider
    if selected_provider == "ollama":
        model_name = st.text_input("Ollama Model Name", value="llama3.2", help="e.g. llama3.2, mistral, qwen2.5")
    elif selected_provider == "groq":
        model_name = st.selectbox("Groq Model", options=["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"])
    else:
        model_name = st.selectbox("OpenAI Model", options=["gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"])

    st.markdown("---")

    # 3. API Keys Config Drawer
    with st.expander("🔑 API Key Settings", expanded=False):
        st.session_state.weather_api_key = st.text_input(
            "OpenWeatherMap API Key",
            value=st.session_state.weather_api_key,
            type="password",
            help="Optional. Live weather data key."
        )
        st.session_state.tavily_api_key = st.text_input(
            "Tavily Search API Key",
            value=st.session_state.tavily_api_key,
            type="password",
            help="Optional. Live Tavily web search key."
        )
        if selected_provider == "openai":
            st.session_state.openai_api_key = st.text_input(
                "OpenAI API Key",
                value=st.session_state.openai_api_key,
                type="password"
            )
        if selected_provider == "groq":
            st.session_state.groq_api_key = st.text_input(
                "Groq API Key",
                value=st.session_state.groq_api_key,
                type="password"
            )

    st.markdown("---")

    # 4. Telemetry & MCP Server Status
    st.markdown("#### 🛰️ System Telemetry")
    health = get_backend_health()
    
    if health:
        st.markdown("<span class='status-online'>● Backend Online</span> (FastAPI)", unsafe_allow_html=True)
        mcp_servers = health.get("mcp_servers", {})
        
        st.markdown("**Connected MCP Servers:**")
        for s_name, s_status in mcp_servers.items():
            icon = "🟢" if s_status == "active" else "🔴"
            st.markdown(f"- {icon} **{s_name}** ({s_status})")
            
        logs = get_execution_logs()
        st.markdown(f"**Total Tool Executions:** `{len(logs)} calls`")

        with st.expander("🛠️ Discovered MCP Tools"):
            tools = health.get("tools_discovered", [])
            for t in tools:
                st.code(f"tool: {t}", language="text")
    else:
        st.markdown("<span class='status-offline'>● Backend Offline</span>", unsafe_allow_html=True)
        st.warning("Make sure FastAPI backend is running on `http://127.0.0.1:8000`.")
        if st.button("🔄 Retry Connection"):
            st.rerun()


# Header Section
st.markdown("""
<div class="header-card">
    <div class="header-title">🔌 Multi-MCP Client-Server Pipeline</div>
    <div class="header-subtitle">
        Interactive Web UI for querying isolated MCP Servers (<b>WeatherServer</b>, <b>SearchServer</b>, <b>MathServer</b>) & inspecting live execution logs.
    </div>
</div>
""", unsafe_allow_html=True)


# Application Navigation Tabs
tab_chat, tab_direct, tab_logs = st.tabs([
    "💬 AI Agent Chat & Pipeline",
    "🧰 Direct MCP Tool Runner",
    "📜 Real-Time Tool Call Logs"
])


# ==============================================================================
# TAB 1: AI Agent Chat & Tool Orchestration Pipeline
# ==============================================================================
with tab_chat:
    st.markdown("##### 💡 Try Example Prompts:")
    col1, col2, col3, col4 = st.columns(4)

    chip_prompt = None
    with col1:
        if st.button("🌤️ Weather in Tokyo"):
            chip_prompt = "What is the current weather in Tokyo, Japan?"
    with col2:
        if st.button("🔍 Search MCP Specs"):
            chip_prompt = "Search for the latest overview of Model Context Protocol (MCP)"
    with col3:
        if st.button("🧮 BODMAS Calculation"):
            chip_prompt = "Calculate (45 + 15) * 3 / (12 - 7) ^ 2"
    with col4:
        if st.button("🌐 Multi-Tool Pipeline"):
            chip_prompt = "Check the weather in Paris, search for top attractions, and calculate 250 * 1.15"

    st.markdown("---")

    # Render Chat History
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            
            # If assistant message has execution trace, render timeline cards
            if "trace" in msg and msg["trace"]:
                with st.expander("🔍 View MCP Server Execution Trace", expanded=False):
                    for idx, step in enumerate(msg["trace"], 1):
                        server = step.get("server_name", "MCP Server")
                        tool = step.get("tool_name", "Tool")
                        args = step.get("arguments", {})
                        result = step.get("result", {})
                        latency = step.get("latency_sec", 0.0)

                        st.markdown(
                            f"""<div class="trace-card">
                            <span class="server-badge">{server}</span>
                            <span class="tool-badge">{tool}</span>
                            <span>⏱️ {latency}s</span><br/><br/>
                            <b>Arguments:</b> <code>{json.dumps(args)}</code>
                            </div>""",
                            unsafe_allow_html=True
                        )
                        st.json(result)

    # Handle New User Input
    user_input = st.chat_input("Ask a question, query weather, search the web, or perform BODMAS math...")

    if chip_prompt:
        user_input = chip_prompt

    if user_input:
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Orchestrating MCP Client & Servers..."):
                payload = {
                    "messages": [
                        {"role": m["role"], "content": m["content"]}
                        for m in st.session_state.messages
                    ],
                    "provider": selected_provider,
                    "model_name": model_name,
                    "api_keys": {
                        "weather_api_key": st.session_state.weather_api_key,
                        "tavily_api_key": st.session_state.tavily_api_key,
                        "openai_api_key": st.session_state.openai_api_key,
                        "groq_api_key": st.session_state.groq_api_key
                    }
                }

                try:
                    response = requests.post(f"{BACKEND_URL}/api/chat", json=payload, timeout=90)
                    if response.status_code == 200:
                        data = response.json()
                        bot_text = data.get("response", "No response received.")
                        trace = data.get("execution_trace", [])

                        st.markdown(bot_text)

                        if trace:
                            st.toast(f"⚡ Discovered and executed {len(trace)} MCP tool calls!", icon="🛠️")
                            with st.expander("🔍 View MCP Server Execution Trace", expanded=True):
                                for idx, step in enumerate(trace, 1):
                                    server = step.get("server_name", "MCP Server")
                                    tool = step.get("tool_name", "Tool")
                                    args = step.get("arguments", {})
                                    result = step.get("result", {})
                                    latency = step.get("latency_sec", 0.0)

                                    st.markdown(
                                        f"""<div class="trace-card">
                                        <span class="server-badge">{server}</span>
                                        <span class="tool-badge">{tool}</span>
                                        <span>⏱️ {latency}s</span><br/><br/>
                                        <b>Arguments:</b> <code>{json.dumps(args)}</code>
                                        </div>""",
                                        unsafe_allow_html=True
                                    )
                                    st.json(result)

                        # Save assistant turn to history
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": bot_text,
                            "trace": trace
                        })

                    else:
                        err_msg = f"❌ Backend Error ({response.status_code}): {response.text}"
                        st.error(err_msg)
                        st.session_state.messages.append({"role": "assistant", "content": err_msg})

                except Exception as e:
                    err_msg = f"❌ Connection Error: Unable to reach backend at `{BACKEND_URL}`. Details: {e}"
                    st.error(err_msg)
                    st.session_state.messages.append({"role": "assistant", "content": err_msg})


# ==============================================================================
# TAB 2: Direct MCP Tool Runner / Playground
# ==============================================================================
with tab_direct:
    st.markdown("### 🧰 Direct MCP Tool Query Console")
    st.markdown("Directly test and query individual MCP tools without passing through an LLM layer.")
    
    tool_choice = st.selectbox(
        "Select MCP Tool to Query:",
        options=["get_weather", "tavily_search", "calculate_bodmas"],
        help="Select any active FastMCP tool to invoke."
    )
    
    col_input, col_action = st.columns([3, 1])
    
    with col_input:
        if tool_choice == "get_weather":
            st.info("🌤️ **WeatherServer**: Inspect live weather forecast for any location via Open-Meteo API.")
            loc = st.text_input("Location Name", value="Tokyo, Japan")
            units = st.selectbox("Unit System", options=["metric", "imperial"], index=0)
            args_payload = {"location": loc, "units": units}
            
        elif tool_choice == "tavily_search":
            st.info("🔍 **SearchServer**: Query the web using Tavily Search API.")
            query = st.text_input("Search Query", value="Model Context Protocol specification")
            max_res = st.slider("Max Results", min_value=1, max_value=10, value=5)
            args_payload = {"query": query, "max_results": max_res}
            
        else: # calculate_bodmas
            st.info("🧮 **MathServer**: Perform mathematical calculations using strict BODMAS rules.")
            expr = st.text_input("Mathematical Expression", value="(45 + 15) * 3 / (12 - 7) ^ 2")
            args_payload = {"expression": expr}

    with col_action:
        st.markdown("<br/>", unsafe_allow_html=True)
        run_tool = st.button("🚀 Execute Tool", use_container_width=True)

    if run_tool:
        st.markdown("---")
        st.markdown(f"#### ⚡ Execution Result for `tool: {tool_choice}`")
        with st.spinner(f"Routing RPC request to MCP Server for `{tool_choice}`..."):
            try:
                resp = requests.post(
                    f"{BACKEND_URL}/api/tools/execute",
                    json={"tool_name": tool_choice, "arguments": args_payload},
                    timeout=30
                )
                if resp.status_code == 200:
                    tool_res = resp.json()
                    st.success(f"Execution Completed Successfully (Server: **{tool_res.get('server_name')}**)")
                    
                    c1, c2 = st.columns(2)
                    with c1:
                        st.markdown("**Tool Arguments Payload:**")
                        st.json(args_payload)
                    with c2:
                        st.markdown("**Structured Response JSON:**")
                        st.json(tool_res.get("result_json") or tool_res.get("raw_output"))
                        
                    st.toast(f"Tool execution logged to audit stream!", icon="✅")
                else:
                    st.error(f"Execution Error ({resp.status_code}): {resp.text}")
            except Exception as e:
                st.error(f"Failed to reach backend: {e}")


# ==============================================================================
# TAB 3: Real-Time Tool Execution Audit Logs
# ==============================================================================
with tab_logs:
    st.markdown("### 📜 Real-Time MCP Tool Call Audit Stream")
    st.markdown("Live log history of all tool calls executed across AI Chat and Direct Runner sessions.")
    
    col_hdr1, col_hdr2 = st.columns([3, 1])
    with col_hdr1:
        if st.button("🔄 Refresh Logs Stream"):
            st.rerun()
    with col_hdr2:
        if st.button("🗑️ Clear Execution History"):
            try:
                requests.delete(f"{BACKEND_URL}/api/logs", timeout=5)
                st.toast("Logs history cleared!", icon="🧹")
                st.rerun()
            except Exception:
                pass

    st.markdown("---")
    
    logs_data = get_execution_logs()
    
    if logs_data:
        st.markdown(f"**Showing `{len(logs_data)}` tool execution log entries:**")
        
        for idx, entry in enumerate(logs_data, 1):
            ts = entry.get("timestamp", "N/A")
            tool = entry.get("tool_name", "N/A")
            server = entry.get("server_name", "N/A")
            status = entry.get("status", "success")
            latency = entry.get("latency_sec", 0.0)
            args = entry.get("arguments", {})
            output = entry.get("output", {})

            badge_class = "status-badge-success" if status == "success" else "status-badge-error"
            
            with st.container():
                st.markdown(
                    f"""<div class="log-card">
                        <span style="color:#94a3b8; font-family:monospace;">[{ts}]</span>
                        <span class="server-badge">{server}</span>
                        <span class="tool-badge">{tool}</span>
                        <span class="{badge_class}">{status.upper()}</span>
                        <span style="color:#a5b4fc; float:right; font-size:0.85rem;">⏱️ {latency}s</span>
                    </div>""",
                    unsafe_allow_html=True
                )
                with st.expander(f"Inspect Log Details #{len(logs_data) - idx + 1} ({tool})", expanded=False):
                    l_col1, l_col2 = st.columns(2)
                    with l_col1:
                        st.markdown("**Input Arguments:**")
                        st.json(args)
                    with l_col2:
                        st.markdown("**Output Result:**")
                        st.json(output)
    else:
        st.info("No tool executions logged yet. Query tools in the **AI Agent Chat** or **Direct Tool Runner** tab to see real-time execution logs appear here!")
