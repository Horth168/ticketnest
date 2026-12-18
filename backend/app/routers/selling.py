"""Sell tickets: sellers submit listings (with proof files) that wait for admin approval."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from app.models import (Concert, ConcertStatus, ListingStatus, Order, OrderItem, OrderStatus, SellerTicket, TicketCategory,
                        TicketImage, TicketListing, TicketType, User)
from app.schemas import ConcertRequestIn, ListingEditIn
from app.security import get_current_user
from app.serializers import listing_owner
from app.services import audit, notify, seller_tickets, still_have, storage, wallet
from app.services.pricing import quote_for
from app.utils import NO_CONTACT, as_aware, clean_phone, clean_text, clean_tg_username, to_cents, utcnow

from app.services.human import require_human

router = APIRouter(prefix="/api/sell", tags=["Sell tickets"])
MAX_FILES = 5
PAID_STATES = (OrderStatus.paid, OrderStatus.preparing, OrderStatus.awaiting_delivery, OrderStatus.delivered,
               OrderStatus.completed)


class StillHaveIn(BaseModel):
    have: bool


def _price(v: str, label: str) -> int:
    try:
        cents = to_cents(v)
    except ValueError as e:
        raise HTTPException(422, f"Enter a valid {label}") from e
    if not 100 <= cents <= 5_000_000:
        raise HTTPException(422, f"{label.capitalize()} must be between $1 and $50,000")
    return cents


@router.get("/preview")
def preview(price: str, db: Session = Depends(get_db)):
    """What the buyer pays and what the seller receives for a listing price (live as they type)."""
    q = quote_for(db, _price(price, "listing price"), 1)
    return {"listing_price_cents": q.unit_price_cents, "buyer_pays_cents": q.unit_total_cents,
            "commission_cents": q.unit_commission_cents, "you_receive_cents": q.seller_payout_cents,
            "commission_bps": q.commission_bps, "markup_bps": q.markup_bps}


@router.post("/listings", status_code=201)
@limiter.limit("20/hour")
async def create_listing(request: Request,
                         concert_id: int = Form(...), category_id: int | None = Form(None), new_category: str = Form(""),
                         original_price: str = Form(...), price: str = Form(...), quantity: int = Form(...),
                         seat_info: str = Form(""), ticket_type: str = Form("e_ticket"), notes: str = Form(""),
                         contact_name: str = Form(...), contact_phone: str = Form(""), contact_telegram: str = Form(""),
                         payout_method: str = Form(...), payout_account_name: str = Form(...),
                         payout_account_number: str = Form(...), confirm_owner: bool = Form(...),
                         show_at: str = Form(""), different_ticket: bool = Form(False),
                         files: list[UploadFile] = File(...),
                         receipts: list[UploadFile] = File(...),
                         payout_qr: UploadFile | None = File(None),
                         user: User = Depends(get_current_user), db: Session = Depends(get_db),
                         _h: None = Depends(require_human)):
    if not confirm_owner:
        raise HTTPException(422, "Please confirm the tickets are yours and genuine")
    concert = db.get(Concert, concert_id)
    if not concert or not concert.is_published or concert.status == ConcertStatus.cancelled \
            or concert.last_at < utcnow():
        raise HTTPException(400, "Choose an upcoming concert")
    from app.services.listings import resolve_show_day
    show_day = resolve_show_day(concert, show_at)
    if new_category.strip():
        from app.services.listings import propose_category
        cat = propose_category(db, concert, new_category, user)
    else:
        cat = db.get(TicketCategory, category_id) if category_id else None
        if not cat or cat.concert_id != concert.id or not cat.is_active:
            raise HTTPException(400, "Choose a ticket category for this concert")
    if not 1 <= quantity <= 20:
        raise HTTPException(422, "Quantity must be between 1 and 20")
    from app.services.listings import find_duplicate
    dup = find_duplicate(db, seller_id=user.id, concert_id=concert.id, category_id=cat.id, show_at=show_day,
                         seat_info=seat_info)
    if dup and not different_ticket:
        from fastapi.responses import JSONResponse
        cat_name = cat.name
        db.rollback()
        return JSONResponse(status_code=409, content={
            "detail": f"You already listed this ticket (listing #{dup.id}, {cat_name}"
                      + (f", {dup.seat_info}" if dup.seat_info else "") + "). To change the price, edit that listing "
                      "instead: Account > My listings > Edit. Listing the same ticket twice could sell it to two buyers.",
            "errors": [{"field": "duplicate_of", "message": str(dup.id)}]})
    if ticket_type not in {t.value for t in TicketType}:
        raise HTTPException(422, "Choose a ticket type")
    try:
        tg_name, phone = clean_tg_username(contact_telegram), clean_phone(contact_phone)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if not tg_name and not phone:
        raise HTTPException(422, NO_CONTACT)
    if not files or len(files) > MAX_FILES:
        raise HTTPException(422, f"Upload 1 to {MAX_FILES} ticket proof files (photos or PDF)")
    if not receipts or len(receipts) > MAX_FILES:
        raise HTTPException(422, "Upload the purchase receipt that shows what you paid for the ticket")
    for label, v in (("your name", contact_name), ("payout method", payout_method),
                     ("account name", payout_account_name), ("account number", payout_account_number)):
        if len(v.strip()) < 2:
            raise HTTPException(422, f"Enter {label}")

    stored = []
    for role, group in (("proof", files), ("receipt", receipts)):
        for f in group:
            data, kind = await storage.read_upload(f, allow_pdf=True)
            stored.append((role, storage.save_private(data, kind, "proofs"), kind, (f.filename or role)[:200], len(data)))
    qr_key = ""
    if payout_qr is not None and payout_qr.filename:
        data, kind = await storage.read_upload(payout_qr, allow_pdf=False)
        qr_key = storage.save_private(data, kind, "payout-qr")

    _check_price_cap(db, _price(price, "listing price"), _price(original_price, "original price"))
    listing = TicketListing(
        seller_id=user.id, concert_id=concert.id, category_id=cat.id,
        original_price_cents=_price(original_price, "original price"), price_cents=_price(price, "listing price"),
        quantity=quantity, show_at=show_day, seat_info=clean_text(seat_info, 200), ticket_type=TicketType(ticket_type),
        notes=clean_text(notes, 2000), status=ListingStatus.pending, contact_name=clean_text(contact_name, 120),
        contact_phone=phone, contact_telegram=tg_name,
        payout_method=clean_text(payout_method, 40), payout_account_name=clean_text(payout_account_name, 120),
        payout_account_number=clean_text(payout_account_number, 64), payout_qr_key=qr_key or user.payout_qr_key)
    listing.files = [TicketImage(kind=r, storage_key=k, content_type=t, original_name=n, size_bytes=z) for r, k, t, n, z in stored]
    db.add(listing)
    if not user.telegram_username:
        user.telegram_username = tg_name
    if phone and not user.phone:
        user.phone = phone
    # remember payout details on the profile for next time
    user.payout_method = listing.payout_method
    user.payout_account_name = listing.payout_account_name
    user.payout_account_number = listing.payout_account_number
    if qr_key:
        user.payout_qr_key = qr_key
    db.flush()
    audit.log(db, "listing.create", "listing", listing.id, actor=user,
              data={"price_cents": listing.price_cents, "qty": quantity})
    notify.new_listing(db, listing)
    db.commit()
    from app.services import email as mail
    mail.send_listing_submitted(db, listing)
    return listing_owner(db, listing)


def _own(db: Session, user: User, listing_id: int) -> TicketListing:
    l = db.get(TicketListing, listing_id)
    if not l or l.seller_id != user.id:
        raise HTTPException(404, "Listing not found")
    return l


@router.get("/listings")
def my_listings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(TicketListing).filter_by(seller_id=user.id).order_by(TicketListing.created_at.desc()).all()
    return [listing_owner(db, l) for l in rows]


@router.get("/dashboard")
def seller_dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(TicketListing).filter_by(seller_id=user.id).all()
    sold = (db.query(func.coalesce(func.sum(OrderItem.quantity), 0),
                     func.coalesce(func.sum(OrderItem.unit_price_cents * OrderItem.quantity), 0))
            .join(Order).filter(OrderItem.seller_id == user.id, Order.status.in_(PAID_STATES)).one())
    net = (db.query(func.coalesce(func.sum(Order.seller_payout_cents), 0)).join(OrderItem)
           .filter(OrderItem.seller_id == user.id, Order.status.in_(PAID_STATES)).scalar())
    w = wallet.get_wallet(db, user.id)
    from app.models import WithdrawalRequest, WithdrawalStatus
    wd = db.query(WithdrawalRequest).filter_by(user_id=user.id)
    db.commit()
    return {"total_listings": len(rows),
            "available_tickets": sum(l.available for l in rows if l.status == ListingStatus.available),
            "pending_listings": sum(1 for l in rows if l.status == ListingStatus.pending),
            "sold_tickets": int(sold[0]), "gross_sales_cents": int(sold[1]),
            "commission_cents": int(sold[1]) - int(net), "net_earnings_cents": int(net),
            "wallet": {"pending_cents": w.pending_cents, "available_cents": w.available_cents,
                       "held_cents": w.held_cents, "withdrawn_cents": w.withdrawn_cents},
            "pending_withdrawals": wd.filter_by(status=WithdrawalStatus.pending).count(),
            "completed_withdrawals": wd.filter_by(status=WithdrawalStatus.paid).count()}


def _check_price_cap(db: Session, price_cents: int, face_cents: int) -> None:
    """Optional fair-price rule (Admin -> Settings -> Buyer protection)."""
    from app.services.settings_store import get_setting
    from app.utils import fmt_usd2
    cap = int(get_setting(db, "protection").get("price_cap_pct") or 0)
    if cap and price_cents > face_cents * cap // 100:
        raise HTTPException(422, f"TicketNest keeps resale prices fair: your price can be at most {cap}% of the "
                                 f"face value ({fmt_usd2(face_cents * cap // 100)} per ticket).")


@router.patch("/listings/{listing_id}")
def edit_listing(listing_id: int, body: ListingEditIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """Pending/rejected listings can be changed freely (and go back to review). On a live listing, lowering the
    price or the quantity keeps it on sale (nothing a buyer relies on gets worse); any other change goes back to
    review. Nothing can change while a buyer is checking out."""
    l = _own(db, user, listing_id)
    if l.status not in (ListingStatus.pending, ListingStatus.rejected, ListingStatus.available) or l.quantity_reserved:
        raise HTTPException(400, "This listing can't be edited right now")
    was_live = l.status == ListingStatus.available
    before = {"price": l.price_cents, "original": l.original_price_cents, "qty": l.quantity, "seat": l.seat_info,
              "notes": l.notes, "type": l.ticket_type, "show": l.show_at}
    if body.price is not None:
        l.price_cents = _price(str(body.price), "listing price")
    if body.original_price is not None:
        l.original_price_cents = _price(str(body.original_price), "original price")
    _check_price_cap(db, l.price_cents, l.original_price_cents)
    if body.quantity is not None:
        if body.quantity < l.quantity_sold:
            raise HTTPException(400, f"{l.quantity_sold} ticket(s) are already sold")
        l.quantity = body.quantity
    if body.seat_info is not None:
        l.seat_info = clean_text(body.seat_info, 200)
    if body.notes is not None:
        l.notes = clean_text(body.notes, 2000)
    if body.ticket_type:
        l.ticket_type = TicketType(body.ticket_type)
    if body.show_at is not None and not l.quantity_sold:
        from app.services.listings import resolve_show_day
        l.show_at = resolve_show_day(l.concert, body.show_at)
    stays_live = (was_live and l.price_cents <= before["price"] and l.original_price_cents == before["original"]
                  and l.quantity <= before["qty"] and l.seat_info == before["seat"] and l.notes == before["notes"]
                  and l.ticket_type == before["type"] and l.show_at == before["show"])
    if l.quantity_sold and l.quantity_sold == l.quantity:
        l.status = ListingStatus.sold
    elif stays_live:
        l.status = ListingStatus.available   # a lower price / fewer tickets: stays on sale
    else:
        l.status = ListingStatus.pending  # any other change is reviewed again before it is public
    l.rejection_reason = ""
    l.still_confirmed_at = utcnow()
    audit.log(db, "listing.edit", "listing", l.id, actor=user, data=body.model_dump(exclude_none=True, mode="json"))
    db.flush()
    if l.status == ListingStatus.pending:
        notify.new_listing(db, l, edited=True, old_price=l.last_live_price_cents or before["price"])
    elif stays_live and (l.price_cents != before["price"] or l.quantity != before["qty"]):
        notify.listing_lowered(db, l, before["price"], before["qty"])
        if l.price_cents < before["price"]:
            from app.services import channel
            channel.post_listing(db, l, price_drop_from=before["price"])
            l.last_live_price_cents = l.price_cents
    db.commit()
    return listing_owner(db, l)


@router.post("/listings/{listing_id}/cancel")
def cancel_listing(listing_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    l = _own(db, user, listing_id)
    if l.status not in (ListingStatus.pending, ListingStatus.rejected, ListingStatus.available, ListingStatus.approved) \
            or l.quantity_reserved:
        raise HTTPException(400, "This listing can't be cancelled now (a buyer may be paying for it)")
    l.status = ListingStatus.cancelled
    audit.log(db, "listing.cancel", "listing", l.id, actor=user)
    db.commit()
    return listing_owner(db, l)


@router.post("/listings/{listing_id}/still-have")
def still_have_it(listing_id: int, body: StillHaveIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    l = _own(db, user, listing_id)
    still_have.answer(db, l, body.have, user)
    db.commit()
    return listing_owner(db, l)


@router.get("/listings/{listing_id}/files/{file_id}")
def my_proof(listing_id: int, file_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    l = _own(db, user, listing_id)
    f = next((f for f in l.files if f.id == file_id), None)
    if not f:
        raise HTTPException(404, "File not found")
    return Response(storage.read_private(f.storage_key), media_type=f.content_type,
                    headers={"Cache-Control": "private, no-store", "Content-Disposition": "inline"})


# ---------------------------------------------------------------- handing over sold tickets
def _sale(db: Session, user: User, number: str) -> Order:
    o = db.query(Order).join(OrderItem).filter(Order.order_number == number, OrderItem.seller_id == user.id,
                                               Order.status.in_(PAID_STATES)).first()
    if not o:
        raise HTTPException(404, "Sale not found")
    return o


@router.get("/sales")
def my_sales(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (db.query(Order).join(OrderItem).filter(OrderItem.seller_id == user.id, Order.status.in_(PAID_STATES))
            .order_by(Order.paid_at.desc()).limit(50).all())
    return [seller_tickets.sale_out(db, o) for o in rows]


@router.post("/sales/{number}/tickets", status_code=201)
@limiter.limit("30/hour")
async def send_ticket(request: Request, number: str, files: list[UploadFile] = File(...),
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    o = _sale(db, user, number)
    if o.status not in seller_tickets.TO_DELIVER:
        raise HTTPException(400, "This ticket was already delivered to the buyer")
    if len(o.seller_tickets) + len(files) > seller_tickets.MAX_FILES:
        raise HTTPException(422, f"You can upload up to {seller_tickets.MAX_FILES} files for one sale")
    checked = [(*await storage.read_upload(f, allow_pdf=True), (f.filename or "ticket")[:200]) for f in files]
    for data, kind, name in checked:
        o.seller_tickets.append(SellerTicket(storage_key=storage.save_private(data, kind, "seller-tickets"),
                                             content_type=kind, original_name=name))
    audit.log(db, "order.seller_ticket", "order", o.id, actor=user, data={"files": len(checked)})
    seller_tickets.received(db, o, len(checked))
    db.commit()
    db.refresh(o)
    return seller_tickets.sale_out(db, o)


@router.get("/sales/{number}/tickets/{file_id}")
def my_sent_ticket(number: str, file_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    f = next((f for f in _sale(db, user, number).seller_tickets if f.id == file_id), None)
    if not f:
        raise HTTPException(404, "File not found")
    return Response(storage.read_private(f.storage_key), media_type=f.content_type,
                    headers={"Cache-Control": "private, no-store", "Content-Disposition": "inline"})


# ---------------------------------------------------------------- concert requests
@router.get("/concert-requests")
def my_concert_requests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models import ConcertRequest
    from app.services import concert_requests as creq
    rows = db.query(ConcertRequest).filter(ConcertRequest.user_id == user.id).order_by(ConcertRequest.id.desc()).limit(30)
    return [creq.out(r) for r in rows]


@router.get("/concert-requests/match")
@limiter.limit("60/minute")
def concert_request_match(request: Request, artist: str = "", title: str = "", starts_at: str = "",
                          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """While a customer fills in the request form: concerts already on TicketNest that look like the same one,
    so they can sell straight away instead of requesting it again."""
    from datetime import datetime
    from app.services import concert_requests as creq
    when = None
    if starts_at:
        try:
            when = datetime.fromisoformat(starts_at.replace("Z", "+00:00"))
        except ValueError:
            when = None
    return [creq.match_out(c) for c in creq.listed_matches(db, artist[:120], title[:200], when)]


@router.post("/concert-requests", status_code=201, dependencies=[Depends(require_human)])
@limiter.limit("6/hour")
def request_concert(request: Request, body: ConcertRequestIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """Ask TicketNest to add a concert that isn't listed yet. An admin reviews it, usually within 2-3 hours."""
    from app.services import concert_requests as creq
    r = creq.create(db, user, body.model_dump())
    db.commit()
    return creq.out(r)
