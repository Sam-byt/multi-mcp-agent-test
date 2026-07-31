# 🔌 Multi-MCP Client-Server Pipeline (Full-Stack AI Agent Infrastructure)

![Python 3.11.9](https://img.shields.io/badge/Python-3.11.9-blue.svg)
![Protocol](https://img.shields.io/badge/MCP-Model%20Context%20Protocol-indigo.svg)
![Frontend](https://img.shields.io/badge/Frontend-Streamlit-red.svg)
![Backend](https://img.shields.io/badge/Backend-FastAPI-green.svg)
![Local LLM](https://img.shields.io/badge/LLM-Ollama%20%7C%20Groq%20%7C%20OpenAI-orange.svg)

A complete, production-grade **Multi-MCP (Model Context Protocol)** Client-Server pipeline featuring an interactive **Streamlit Frontend**, **FastAPI Backend**, multi-server tool orchestration (**Weather**, **Tavily Search**, and **BODMAS Math Engine**), and multi-LLM model routing (Local Ollama `llama3.2` as primary, with optional Groq and OpenAI support).

---

## 🌟 Key Features

- **🌐 Multi-MCP Server Architecture**: Manages 3 distinct, isolated FastMCP servers via stdio JSON-RPC 2.0 transport:
  1. **Weather Server** (`backend/servers/weather_server.py`): Integrated with **Open-Meteo** (Free, Open-Source Weather API — zero API key required) with optional OpenWeatherMap key override.
  2. **Tavily Search Server** (`backend/servers/search_server.py`): Performs web search via Tavily Search API with fallback.
  3. **BODMAS Math Server** (`backend/servers/math_server.py`): Safe AST-based calculator adhering to strict BODMAS (Brackets, Orders, Division, Multiplication, Addition, Subtraction) rules.
- **🦙 Local-First LLM Routing**: Designed to run 100% locally out-of-the-box using **Ollama (`llama3.2`)**, with optional cloud providers (**Groq** `llama-3.3-70b` & **OpenAI** `gpt-4o`).
- **📊 Real-time Execution Telemetry**: Streamlit frontend visualizes step-by-step tool invocation traces, argument payloads, latency timing, and raw MCP server responses.
- **🛡️ Built-in Mock Fallbacks**: Works out of the box even without external API keys configured!

---

## 📁 Repository Structure

```
d:\Gen AI\Projects\mcp_test\
├── README.md                   # Step-by-step setup & GitHub presentation guide
├── ARCHITECTURE.md             # In-depth technical architecture & MCP specification
├── .env.example                # Environment variables template
├── requirements.txt            # Project dependencies
├── backend/
│   ├── config.py               # Settings & dynamic API key manager
│   ├── mcp_client.py           # Multi-MCP Client Manager (Stdio sessions & tool router)
│   ├── llm_provider.py         # LLM Engine (Ollama, Groq, OpenAI tool loops)
│   ├── main.py                 # FastAPI backend REST API
│   ├── servers/                # FastMCP Servers
│   │   ├── weather_server.py   # MCP Server 1: Weather Service
│   │   ├── search_server.py    # MCP Server 2: Tavily Search Service
│   │   └── math_server.py      # MCP Server 3: BODMAS Math Calculator
│   └── tests/
│       └── test_mcp_pipeline.py# Pytest suite for MCP tools and endpoints
└── frontend/
    ├── app.py                  # Streamlit UI Application
    └── .streamlit/
        └── config.toml         # Custom Streamlit dark theme config
```

---

## 🚀 Step-by-Step Setup & Running Guide

### 1. Prerequisites
- **Python 3.11.9** installed on your system.
- **Ollama** (Optional for local execution): Download & install from [ollama.com](https://ollama.com) and pull `llama3.2`:
  ```bash
  ollama pull llama3.2
  ```

---

### 2. Environment Setup (Virtual Environment)

Open a terminal in the project directory (`d:\Gen AI\Projects\mcp_test`):

```bash
# Using Python 3.11.9
python -m venv venv

# Activate Virtual Environment:
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1

# On Windows Command Prompt:
.\venv\Scripts\activate.bat

# On Linux/macOS:
source venv/bin/activate
```

---

### 3. Install Dependencies

With the virtual environment activated, install all required packages:

```bash
pip install -r requirements.txt
```

---

### 4. Configure Environment Variables (Optional)

Copy the template `.env.example` to `.env`:

```bash
cp .env.example .env
```

*(Note: API keys can also be entered dynamically in the Streamlit Sidebar UI!)*

---

### 5. Launch the Pipeline

You need two terminal windows with the virtual environment activated.

#### Terminal 1: Launch FastAPI Backend
```bash
uvicorn backend.main:app --reload --port 8000
```
> The FastAPI server will launch on `http://127.0.0.1:8000`. It automatically starts all 3 MCP server subprocesses and discovers available tools.

#### Terminal 2: Launch Streamlit Frontend
```bash
streamlit run frontend/app.py
```
> Streamlit will open automatically in your browser at `http://localhost:8501`.

---

## 🐳 Docker Deployment Guide

You can easily containerize and deploy the entire Multi-MCP pipeline using Docker or Docker Compose.

### Option A: Using Docker Compose (Recommended)

Build and start both the FastAPI backend and Streamlit frontend in a single command:

```bash
docker compose up --build
```

- **Streamlit Web UI**: [http://localhost:8501](http://localhost:8501)
- **FastAPI REST API**: [http://localhost:8000](http://localhost:8000)
- **Swagger Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

*(Note: The container is configured with `extra_hosts` mapping so it seamlessly connects to your local host Ollama service at `http://host.docker.internal:11434`!)*

### Option B: Using Docker CLI Directly

```bash
# 1. Build the Docker Image
docker build -t multi-mcp-pipeline .

# 2. Run the Container
docker run -d \
  -p 8000:8000 \
  -p 8501:8501 \
  --name mcp_container \
  multi-mcp-pipeline
```

---

## 🧪 Running Unit Tests

Run the automated Pytest test suite:

```bash
pytest backend/tests/test_mcp_pipeline.py -v
```

---

## 💡 Usage Examples & Sample Prompts

1. **Weather Query**:
   > *"What's the weather forecast for Tokyo today?"*
   - Triggers `WeatherServer` -> `get_weather(location='Tokyo')`.
2. **Web Search**:
   > *"Search for the latest news on Model Context Protocol specification"*
   - Triggers `SearchServer` -> `tavily_search(query='...')`.
3. **BODMAS Math Calculation**:
   > *"Calculate (45 + 15) * 3 / (12 - 7) ^ 2"*
   - Triggers `MathServer` -> `calculate_bodmas(expression='...')`.
4. **Multi-Tool Chain**:
   > *"Check the weather in Paris, search for top places to visit, and calculate 250 * 1.15"*
   - Triggers all 3 MCP servers in sequence!

---

## 📄 License
MIT License. Created for open-source AI Agent showcase.
