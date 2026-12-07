import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.core.cache import cache


class WeatherError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


class OpenWeatherClient:
    def request(self, path, *, allow_missing=False, **params):
        if not settings.OPENWEATHER_API_KEY:
            raise WeatherError("OpenWeather is not configured.", 503)
        query = urlencode({**params, "appid": settings.OPENWEATHER_API_KEY})
        try:
            with urlopen(
                f"https://api.openweathermap.org/{path}?{query}", timeout=10
            ) as response:
                return json.load(response)
        except HTTPError as error:
            if allow_missing and error.code == 404:
                return []
            if error.code == 429:
                raise WeatherError(
                    "OpenWeather rate limit reached. Try again shortly.", 429
                ) from None
            raise WeatherError("OpenWeather is temporarily unavailable.") from None
        except TimeoutError:
            raise WeatherError("OpenWeather timed out. Try again.", 504) from None
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise WeatherError("OpenWeather timed out. Try again.", 504) from None
            raise WeatherError("Could not reach OpenWeather. Try again.") from None
        except ValueError:
            raise WeatherError("OpenWeather returned an invalid response.") from None


client = OpenWeatherClient()


def location(data):
    label = ", ".join(
        data[key] for key in ("name", "state", "country") if data.get(key)
    )
    return {
        "name": label,
        "lat": data["lat"],
        "lon": data["lon"],
        "country": data.get("country", ""),
    }


def search(query, kind):
    if kind == "postal":
        code, _, country = query.partition(",")
        country = country.strip().upper() or "US"
        if not code.strip() or not re.fullmatch(r"[A-Z]{2}", country):
            raise WeatherError(
                "Enter a postal code and an optional two-letter country code.", 400
            )
        path = "geo/1.0/zip"
        params = {"zip": f"{code.strip()},{country}", "allow_missing": True}
    else:
        path = "geo/1.0/direct"
        params = {"q": query, "limit": 5}
    key = f"openweather:search:{path}:{urlencode(params)}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = client.request(path, **params)
    records = [result] if kind == "postal" and result else result
    matches = [location(record) for record in records]
    cache.set(key, matches, 600)
    return matches


def conditions(data):
    main = data.get("main") or {}
    system = data.get("sys") or {}
    descriptions = data.get("weather") or [{}]
    return {
        "time": data.get("dt"),
        "temperature": main.get("temp"),
        "feels_like": main.get("feels_like"),
        "humidity": main.get("humidity"),
        "pressure": main.get("pressure"),
        "description": descriptions[0].get("description"),
        "wind": (data.get("wind") or {}).get("speed"),
        "precipitation": data.get("pop"),
        "cloudiness": (data.get("clouds") or {}).get("all"),
        "sunrise": system.get("sunrise"),
        "sunset": system.get("sunset"),
        "uv_index": data.get("uvi"),
    }


def load_weather(lat, lon, unit):
    params = {"lat": lat, "lon": lon, "units": "imperial" if unit == "F" else "metric"}
    current = client.request("data/2.5/weather", **params)
    forecast = client.request("data/2.5/forecast", **params)
    system = current.get("sys") or {}
    summary = conditions(current)
    if summary["uv_index"] is None and settings.OPENWEATHER_UV_ENABLED:
        try:
            uv = client.request(
                "data/3.0/onecall", exclude="minutely,hourly,daily,alerts", **params
            )
            summary["uv_index"] = (uv.get("current") or {}).get("uvi")
        except (WeatherError, AttributeError, TypeError):
            pass
    return {
        "name": ", ".join(filter(None, [current.get("name"), system.get("country")])),
        "country": system.get("country") or "",
        "offset": forecast.get("city", {}).get("timezone", current.get("timezone")),
        "current": summary,
        "forecast": [conditions(item) for item in forecast["list"]],
    }


def weather_at(lat, lon, label, unit, refresh=False):
    key = f"openweather:dashboard:{lat}:{lon}:{unit}:{settings.OPENWEATHER_UV_ENABLED}"
    data = None if refresh else cache.get(key)
    stale = False
    if data is None:
        try:
            data = load_weather(lat, lon, unit)
        except (WeatherError, AttributeError, TypeError, KeyError) as error:
            data = cache.get(f"{key}:stale")
            if data is None:
                if isinstance(error, WeatherError):
                    raise
                raise WeatherError(
                    "OpenWeather returned invalid weather data."
                ) from None
            stale = True
        else:
            cache.set(key, data, 300)
            cache.set(f"{key}:stale", data, 600)
    return {
        **data,
        "name": label or data["name"] or f"{lat}, {lon}",
        "lat": lat,
        "lon": lon,
        "unit": unit,
        "stale": stale,
    }
