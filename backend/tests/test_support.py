import pytest
from conftest import BOT_CALLS, make_user

from app.database import SessionLocal
from app.models import User
from app.routers.telegram import handle_update
from app.services import support

GROUP = -1009990001          # TELEGRAM_ADMIN_GROUP_ID in conftest
BOT = {"id": 123456, "is_bot": True}


@pytest.fixture(autouse=True)
def clean():
    support._recent.clear()


def send(chat, text=None, **kw):
    BOT_CALLS.clear()
    msg = {"message_id": 7, "chat": {"id": chat, "type": "private" if chat > 0 else "supergroup"},
           "from": {"id": abs(chat), "first_name": "Dara", "username": "dara"}, **({"text": text} if text else {}), **kw}
    with SessionLocal() as s:
        handle_update(s, {"message": msg})
    return list(BOT_CALLS)


def test_message_goes_to_admins_and_reply_comes_back(client):
    uid = make_user("b@example.com", name="Dara Buyer")
    with SessionLocal() as s:
        s.get(User, uid).alert_chat_id = 5005
        s.commit()
    calls = send(5005, "Where is my ticket? <b> #c999")
    fwd = calls[0][1]
    assert fwd["chat_id"] == str(GROUP) and "Dara Buyer" in fwd["text"] and "&lt;b&gt;" in fwd["text"]
    assert fwd["text"].endswith("#c5005") and calls[1][1]["chat_id"] == 5005
    assert len(send(5005, "hello again")) == 1            # thanked only once

    back = send(GROUP, "Coming today", reply_to_message={"from": BOT, "text": fwd["text"]})
    assert back[0] == ("copyMessage", {"chat_id": 5005, "from_chat_id": str(GROUP), "message_id": 7})


def test_photo_and_unsupported(client):
    m, kw = send(5006, photo=[{}], caption="proof")[0]
    assert m == "copyMessage" and kw["chat_id"] == str(GROUP) and kw["caption"].endswith("#c5006")
    assert send(5006, sticker={})[0][1]["chat_id"] == 5006


def test_only_replies_to_the_bot_in_the_admin_group_are_sent(client):
    tagged = "SUPPORT\n#c5005"
    assert send(GROUP, "chatting") == []
    assert send(GROUP, "hi", reply_to_message={"from": {"id": 42}, "text": tagged}) == []
    assert send(GROUP, "hi", reply_to_message={"from": BOT, "text": "NEW ORDER"}) == []
    assert send(-100777, "hi", reply_to_message={"from": BOT, "text": tagged}) == []
    # a customer replying to a bot message only writes to support
    assert all(kw["chat_id"] != 5005 for _, kw in send(6006, "hi", reply_to_message={"from": BOT, "text": tagged}))


def test_flood_is_limited(client):
    for _ in range(support.MAX_MESSAGES):
        send(7007, "spam")
    assert send(7007, "spam") == []


def test_website_support_buttons_open_the_group(client, setup):
    client.put("/api/admin/settings/telegram", json={"support_username": "ticketnestsupport"}, headers=setup["admin"])
    assert client.get("/api/settings/public").json()["telegram"]["support_username"] == "ticketnestsupport"


def press(chat, data):
    BOT_CALLS.clear()
    with SessionLocal() as s:
        handle_update(s, {"callback_query": {"id": "q1", "data": data, "from": {"id": chat},
                                             "message": {"message_id": 3, "chat": {"id": chat, "type": "private"}}}})
    return list(BOT_CALLS)


def test_start_greets_in_khmer_and_english_with_question_buttons(client):
    calls = send(8008, "/start")
    kw = [kw for m, kw in calls if m == "sendMessage"][0]
    assert "សូមស្វាគមន៍" in kw["text"] and "What can I help you with?" in kw["text"]
    datas = [b.get("callback_data") for row in kw["reply_markup"]["inline_keyboard"] for b in row]
    assert "faq:buy" in datas and "faq:human" in datas and len([d for d in datas if d and d.startswith("faq:")]) == 15


def test_question_button_answers_in_both_languages_for_anyone(client, setup):
    client.put("/api/admin/settings/fees", json={"buyer_markup_bps": 0, "seller_commission_bps": 1500}, headers=setup["admin"])
    calls = press(8008, "faq:fees")
    assert calls[0][0] == "answerCallbackQuery"
    text = calls[1][1]["text"]
    assert "Launch offer" in text and "$85" in text and "ថ្លៃសេវា" in text
    assert calls[1][1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "faq:menu"
    assert "15 minutes" in press(8008, "faq:qr")[1][1]["text"]
    assert "faq:pay" in str(press(8008, "faq:menu")[1][1]["reply_markup"])
    assert press(8008, "faq:nope")[1:] == []
    # never reaches the team, and admin buttons still need an admin
    assert all(kw.get("chat_id") != str(GROUP) for _, kw in press(8008, "faq:buy"))
    assert "Only TicketNest admins" in press(8008, "ord:deliver:1")[0][1]["text"]


def test_first_message_thanks_in_both_languages(client):
    calls = send(5007, "hello")
    thanks = calls[-1][1]
    assert thanks["chat_id"] == 5007 and "What can I help you with?" in thanks["text"] and "យើងបានទទួល" in thanks["text"]
    assert "faq:buy" in str(thanks["reply_markup"])
