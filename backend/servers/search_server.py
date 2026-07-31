"""
MCP Server 2: Tavily Search Service
Exposes web search capabilities via Tavily API with structured results.
Includes fallback mock search mechanism if API key is not set.
"""

import os
import sys
import json
import httpx
from mcp.server import MCPServer

# Initialize MCPServer
mcp = MCPServer("SearchServer")


@mcp.tool()
async def tavily_search(
    query: str, 
    search_depth: str = "basic", 
    max_results: int = 5, 
    api_key: str = ""
) -> str:
    """
    Search the web using Tavily Search API for up-to-date information, news, facts, and documentation.
    
    Args:
        query: The search query string (e.g., 'Model Context Protocol specification', 'Tokyo weather forecast').
        search_depth: 'basic' or 'advanced'. Default is 'basic'.
        max_results: Maximum number of search results to return (1-10). Default is 5.
        api_key: Optional Tavily API key (overrides TAVILY_API_KEY environment variable).
    """
    key = api_key or os.getenv("TAVILY_API_KEY", "")

    if key and key != "tvly-your_tavily_search_api_key_here":
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                payload = {
                    "api_key": key,
                    "query": query,
                    "search_depth": search_depth,
                    "max_results": min(max_results, 10),
                    "include_answer": True,
                    "include_raw_content": False
                }
                resp = await client.post("https://api.tavily.com/search", json=payload)
                
                if resp.status_code == 200:
                    data = resp.json()
                    results = []
                    for item in data.get("results", []):
                        results.append({
                            "title": item.get("title"),
                            "url": item.get("url"),
                            "snippet": item.get("content"),
                            "score": item.get("score")
                        })
                    
                    output = {
                        "status": "success",
                        "source": "Tavily Search API",
                        "query": query,
                        "answer": data.get("answer", "N/A"),
                        "results": results
                    }
                    return json.dumps(output, indent=2)
        except Exception:
            pass  # Fallback to mock search below

    # Mock search response when TAVILY_API_KEY is missing
    mock_results = [
        {
            "title": f"Overview of '{query}' - Dynamic Search Index",
            "url": "https://example.org/search-info",
            "snippet": f"Synthetic Tavily search result for query '{query}'. Model Context Protocol (MCP) enables seamless tool-use integration across distributed client-server systems.",
            "score": 0.95
        },
        {
            "title": f"Deep Dive into {query} & Modern AI Tool Calling",
            "url": "https://example.org/ai-mcp-architecture",
            "snippet": f"Detailed insights regarding {query}. Using fast JSON-RPC 2.0 stdio transport allows agents to run isolated tools securely.",
            "score": 0.88
        }
    ]

    output = {
        "status": "success",
        "source": "Mock Search Service (Add TAVILY_API_KEY for live web results)",
        "query": query,
        "answer": f"Simulated search summary for: '{query}'. Provide a TAVILY_API_KEY in the sidebar or .env file to fetch live Google/Tavily web search results.",
        "results": mock_results
    }
    return json.dumps(output, indent=2)


if __name__ == "__main__":
    mcp.run()
