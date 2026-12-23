"""A response must only leave once its data is saved: a new token has to work on the very next request."""
import json

from twiggy_api.auth import decode_token
from twiggy_api.db import SessionLocal
from twiggy_api.main import app
from twiggy_api.models import User


async def test_token_user_is_saved_before_the_response_is_sent(client):
    body = json.dumps({"diet": "veg", "allergens": [], "city": "Pune", "budget": 500}).encode()
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
             "path": "/api/eval/token", "raw_path": b"/api/eval/token", "query_string": b"", "root_path": "",
             "headers": [(b"content-type", b"application/json")], "client": ("127.0.0.1", 1), "server": ("test", 80)}
    saved: list[bool] = []

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        if message["type"] == "http.response.body" and message.get("body"):
            user_id = decode_token(json.loads(message["body"])["token"])
            async with SessionLocal() as other_client:
                saved.append(await other_client.get(User, user_id) is not None)

    await app(scope, receive, send)
    assert saved == [True]
