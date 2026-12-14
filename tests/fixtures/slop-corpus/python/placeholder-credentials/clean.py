import os

import requests


def _require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"set the {name} environment variable")
    return value


def current_temperature(city: str) -> float:
    response = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={"q": city, "appid": _require("OPENWEATHER_API_KEY"), "units": "metric"},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["main"]["temp"]


def connect(host: str):
    import psycopg

    return psycopg.connect(host=host, user="weather", password=_require("DATABASE_PASSWORD"))
