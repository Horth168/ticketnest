import time

from conftest import BOT_CALLS, TG_SENT, make_user

from app.database import SessionLocal
from app.models import User
from app.routers.telegram import handle_update
from app.services import notify, tg_alerts


def say(text, tid=9001):
    with SessionLocal() as s:
        handle_update(s, {"message": {"chat": {"id": tid, "type": "private"}, "from": {"id": tid}, "text": text}})


def dm(uid):
    TG_SENT.clear()
    with SessionLocal() as s:
        notify.to_user(s, s.get(User, uid), "hi", kind="x")
        s.commit()
    return [m["chat"] for m in TG_SENT]


def test_one_tap_alerts(client):
    uid = make_user("s@example.com")
    with SessionLocal() as s:
        code = tg_alerts.code_for(s.get(User, uid))
        old = tg_alerts.code_for(s.get(User, uid), now=time.time() - 9 * 3600)
    assert len(code) <= 64 and dm(uid) == []
    for bad in (old, code[:-1] + ("0" if code[-1] != "0" else "1"), "alerts", "alerts_x_y_z", code.replace(f"_{uid}_", f"_{uid + 1}_")):
        say(f"/start {bad}")
        assert dm(uid) == []
    say(f"/start {code}")
    assert dm(uid) == ["9001"] and BOT_CALLS
    with SessionLocal() as s:
        assert s.get(User, uid).telegram_id is None      # never becomes a way to sign in
    say("/stop")
    assert dm(uid) == []
    say("/start")
    assert dm(uid) == ["9001"]


def test_alert_status_needs_sign_in(client, setup):
    assert client.get("/api/account/telegram-alerts").status_code == 401
    assert client.get("/api/account/telegram-alerts", headers=setup["seller"]).json()["on"] is False
