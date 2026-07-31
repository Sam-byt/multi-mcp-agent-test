"""
Backend Configuration module.
Loads environment variables with support for dynamic runtime overrides from Streamlit frontend requests.
"""

import os
from typing import Dict, Any
from dotenv import load_dotenv

# Load .env if present
load_dotenv()


class AppConfig:
    def __init__(self):
        self.weather_api_key = os.getenv("WEATHER_API_KEY", "")
        self.tavily_api_key = os.getenv("TAVILY_API_KEY", "")
        
        self.default_llm_provider = os.getenv("DEFAULT_LLM_PROVIDER", "ollama").lower()
        
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2")
        
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self.groq_model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    def update_from_dict(self, data: Dict[str, Any]):
        """Dynamically update config keys from client requests."""
        if "weather_api_key" in data and data["weather_api_key"]:
            self.weather_api_key = data["weather_api_key"]
        if "tavily_api_key" in data and data["tavily_api_key"]:
            self.tavily_api_key = data["tavily_api_key"]
        if "openai_api_key" in data and data["openai_api_key"]:
            self.openai_api_key = data["openai_api_key"]
        if "groq_api_key" in data and data["groq_api_key"]:
            self.groq_api_key = data["groq_api_key"]
        if "ollama_base_url" in data and data["ollama_base_url"]:
            self.ollama_base_url = data["ollama_base_url"]
        if "ollama_model" in data and data["ollama_model"]:
            self.ollama_model = data["ollama_model"]
        if "openai_model" in data and data["openai_model"]:
            self.openai_model = data["openai_model"]
        if "groq_model" in data and data["groq_model"]:
            self.groq_model = data["groq_model"]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weather_api_key_configured": bool(self.weather_api_key),
            "tavily_api_key_configured": bool(self.tavily_api_key),
            "openai_api_key_configured": bool(self.openai_api_key),
            "groq_api_key_configured": bool(self.groq_api_key),
            "default_llm_provider": self.default_llm_provider,
            "ollama_base_url": self.ollama_base_url,
            "ollama_model": self.ollama_model,
            "openai_model": self.openai_model,
            "groq_model": self.groq_model,
        }


# Global AppConfig instance
config = AppConfig()
