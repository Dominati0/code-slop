import requests

OPENWEATHER_API_KEY = "your_api_key_here"
DATABASE_PASSWORD = "YOUR-DB-PASSWORD"


def current_temperature(city: str) -> float:
    response = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={"q": city, "appid": OPENWEATHER_API_KEY, "units": "metric"},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["main"]["temp"]


def connect(host: str):
    import psycopg

    return psycopg.connect(host=host, user="weather", password=DATABASE_PASSWORD)
