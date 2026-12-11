import requests

API = "https://api.example.com"


def fetch_user(session: requests.Session, user_id: int) -> dict:
    response = session.get(f"{API}/users/{user_id}", timeout=10)
    response.raise_for_status()
    return response.json()
