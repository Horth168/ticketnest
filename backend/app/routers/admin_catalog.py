"""Admin: artists, concerts, ticket categories, images."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Artist, Concert, ConcertStatus, TicketCategory, TicketListing, User
from app.schemas import ArtistIn, ConcertIn, ConcertRequestApproveIn, ConcertRequestRejectIn
from app.security import require_admin, require_staff
from app.serializers import artist_out, concert_card
from app.services import audit, storage
from app.utils import iso, slugify, to_cents

router = APIRouter(prefix="/api/admin", tags=["Admin · catalogue"])


def _unique_slug(db: Session, model, base: str, current_id: int | None = None) -> str:
    slug, n = base, 2
    while (row := db.query(model).filter_by(slug=slug).first()) and row.id != current_id:
        slug = f"{base}-{n}"
        n += 1
    return slug


# ---------------------------------------------------------------- artists
@router.get("/artists")
def list_artists(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    counts = dict(db.query(Concert.artist_id, func.count(Concert.id)).group_by(Concert.artist_id).all())
    return [artist_out(a, upcoming=counts.get(a.id, 0)) for a in db.query(Artist).order_by(Artist.name).all()]


@router.post("/artists", status_code=201)
def create_artist(body: ArtistIn, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    if db.query(Artist).filter(func.lower(Artist.name) == body.name.lower()).first():
        raise HTTPException(409, "This artist already exists")
    a = Artist(**body.model_dump(), slug=_unique_slug(db, Artist, slugify(body.name)))
    db.add(a)
    db.flush()
    audit.log(db, "artist.create", "artist", a.id, actor=user, data={"name": a.name})
    db.commit()
    return artist_out(a)


@router.put("/artists/{artist_id}")
def update_artist(artist_id: int, body: ArtistIn, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    a = db.get(Artist, artist_id)
    if not a:
        raise HTTPException(404, "Artist not found")
    clash = db.query(Artist).filter(func.lower(Artist.name) == body.name.lower(), Artist.id != a.id).first()
    if clash:
        raise HTTPException(409, "Another artist has this name")
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    a.slug = _unique_slug(db, Artist, slugify(body.name), a.id)
    audit.log(db, "artist.update", "artist", a.id, actor=user)
    db.commit()
    return artist_out(a)


@router.delete("/artists/{artist_id}")
def delete_artist(artist_id: int, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    a = db.get(Artist, artist_id)
    if not a:
        raise HTTPException(404, "Artist not found")
    if db.query(Concert.id).filter_by(artist_id=a.id).first():
        a.is_active = False  # keep history: concerts and orders point at it
        msg = "Artist has concerts, so it was hidden instead of deleted"
    else:
        db.delete(a)
        msg = "Artist deleted"
    audit.log(db, "artist.delete", "artist", artist_id, actor=user)
    db.commit()
    return {"ok": True, "message": msg}


# ---------------------------------------------------------------- uploads (public images)
@router.post("/uploads/image")
async def upload_image(folder: str = "posters", file: UploadFile = File(...), _: User = Depends(require_staff)):
    if folder not in ("posters", "artists", "brand"):
        raise HTTPException(400, "Unknown folder")
    data, kind = await storage.read_upload(file, allow_pdf=False)
    return {"url": storage.save_public(data, kind, folder)}


# ---------------------------------------------------------------- concerts
def concert_admin(db: Session, c: Concert) -> dict:
    listed = dict(db.query(TicketListing.status, func.count(TicketListing.id))
                  .filter(TicketListing.concert_id == c.id).group_by(TicketListing.status).all())
    return {**concert_card(c), "artist_id": c.artist_id, "description": c.description, "doors_open": c.doors_open,
            "delivery_info": c.delivery_info, "created_at": iso(c.created_at),
            "seat_layout": c.seat_layout, "is_demo": c.is_demo,
            "listing_counts": {k.value if hasattr(k, "value") else k: v for k, v in listed.items()},
            "categories": [{"id": x.id, "name": x.name, "description": x.description, "is_proposed": x.is_proposed,
                            "face_value_cents": x.face_value_cents, "sort_order": x.sort_order,
                            "is_active": x.is_active, "map_zones": x.map_zones} for x in c.categories]}


@router.get("/concerts")
def list_concerts(db: Session = Depends(get_db), _: User = Depends(require_staff), q: str = ""):
    query = db.query(Concert).join(Artist).options(joinedload(Concert.artist))
    if q:
        query = query.filter(Concert.title.ilike(f"%{q[:80]}%") | Artist.name.ilike(f"%{q[:80]}%"))
    return [concert_admin(db, c) for c in query.order_by(Concert.starts_at.desc()).all()]


@router.get("/concerts/{concert_id}")
def get_concert(concert_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    c = db.get(Concert, concert_id)
    if not c:
        raise HTTPException(404, "Concert not found")
    return concert_admin(db, c)


def _apply_categories(db: Session, c: Concert, cats) -> None:
    seen = set()
    for ci in cats:
        key = ci.name.strip().lower()
        if key in seen:
            raise HTTPException(422, f"Category '{ci.name}' is listed twice")
        seen.add(key)
    # A category is matched by its NAME first: retyping names to reorder rows (e.g. the "CAT 4" row becomes
    # "VIP" and the "VIP" row becomes "CAT 7") just reorders them. Renaming rows in place would swap names
    # between categories that listings already point to, and trips the one-name-per-concert rule mid-save.
    existing = list(c.categories)
    by_name = {x.name.strip().lower(): x for x in existing}
    by_id = {x.id: x for x in existing}
    claimed: dict[int, TicketCategory] = {}
    for i, ci in enumerate(cats):
        row = by_name.get(ci.name.strip().lower())
        if row is not None:
            claimed[i] = row
    used = {id(r) for r in claimed.values()}
    for i, ci in enumerate(cats):     # a true rename: the old name is gone from the form and the new one is new
        if i in claimed or not ci.id:
            continue
        row = by_id.get(ci.id)
        if row is not None and id(row) not in used and row.name.strip().lower() not in seen:
            claimed[i] = row
            used.add(id(row))
    leftovers = [x for x in existing if id(x) not in used]
    for i, ci in enumerate(cats):
        face = to_cents(ci.face_value) if ci.face_value not in (None, "") else None
        row = claimed.get(i)
        if row is None:
            row = TicketCategory()
            c.categories.append(row)       # added once (concert= in the constructor added it twice)
        row.name, row.description, row.face_value_cents = ci.name, ci.description, face
        row.sort_order, row.is_active = ci.sort_order or i, ci.is_active
        if ci.is_active:
            row.is_proposed = False      # an admin switched a seller's proposed category on
        row.map_zones = ",".join(z.strip() for z in (ci.map_zones or "").split(",") if z.strip())[:400]
    for leftover in leftovers:   # removed from the form
        if db.query(TicketListing.id).filter_by(category_id=leftover.id).first():
            leftover.is_active = False   # listings use it: hide, don't delete
        else:
            c.categories.remove(leftover)


def _extra_dates(starts_at, extra) -> list[str]:
    """Other show days as ISO strings: no duplicates, not equal to the first day, earliest first."""
    from app.utils import as_aware
    first = as_aware(starts_at)
    out = sorted({as_aware(d) for d in extra or [] if abs((as_aware(d) - first).total_seconds()) >= 60})
    return [d.isoformat() for d in out]


def _check_removed_days(db: Session, c: Concert, new_days: list) -> None:
    """Don't drop a show day that still has tickets listed for it."""
    from app.models import ListingStatus
    from app.utils import as_aware, fmt_local
    from datetime import datetime
    keep = [as_aware(datetime.fromisoformat(d) if isinstance(d, str) else d) for d in new_days]
    live = (ListingStatus.pending, ListingStatus.approved, ListingStatus.available, ListingStatus.reserved, ListingStatus.sold,
            ListingStatus.paused)
    for l in db.query(TicketListing).filter(TicketListing.concert_id == c.id, TicketListing.show_at.isnot(None),
                                           TicketListing.status.in_(live)):
        if not any(abs((as_aware(l.show_at) - d).total_seconds()) < 60 for d in keep):
            raise HTTPException(409, f"Listing #{l.id} is for {fmt_local(l.show_at, '%a %d %b %Y, %H:%M')}. "
                                     "Keep that show day, or disable the listing first.")


