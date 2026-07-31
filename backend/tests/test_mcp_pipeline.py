"""
Unit and Integration Tests for Multi-MCP Pipeline.
Tests MCP tools directly, MultiMCPClient discovery and tool execution routing.
"""

import pytest
import asyncio
import json
from backend.servers.math_server import calculate_bodmas
from backend.servers.weather_server import get_weather
from backend.servers.search_server import tavily_search
from backend.mcp_client import MultiMCPClient


@pytest.mark.asyncio
async def test_bodmas_math_server():
    """Test BODMAS rule enforcement in math server."""
    # Test simple addition & multiplication precedence (Multiplication before Addition)
    res1 = await calculate_bodmas("10 + 5 * 2")
    data1 = json.loads(res1)
    assert data1["status"] == "success"
    assert data1["result"] == 20

    # Test brackets override precedence: (10 + 5) * 2 = 30
    res2 = await calculate_bodmas("(10 + 5) * 2")
    data2 = json.loads(res2)
    assert data2["status"] == "success"
    assert data2["result"] == 30

    # Test exponentiation ^ operator: 2 ^ 3 + 4 = 12
    res3 = await calculate_bodmas("2 ^ 3 + 4")
    data3 = json.loads(res3)
    assert data3["status"] == "success"
    assert data3["result"] == 12

    # Test complex BODMAS expression: (45 + 15) * 3 / 10
    res4 = await calculate_bodmas("(45 + 15) * 3 / 10")
    data4 = json.loads(res4)
    assert data4["status"] == "success"
    assert data4["result"] == 18.0

    # Test zero division error
    res_err = await calculate_bodmas("100 / 0")
    data_err = json.loads(res_err)
    assert data_err["status"] == "error"
    assert data_err["error_type"] == "ZeroDivisionError"


@pytest.mark.asyncio
async def test_weather_server_fallback():
    """Test Weather MCP server tool response structure."""
    res = await get_weather("Tokyo", units="metric")
    data = json.loads(res)
    assert data["status"] == "success"
    assert "Tokyo" in data["location"]
    assert "temperature" in data
    assert "condition" in data


@pytest.mark.asyncio
async def test_search_server_fallback():
    """Test Tavily Search MCP server tool response structure."""
    res = await tavily_search("Model Context Protocol")
    data = json.loads(res)
    assert data["status"] == "success"
    assert "results" in data
    assert len(data["results"]) > 0


@pytest.mark.asyncio
async def test_multi_mcp_client_integration():
    """Test MultiMCPClient tool discovery and end-to-end tool routing across stdio servers."""
    client = MultiMCPClient()
    tools = await client.initialize()

    # Verify tool discovery
    tool_names = [t["name"] for t in tools]
    assert "get_weather" in tool_names
    assert "tavily_search" in tool_names
    assert "calculate_bodmas" in tool_names

    # Test tool call routing: MathServer
    math_res = await client.execute_tool("calculate_bodmas", {"expression": "(20 + 30) * 2"})
    assert math_res["status"] == "success"
    assert math_res["server_name"] == "MathServer"
    assert math_res["result_json"]["result"] == 100

    # Test tool call routing: WeatherServer
    weather_res = await client.execute_tool("get_weather", {"location": "London"})
    assert weather_res["status"] == "success"
    assert weather_res["server_name"] == "WeatherServer"

    # Test tool call routing: SearchServer
    search_res = await client.execute_tool("tavily_search", {"query": "FastAPI MCP Client"})
    assert search_res["status"] == "success"
    assert search_res["server_name"] == "SearchServer"

    await client.shutdown()


if __name__ == "__main__":
    pytest.main(["-v", __file__])
