# actions/weather_report.py
# Weather report with automatic city detection via IP geolocation

import webbrowser
import urllib.request
import json
from urllib.parse import quote_plus


def _get_city_from_ip() -> str:
    """Detect the user's city from their public IP using a free geolocation API."""
    try:
        with urllib.request.urlopen("https://ipinfo.io/json", timeout=5) as resp:
            data = json.loads(resp.read().decode())
            city = data.get("city", "")
            region = data.get("region", "")
            country = data.get("country", "")
            # Return city, fallback to region
            return city or region or country or ""
    except Exception:
        pass

    # Second fallback: ip-api.com
    try:
        with urllib.request.urlopen("http://ip-api.com/json/?fields=city,regionName,country", timeout=5) as resp:
            data = json.loads(resp.read().decode())
            return data.get("city") or data.get("regionName") or data.get("country") or ""
    except Exception:
        return ""


def get_location() -> dict:
    """
    Returns a dict with: city, region, country, lat, lon, timezone, ip
    Uses ipinfo.io with ip-api.com as fallback.
    """
    try:
        with urllib.request.urlopen("https://ipinfo.io/json", timeout=5) as resp:
            data = json.loads(resp.read().decode())
            loc = data.get("loc", "0,0").split(",")
            return {
                "city":     data.get("city", ""),
                "region":   data.get("region", ""),
                "country":  data.get("country", ""),
                "lat":      loc[0] if len(loc) > 0 else "0",
                "lon":      loc[1] if len(loc) > 1 else "0",
                "timezone": data.get("timezone", ""),
                "ip":       data.get("ip", ""),
                "postal":   data.get("postal", ""),
                "org":      data.get("org", ""),
            }
    except Exception:
        pass

    try:
        with urllib.request.urlopen("http://ip-api.com/json/?fields=city,regionName,country,lat,lon,timezone,query", timeout=5) as resp:
            data = json.loads(resp.read().decode())
            return {
                "city":     data.get("city", ""),
                "region":   data.get("regionName", ""),
                "country":  data.get("country", ""),
                "lat":      str(data.get("lat", "0")),
                "lon":      str(data.get("lon", "0")),
                "timezone": data.get("timezone", ""),
                "ip":       data.get("query", ""),
                "postal":   "",
                "org":      "",
            }
    except Exception:
        return {
            "city": "", "region": "", "country": "",
            "lat": "0", "lon": "0", "timezone": "", "ip": "", "postal": "", "org": ""
        }


def weather_action(parameters: dict, player=None, session_memory=None):
    """
    Weather report action.
    - If city is provided, searches for that city.
    - If city is absent or 'auto', detects the user's city via IP geolocation.
    Opens Google Weather and gives a spoken confirmation.
    """
    city = parameters.get("city", "").strip()
    time = parameters.get("time", "today").strip() or "today"

    # Auto-detect city when not provided or explicitly set to auto
    if not city or city.lower() in ("auto", "here", "my location", "current", ""):
        city = _get_city_from_ip()
        if not city:
            msg = "Sir, I could not detect your city. Please tell me which city you want the weather for."
            _speak_and_log(msg, player)
            return msg
        auto_msg = f"Detected your city as {city}, sir."
        _speak_and_log(auto_msg, player)

    search_query = f"weather in {city} {time}"
    encoded_query = quote_plus(search_query)
    url = f"https://www.google.com/search?q={encoded_query}"

    try:
        webbrowser.open(url)
    except Exception:
        msg = "Sir, I could not open the browser for the weather report."
        _speak_and_log(msg, player)
        return msg

    msg = f"Showing the weather for {city}, {time}, sir."
    _speak_and_log(msg, player)

    if session_memory:
        try:
            session_memory.set_last_search(query=search_query, response=msg)
        except Exception:
            pass

    return msg


def _speak_and_log(message: str, player=None):
    print(f"[Weather] {message}")
    if player:
        try:
            player.write_log(f"JARVIS: {message}")
        except Exception:
            pass