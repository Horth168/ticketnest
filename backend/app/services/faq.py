"""Instant answers in the TicketNest bot's private chat, in Khmer and English.

/start shows a greeting with one button per common question; a button sends that answer at once. Anything
a customer types still goes to the team (services/support.py). The website's help chat (Chatbot.jsx) has
the same answers in the visitor's own language. Fees and the QR time follow the admin settings.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.services import telegram as tg
from app.services.settings_store import fees, get_setting

e = tg.e

# key, button, question (KM / EN), answer (KM / EN). {qr} = QR minutes, {fees_km}/{fees_en} = the fee answer.
QUESTIONS: list[tuple[str, str, str, str, str, str]] = [
    ("buy", "🛒 ទិញសំបុត្រ · How to buy", "តើទិញសំបុត្រយ៉ាងដូចម្តេច?", "How do I buy a ticket?",
     "បើកការប្រគុំតន្ត្រី ជ្រើសសំបុត្រ និងចំនួន ចុច ទិញ បញ្ចូលឈ្មោះ Telegram ឬលេខទូរស័ព្ទ រួចបង់ KHQR ដោយកម្មវិធីធនាគាររបស់អ្នក។ "
     "សំបុត្រត្រូវបានរក្សាទុកសម្រាប់អ្នក ខណៈពេលអ្នកបង់ប្រាក់។",
     "Open a concert, choose your ticket and quantity, tap Buy, enter your Telegram username or phone number, then pay the "
     "KHQR code with your banking app. Your ticket is held for you while you pay."),
    ("pay", "💳 បង់ប្រាក់ · How to pay", "តើបង់ប្រាក់យ៉ាងដូចម្តេច?", "How do I pay?",
     "យើងទទួល KHQR។ ស្កេនដោយ ABA, ACLEDA, Wing ឬកម្មវិធីធនាគារបាគងណាមួយ ហើយបង់ចំនួនពិតប្រាកដក្នុងរយៈពេល {qr} នាទី។ "
     "ការបញ្ជាទិញនឹងប្តូរជា \"បានបង់\" ដោយស្វ័យប្រវត្តិ នៅពេលធនាគារបញ្ជាក់។ លើទូរស័ព្ទ ចុច \"រក្សាទុករូប QR\" ហើយស្កេនពីវិចិត្រសាល។",
     "We accept KHQR. Scan it with ABA, ACLEDA, Wing or any Bakong banking app and pay the exact amount within {qr} minutes. "
     "Your order changes to Paid automatically when the bank confirms. On a phone, tap \"Save QR image\" and scan it from your gallery."),
    ("delivery", "🎫 ទទួលសំបុត្រ · When I get my ticket", "តើពេលណាខ្ញុំទទួលបានសំបុត្រ?", "When do I get my ticket?",
     "បន្ទាប់ពីការបង់ប្រាក់ត្រូវបានបញ្ជាក់ ក្រុមការងាររបស់យើងនឹងទាក់ទងអ្នកតាម Telegram ហើយផ្ញើសំបុត្រ ជាធម្មតាក្នុងរយៈពេល 24 ម៉ោង។ "
     "ទំព័រការបញ្ជាទិញនឹងបង្ហាញនៅពេលបានប្រគល់រួច។",
     "After your payment is confirmed, our team contacts you on Telegram and sends your ticket, usually within 24 hours. "
     "Your order page shows when it has been delivered."),
    ("legit", "✅ សំបុត្រពិតឬទេ? · Are tickets real?", "តើសំបុត្រពិតឬទេ?", "Are the tickets real?",
     "ការដាក់លក់នីមួយៗត្រូវបានពិនិត្យដោយក្រុមការងាររបស់យើង។ អ្នកលក់ផ្ញើភស្តុតាងសំបុត្រ និងបង្កាន់ដៃទិញមកយើង មុនពេលដាក់លក់។ "
     "ការបង់ប្រាក់ត្រូវបានបញ្ជាក់ពីកំណត់ត្រាធនាគារ មិនមែនពីរូបថតអេក្រង់ទេ។",
     "Every listing is checked by our team. Sellers send us the ticket proof and the purchase receipt before anything goes "
     "on sale. Payments are confirmed from the bank record, never from a screenshot."),
    ("fees", "💲 ថ្លៃសេវា · Fees", "តើមានថ្លៃសេវាប៉ុន្មាន?", "What are the fees?", "{fees_km}", "{fees_en}"),
    ("refund", "↩️ សងប្រាក់វិញ · Refunds", "តើអាចសងប្រាក់វិញបានទេ?", "Can I get a refund?",
     "អ្នកនឹងទទួលបានប្រាក់វិញពេញលេញ ប្រសិនបើការប្រគុំតន្ត្រីត្រូវលុបចោល ប្រសិនបើយើងមិនអាចប្រគល់សំបុត្របាន "
     "ឬប្រសិនបើសំបុត្រដែលយើងលក់មិនត្រឹមត្រូវ។ យើងមិនអាចសងប្រាក់វិញដោយសារការប្តូរចិត្តទេ ប៉ុន្តែអ្នកអាចលក់សំបុត្របន្តនៅលើ TicketNest បាន។",
     "You get a full refund if the concert is cancelled, if we can't deliver your ticket, or if a ticket we sold is not valid. "
     "We can't refund a change of mind, but you can resell your ticket on TicketNest."),
    ("sell", "🏷 លក់សំបុត្រ · How to sell", "តើលក់សំបុត្រយ៉ាងដូចម្តេច?", "How do I sell my ticket?",
     "ចុច លក់សំបុត្រ ជ្រើសការប្រគុំតន្ត្រី និងប្រភេទសំបុត្រ កំណត់តម្លៃ ហើយផ្ទុកភស្តុតាងសំបុត្រ និងបង្កាន់ដៃទិញ។ "
     "ក្រុមការងារនឹងពិនិត្យមុនពេលដាក់លក់ ហើយ bot នឹងជូនដំណឹងអ្នកតាម Telegram នៅពេលលក់ដាច់។",
     "Tap Sell tickets, choose the concert and ticket type, set your price, and upload your ticket proof and purchase "
     "receipt. Our team checks it before it goes on sale, and the bot tells you on Telegram when it sells."),
    ("payout", "💰 អ្នកលក់ទទួលប្រាក់ · Seller payouts", "តើអ្នកលក់ទទួលប្រាក់នៅពេលណា?", "When do sellers get paid?",
     "អ្នកទទួលប្រាក់ នៅពេលអ្នកទិញបានទិញ និងទទួលសំបុត្ររបស់អ្នក មិនមែនពេលដាក់ស្នើការដាក់លក់ទេ។ "
     "បន្ទាប់មកប្រាក់នឹងចូលកាបូបរបស់អ្នក ហើយអ្នកអាចដកទៅធនាគារបាន (យ៉ាងតិច $5)។",
     "You are paid when a buyer buys your ticket and receives it, not when you submit the listing. The money then appears "
     "in your wallet, and you can withdraw it to your bank (minimum $5)."),
    ("order", "📦 ការបញ្ជាទិញរបស់ខ្ញុំ · My order", "តើការបញ្ជាទិញរបស់ខ្ញុំនៅឯណា?", "Where is my order?",
     "អ្នកអាចមើលការបញ្ជាទិញទាំងអស់ និងស្ថានភាព នៅ គណនីរបស់ខ្ញុំ → ការបញ្ជាទិញរបស់ខ្ញុំ។ "
     "bot ក៏នឹងផ្ញើសារមកអ្នកនៅទីនេះ នៅពេលការបញ្ជាទិញមានការផ្លាស់ប្តូរ។",
     "You can see all your orders and their status under My account, then My orders. The bot also messages you here "
     "when your order changes."),
    ("paidwait", "⏳ បង់ហើយ តែមិនទាន់ឃើញ · Paid, still waiting",
     "ខ្ញុំបានបង់ហើយ តែការបញ្ជាទិញនៅតែ \"រង់ចាំការបង់ប្រាក់\"", "I paid but my order still says \"Awaiting payment\"",
     "ការបញ្ជាក់ពីធនាគារជាធម្មតាចំណាយពេលតិចជាងមួយនាទី។ សូមរង់ចាំបន្តិច ហើយផ្ទុកទំព័រឡើងវិញ។ "
     "ប្រសិនបើនៅតែមិនប្តូរក្រោយ 15 នាទី សូមផ្ញើលេខការបញ្ជាទិញ និងបង្កាន់ដៃបង់ប្រាក់ពីកម្មវិធីធនាគាររបស់អ្នកមកយើង ហើយយើងនឹងពិនិត្យជូន។",
     "Bank confirmations usually take less than a minute, so please wait a few minutes and refresh the page. If it still "
     "hasn't changed after 15 minutes, send us your order number and the payment receipt from your banking app, and we "
     "will check it for you."),
    ("qr", "⌛ QR ផុតកំណត់ · QR code expired", "QR កូដរបស់ខ្ញុំផុតកំណត់", "My QR code expired",
     "QR កូដមានសុពលភាព {qr} នាទី។ ប្រសិនបើអ្នកមិនទាន់បង់ សូមត្រឡប់ទៅការប្រគុំតន្ត្រី ហើយទិញម្តងទៀតដើម្បីទទួល QR ថ្មី។ "
     "ប្រសិនបើអ្នកបានបង់ដោយ QR ចាស់រួចហើយ សូមកុំបង់ម្តងទៀត៖ ផ្ញើលេខការបញ្ជាទិញ និងបង្កាន់ដៃបង់ប្រាក់មកយើង។",
     "A QR code lasts {qr} minutes. If you haven't paid yet, go back to the concert and buy again to get a new one. If you "
     "already paid with the old QR, don't pay again: send us your order number and payment receipt."),
    ("missing", "🔎 រកការប្រគុំតន្ត្រីមិនឃើញ · Concert not listed", "រកមិនឃើញការប្រគុំតន្ត្រីដែលខ្ញុំចង់បាន",
     "The concert I want isn't on TicketNest",
     "ចុច \"ជូនដំណឹងខ្ញុំ\" នៅលើទំព័រការប្រគុំតន្ត្រី ហើយយើងនឹងផ្ញើសារមកអ្នកនៅពេលមានសំបុត្រដាក់លក់។ "
     "ប្រសិនបើការប្រគុំតន្ត្រីមិនមាននៅលើគេហទំព័រទាល់តែសោះ សូមប្រើ \"ស្នើបន្ថែមការប្រគុំតន្ត្រី\" ហើយក្រុមការងារនឹងបន្ថែមវា។",
     "Tap \"Notify me\" on the concert page and we will message you when tickets are listed. If the concert isn't on the "
     "site at all, use \"Request a concert\" and our team will add it."),
    ("telegram", "📱 ត្រូវការ Telegram ទេ? · Need Telegram?", "តើខ្ញុំត្រូវមាន Telegram ទេ?", "Do I need Telegram?",
     "Telegram ជាវិធីងាយស្រួលបំផុត៖ យើងប្រគល់សំបុត្រ និងផ្ញើដំណឹងនៅទីនោះ។ "
     "ប្រសិនបើអ្នកមិនមាន Telegram សូមបញ្ចូលលេខទូរស័ព្ទពេលបង់ប្រាក់ ហើយក្រុមការងារនឹងទាក់ទងអ្នកតាមទូរស័ព្ទ។",
     "Telegram is the easiest way: we deliver tickets and send updates there. If you don't have Telegram, enter your phone "
     "number at checkout and our team will contact you by phone."),
    ("cancel", "✖️ លុប ឬប្តូរការបញ្ជាទិញ · Cancel or change", "តើអាចលុប ឬប្តូរការបញ្ជាទិញបានទេ?", "Can I cancel or change my order?",
     "មុនពេលបង់ប្រាក់ មិនចាំបាច់ធ្វើអ្វីទេ៖ ការបញ្ជាទិញដែលមិនទាន់បង់នឹងលុបចោលដោយខ្លួនឯងក្រោយ {qr} នាទី។ "
     "ក្រោយពេលបង់ យើងមិនអាចលុបចោលដោយសារការប្តូរចិត្តទេ ប៉ុន្តែអ្នកអាចលក់សំបុត្របន្តនៅលើ TicketNest បាន។ ចង់បានសំបុត្រផ្សេង? ផ្ញើសារមកក្រុមការងារ។",
     "Before you pay, just leave it: an unpaid order cancels itself after {qr} minutes. After you pay, we can't cancel for "
     "a change of mind, but you can resell the ticket on TicketNest. Need a different ticket? Message our team."),
    ("human", "💬 និយាយជាមួយក្រុមការងារ · Talk to our team", "និយាយជាមួយក្រុមការងារ", "Talk to our team",
     "បាទ/ចាស។ សរសេរសាររបស់អ្នកនៅទីនេះ ហើយក្រុមការងាររបស់យើងនឹងឆ្លើយអ្នកក្នុងការជជែកនេះ។ "
     "វាជាឯកជន៖ មានតែក្រុមការងាររបស់យើងប៉ុណ្ណោះដែលអាចមើលឃើញ។",
     "Sure. Type your message here and our team will answer you in this chat. It's private: only our team can see it."),
]
BY_KEY = {q[0]: q for q in QUESTIONS}

GREETING = ("👋 <b>សួស្តី សូមស្វាគមន៍មកកាន់ {site}!</b>\n"
            "តើខ្ញុំអាចជួយអ្វីបាន? ចុចលើសំណួរខាងក្រោម ឬសរសេរសាររបស់អ្នក ហើយក្រុមការងាររបស់យើងនឹងឆ្លើយអ្នកនៅទីនេះ។\n\n"
            "👋 <b>Hi, welcome to {site}!</b>\n"
            "What can I help you with? Tap a question below, or type your message and our team will answer you here.")
# the reply to a customer's first message: they know it reached the team, and can get an answer at once meanwhile
GOT_IT = ("👋 <b>សួស្តី! តើខ្ញុំអាចជួយអ្វីបាន?</b>\n"
          "✅ យើងបានទទួលសាររបស់អ្នកហើយ។ ក្រុមការងាររបស់យើងនឹងឆ្លើយអ្នកនៅទីនេះឆាប់ៗ។ ការជជែកនេះជាឯកជន។ "
          "ខណៈពេលរង់ចាំ សូមចុចលើសំណួរខាងក្រោម ដើម្បីទទួលចម្លើយភ្លាមៗ។\n\n"
          "👋 <b>Hi! What can I help you with?</b>\n"
          "✅ We got your message. Our team will answer you here soon. This chat is private. "
          "While you wait, tap a question below for an instant answer.")
MORE = [{"text": "❓ សំណួរផ្សេងទៀត · Other questions", "callback_data": "faq:menu"}]


def menu() -> list[list[dict]]:
    return [[{"text": q[1], "callback_data": f"faq:{q[0]}"}] for q in QUESTIONS]


def _pct(bps: int) -> str:
    return f"{bps / 100:g}%"


def _money(dollars: float) -> str:
    return f"${dollars:g}"


def _values(db: Session) -> dict:
    commission, markup = fees(db)
    buyer, seller = _money(100 + markup / 100), _money(100 - commission / 100)
    c = _pct(commission)
    if markup == 0:
        km = (f"ការផ្តល់ជូនពិសេស៖ អ្នកទិញមិនបង់ថ្លៃសេវាទេ គឺបង់តែតម្លៃរបស់អ្នកលក់ប៉ុណ្ណោះ។ អ្នកលក់ទទួលតម្លៃរបស់ខ្លួន ដកកម្រៃជើងសារ {c}។ "
              f"ឧទាហរណ៍៖ សំបុត្រ $100 អ្នកទិញបង់ {buyer} ហើយអ្នកលក់ទទួល {seller}។")
        en = (f"Launch offer: buyers pay no fee, only the seller's price. Sellers receive their price minus a {c} commission. "
              f"Example: a $100 ticket costs the buyer {buyer}, and the seller receives {seller}.")
    else:
        m = _pct(markup)
        km = (f"អ្នកទិញបង់តម្លៃរបស់អ្នកលក់ បូកថ្លៃសេវា {m}។ អ្នកលក់ទទួលតម្លៃរបស់ខ្លួន ដកកម្រៃជើងសារ {c}។ "
              f"ឧទាហរណ៍៖ សំបុត្រ $100 អ្នកទិញបង់ {buyer} ហើយអ្នកលក់ទទួល {seller}។")
        en = (f"Buyers pay the seller's price plus a {m} fee. Sellers receive their price minus a {c} commission. "
              f"Example: a $100 ticket costs the buyer {buyer}, and the seller receives {seller}.")
    return {"qr": int(get_setting(db, "payments")["qr_expiry_minutes"]), "fees_km": km, "fees_en": en}


def answer(db: Session, key: str) -> str | None:
    q = BY_KEY.get(key)
    if not q:
        return None
    v = _values(db)
    return (f"<b>{e(q[2])}</b>\n{e(q[4].format(**v))}\n\n"
            f"<b>{e(q[3])}</b>\n{e(q[5].format(**v))}")


def greet(chat_id, site: str, extra: str = "", app: list[list[dict]] | None = None) -> None:
    tg.send_now(chat_id, GREETING.format(site=e(site)) + extra, (app or []) + menu())


def button(db: Session, chat_id, key: str, site: str) -> None:
    """A question button was tapped in the bot's private chat."""
    if key == "menu":
        greet(chat_id, site)
        return
    text = answer(db, key)
    if text:
        tg.send_now(chat_id, text, [MORE])
