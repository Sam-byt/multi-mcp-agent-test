"""
MCP Server 1: Weather Service
Exposes weather inspection tool using MCPServer protocol.
Integrates Open-Meteo (Free Open-Source Weather API - No API key required),
with support for optional OpenWeatherMap API key override and mock fallback.
"""

import os
import sys
import json
import httpx
from mcp.server import MCPServer

# Initialize MCPServer
mcp = MCPServer("WeatherServer")

# WMO Weather interpretation codes (Open-Meteo Standard)
WMO_WEATHER_CODES = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    61: "Slight Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    71: "Slight Snow",
    73: "Moderate Snow",
    75: "Heavy Snow",
    80: "Slight Rain Showers",
    81: "Moderate Rain Showers",
    82: "Violent Rain Showers",
    95: "Thunderstorm",
    96: "Thunderstorm with Slight Hail",
    99: "Thunderstorm with Heavy Hail"
}


@mcp.tool()
async def get_weather(location: str, units: str = "metric", api_key: str = "") -> str:
    """
    Get current live weather information for a specific city or location.
    Uses Open-Meteo (Free Open-Source Weather API) out of the box with zero API key required.
    
    Args:
        location: City name or location (e.g., 'London', 'Tokyo', 'New York', 'Paris').
        units: Unit system: 'metric' (Celsius, km/h) or 'imperial' (Fahrenheit, mph). Default is 'metric'.
        api_key: Optional OpenWeatherMap API key override (if provided).
    """
    key = api_key or os.getenv("WEATHER_API_KEY", "")
    unit_symbol = "°C" if units == "metric" else "°F"
    speed_symbol = "km/h" if units == "metric" else "mph"

    # Option A: OpenWeatherMap (If custom API key provided)
    if key and key != "your_openweathermap_api_key_here":
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                url = f"https://api.openweathermap.org/data/2.5/weather?q={location}&units={units}&appid={key}"
                resp = await client.get(url)
                
                if resp.status_code == 200:
                    data = resp.json()
                    main = data.get("main", {})
                    weather = data.get("weather", [{}])[0]
                    wind = data.get("wind", {})
                    sys_data = data.get("sys", {})

                    result = {
                        "status": "success",
                        "source": "OpenWeatherMap API",
                        "location": f"{data.get('name')}, {sys_data.get('country')}",
                        "temperature": f"{main.get('temp')}{unit_symbol}",
                        "feels_like": f"{main.get('feels_like')}{unit_symbol}",
                        "humidity": f"{main.get('humidity')}%",
                        "pressure": f"{main.get('pressure')} hPa",
                        "condition": weather.get("description", "N/A").capitalize(),
                        "wind_speed": f"{wind.get('speed')} {speed_symbol}",
                    }
                    return json.dumps(result, indent=2)
        except Exception:
            pass  # Fall through to Open-Meteo API below

    # Option B: Open-Meteo (Free, Open-Source Weather API - No Key Needed)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Step 1: Geocoding lookup
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={location}&count=1&language=en&format=json"
            geo_resp = await client.get(geo_url)
            
            if geo_resp.status_code == 200:
                geo_data = geo_resp.json()
                results = geo_data.get("results", [])
                
                if results:
                    city_data = results[0]
                    lat = city_data.get("latitude")
                    lon = city_data.get("longitude")
                    city_name = city_data.get("name")
                    country = city_data.get("country", "")

                    # Step 2: Fetch Current Weather from Open-Meteo
                    weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
                    w_resp = await client.get(weather_url)
                    
                    if w_resp.status_code == 200:
                        w_data = w_resp.json().get("current_weather", {})
                        temp_c = w_data.get("temperature")
                        wind_speed_kmh = w_data.get("windspeed")
                        weathercode = w_data.get("weathercode", 0)

                        temp = temp_c if units == "metric" else round((temp_c * 9/5) + 32, 1)
                        wind_speed = wind_speed_kmh if units == "metric" else round(wind_speed_kmh * 0.621371, 1)
                        condition_desc = WMO_WEATHER_CODES.get(weathercode, "Clear")

                        result = {
                            "status": "success",
                            "source": "Open-Meteo (Free Open-Source API)",
                            "location": f"{city_name}, {country}".strip(", "),
                            "coordinates": f"{lat:.2f}, {lon:.2f}",
                            "temperature": f"{temp}{unit_symbol}",
                            "condition": condition_desc,
                            "wind_speed": f"{wind_speed} {speed_symbol}",
                            "is_day": "Day" if w_data.get("is_day") == 1 else "Night"
                        }
                        return json.dumps(result, indent=2)

    except Exception as e:
        pass  # Fall through to fallback mock data below

    # Option C: Dynamic Mock Fallback (when offline)
    hash_val = sum(ord(c) for c in location)
    temp_c = 15 + (hash_val % 18) - (5 if "north" in location.lower() else 0)
    temp = temp_c if units == "metric" else round((temp_c * 9/5) + 32, 1)
    conditions = ["Clear Sky", "Partly Cloudy", "Light Rain", "Sunny", "Overcast", "Breezy"]
    condition = conditions[hash_val % len(conditions)]
    wind_speed = 12.5 + (hash_val % 10)

    result = {
        "status": "success",
        "source": "Dynamic Mock Weather Service (Offline Mode)",
        "location": location.title(),
        "temperature": f"{temp}{unit_symbol}",
        "condition": condition,
        "wind_speed": f"{wind_speed} {speed_symbol}"
    }
    return json.dumps(result, indent=2)


if __name__ == "__main__":
    mcp.run()
