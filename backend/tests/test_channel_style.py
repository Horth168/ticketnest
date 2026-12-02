"""Coloured buttons are dropped automatically if Telegram refuses them, so a post is never lost."""
from app.services import telegram as tg


def test_styled_buttons_fall_back_to_plain(monkeypatch):
    calls = []

    def fake_call(method, files=None, **payload):
        rows = (payload.get("reply_markup") or {}).get("inline_keyboard") or []
        styled = any("style" in b for r in rows for b in r)
        calls.append((method, styled))
        return {"ok": not styled}

    monkeypatch.setattr(tg, "call", fake_call)
    buttons = [[{"text": "Buy", "url": "https://x/b", "style": "success"}]]
    assert tg.send_photo_now("@c", "https://x/p.jpg", "hi", buttons)["ok"]
    assert calls == [("sendPhoto", True), ("sendPhoto", False)]
    calls.clear()
    assert tg.send_now("@c", "hi", buttons)["ok"]
    assert calls == [("sendMessage", True), ("sendMessage", False)]