@router.post("/concerts", status_code=201)
def create_concert(body: ConcertIn, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    artist = db.get(Artist, body.artist_id)
    if not artist:
        raise HTTPException(400, "Choose an artist")
    data = body.model_dump(exclude={"categories"})
    data["status"] = ConcertStatus(data["status"])
    data["extra_dates"] = _extra_dates(body.starts_at, body.extra_dates)
    c = Concert(**data, slug=_unique_slug(db, Concert, slugify(f"{artist.name} {body.title} {body.city}")))
    db.add(c)
    _apply_categories(db, c, body.categories)
    db.flush()
    audit.log(db, "concert.create", "concert", c.id, actor=user, data={"title": c.title})
    from app.services import channel, notify
    channel.post_concert(db, c)
    notify.followers_new_concert(db, c)
    db.commit()
    return concert_admin(db, c)


@router.put("/concerts/{concert_id}")
def update_concert(concert_id: int, body: ConcertIn, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    c = db.get(Concert, concert_id)
    if not c:
        raise HTTPException(404, "Concert not found")
    if not db.get(Artist, body.artist_id):
        raise HTTPException(400, "Choose an artist")
    extra = _extra_dates(body.starts_at, body.extra_dates)
    _check_removed_days(db, c, [body.starts_at, *extra])
    for k, v in body.model_dump(exclude={"categories", "extra_dates"}).items():
        setattr(c, k, ConcertStatus(v) if k == "status" else v)
    c.extra_dates = extra
    if c.is_demo:
        c.is_published = False   # demo concerts stay staff-only
    _apply_categories(db, c, body.categories)
    audit.log(db, "concert.update", "concert", c.id, actor=user)
    db.flush()
    from app.services import channel, notify
    channel.post_concert(db, c)          # first time it is published (never posted twice)
    notify.followers_new_concert(db, c)  # artist followers, once per concert
    db.commit()
    db.refresh(c)
    return concert_admin(db, c)


@router.post("/concerts/{concert_id}/announce")
def announce_concert(concert_id: int, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    """Post this concert to the TicketNest Telegram channel again (with Buy / Sell buttons)."""
    from app.services import channel
    c = db.get(Concert, concert_id)
    if not c:
        raise HTTPException(404, "Concert not found")
    if not channel.target(db):
        raise HTTPException(400, "Set the Telegram channel first: Settings > Telegram")
    if not channel.post_concert(db, c, force=True):
        raise HTTPException(400, "Only published concerts can be posted")
    audit.log(db, "concert.announce", "concert", c.id, actor=user)
    db.commit()
    return {"ok": True}


@router.delete("/concerts/{concert_id}")
def delete_concert(concert_id: int, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    c = db.get(Concert, concert_id)
    if not c:
        raise HTTPException(404, "Concert not found")
    if db.query(TicketListing.id).filter_by(concert_id=c.id).first():
        c.is_published = False
        msg = "This concert has listings, so it was unpublished instead of deleted"
    else:
        db.delete(c)
        msg = "Concert deleted"
    audit.log(db, "concert.delete", "concert", concert_id, actor=user)
    db.commit()
    return {"ok": True, "message": msg}


# ---------------------------------------------------------------- concert requests from customers
@router.get("/concert-requests")
def list_concert_requests(status: str = "pending", db: Session = Depends(get_db), _: User = Depends(require_staff)):
    from app.models import ConcertRequest, ConcertRequestStatus
    from app.services import concert_requests as creq
    q = db.query(ConcertRequest)
    if status in {s.value for s in ConcertRequestStatus}:
        q = q.filter(ConcertRequest.status == ConcertRequestStatus(status))
    pending = db.query(func.count(ConcertRequest.id)).filter(ConcertRequest.status == ConcertRequestStatus.pending).scalar()
    return {"pending": pending, "items": [creq.out(r, admin=True, db=db) for r in q.order_by(ConcertRequest.id.desc()).limit(100)]}


@router.post("/concert-requests/{request_id}/approve")
def approve_concert_request(request_id: int, body: ConcertRequestApproveIn, db: Session = Depends(get_db),
                            user: User = Depends(require_staff)):
    from app.models import ConcertRequest
    from app.services import concert_requests as creq
    r = db.get(ConcertRequest, request_id)
    if not r:
        raise HTTPException(404, "Request not found")
    overrides = body.model_dump(exclude={"concert_id"}, exclude_none=True)
    creq.approve(db, r, user, overrides=overrides, link_concert_id=body.concert_id)
    db.commit()
    db.refresh(r)
    return creq.out(r, admin=True, db=db)


@router.post("/concert-requests/{request_id}/reject")
def reject_concert_request(request_id: int, body: ConcertRequestRejectIn, db: Session = Depends(get_db),
                           user: User = Depends(require_staff)):
    from app.models import ConcertRequest
    from app.services import concert_requests as creq
    r = db.get(ConcertRequest, request_id)
    if not r:
        raise HTTPException(404, "Request not found")
    creq.reject(db, r, body.reason, user)
    db.commit()
    db.refresh(r)
    return creq.out(r, admin=True, db=db)
