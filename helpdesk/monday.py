"""Optional: mirror a ticket to a monday.com board. Without a token the ticket stays local."""

import httpx

from .config import settings

_MUTATION = """
mutation ($board: ID!, $name: String!) {
  create_item(board_id: $board, item_name: $name) { id }
}"""


async def create_item(name: str) -> str | None:
    if not (settings.monday_api_token and settings.monday_board_id):
        return None
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(
            "https://api.monday.com/v2",
            headers={"Authorization": settings.monday_api_token},
            json={
                "query": _MUTATION,
                "variables": {"board": settings.monday_board_id, "name": name[:255]},
            },
        )
        response.raise_for_status()
        body = response.json()
        if body.get("errors"):
            raise RuntimeError("monday.com rejected the item")
        return f"monday:{body['data']['create_item']['id']}"
