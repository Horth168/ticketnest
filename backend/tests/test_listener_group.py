"""The payment listener follows the group when Telegram upgrades it to a supergroup (new id, old one closed)."""
import asyncio
from types import SimpleNamespace as NS

from app.services.tg_listener import current_group


class FakeClient:
    def __init__(self, chats):
        self.chats = chats

    async def get_entity(self, key):
        return self.chats[key]


def test_follows_an_upgraded_group():
    client = FakeClient({-55: NS(id=55, migrated_to="new"), "new": NS(id=99)})
    assert asyncio.run(current_group(client, -55)).id == 99


def test_keeps_a_normal_group():
    client = FakeClient({-55: NS(id=55, migrated_to=None)})
    assert asyncio.run(current_group(client, -55)).id == 55
