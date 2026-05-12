import secrets
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

from ..config import settings
from ..db import save_state
from ..deps import UserId
from ..state import store, user_by_id

router = APIRouter(tags=["account"])

BASE_DIR = Path(__file__).resolve().parent.parent.parent
AVATAR_DIR = BASE_DIR / "static" / "media" / "avatars"


class PatchUserBody(BaseModel):
    model_config = {"extra": "allow"}
    name: str | None = None
    email: str | None = None
    phone: str | None = None


class InitEmailBody(BaseModel):
    email: str


class ConfirmEmailBody(BaseModel):
    email: str
    code: str


class InitPhoneBody(BaseModel):
    phone: str


class ConfirmPhoneBody(BaseModel):
    phone: str
    code: str


class InitPaymentBody(BaseModel):
    screeningId: str
    seats: list[dict[str, Any]]
    savePaymentMethod: bool | None = None
    paymentMethodId: str | None = None


class RefundBody(BaseModel):
    bookingId: str


@router.get("/users/@me")
def me(user_id: UserId):
    u = user_by_id(user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": u["id"],
        "name": u["name"],
        "email": u["email"],
        "phone": u["phone"],
        "avatar": u.get("avatar"),
    }


@router.patch("/users/@me")
def patch_me(user_id: UserId, body: PatchUserBody):
    u = user_by_id(user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        if v is not None and k in ("name", "email", "phone"):
            u[k] = v
    save_state("users")
    return {
        "id": u["id"],
        "name": u["name"],
        "email": u["email"],
        "phone": u["phone"],
        "avatar": u.get("avatar"),
    }


@router.patch("/users/@me/avatar")
async def patch_avatar(user_id: UserId, file: UploadFile = File(...)):
    u = user_by_id(user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "avatar").suffix or ".bin"
    dest = AVATAR_DIR / f"{user_id}{ext}"
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    url = f"{settings.api_public_base.rstrip('/')}/media/avatars/{dest.name}"
    u["avatar"] = url
    save_state("users")
    return {"avatar": url}


@router.post("/account/email/init")
def email_init(_: UserId, body: InitEmailBody):
    store.otp_codes[f"email-change:{body.email.lower()}"] = "000000"
    return {"ok": True}


@router.post("/account/email/confirm")
def email_confirm(user_id: UserId, body: ConfirmEmailBody):
    key = f"email-change:{body.email.lower()}"
    if store.otp_codes.get(key) != body.code:
        raise HTTPException(status_code=400, detail="Invalid code")
    u = user_by_id(user_id)
    if u:
        u["email"] = body.email
        save_state("users")
    del store.otp_codes[key]
    return {"ok": True}


@router.post("/account/phone/init")
def phone_init(_: UserId, body: InitPhoneBody):
    store.otp_codes[f"phone-change:{body.phone.strip()}"] = "000000"
    return {"ok": True}


@router.post("/account/phone/confirm")
def phone_confirm(user_id: UserId, body: ConfirmPhoneBody):
    key = f"phone-change:{body.phone.strip()}"
    if store.otp_codes.get(key) != body.code:
        raise HTTPException(status_code=400, detail="Invalid code")
    u = user_by_id(user_id)
    if u:
        u["phone"] = body.phone
        save_state("users")
    del store.otp_codes[key]
    return {"ok": True}


@router.post("/payment/init")
def payment_init(user_id: UserId, body: InitPaymentBody):
    scr = next((s for s in store.screenings if s["id"] == body.screeningId), None)
    if not scr:
        raise HTTPException(status_code=404, detail="Screening not found")
    rs = store.reserved_seats.setdefault(body.screeningId, set())
    for seat in body.seats:
        sid = seat.get("seatId")
        if sid in rs:
            raise HTTPException(status_code=409, detail="Seat already taken")
    for seat in body.seats:
        rs.add(seat["seatId"])
    movie = next(m for m in store.movies if m["id"] == scr["movieId"])
    hall = next(h for h in store.halls if h["id"] == scr["hallId"])
    theater = next(t for t in store.theaters if t["id"] == scr["theaterId"])
    start = datetime.fromisoformat(scr["startAt"].replace("Z", "+00:00"))
    booking = {
        "id": f"b-{secrets.token_hex(6)}",
        "screeningDate": start.date().isoformat(),
        "screeningTime": start.strftime("%H:%M"),
        "movie": {
            "id": movie["id"],
            "title": movie["title"],
            "poster": movie["poster"],
        },
        "theater": {"id": theater["id"], "name": theater["name"]},
        "hall": {"id": hall["id"], "name": hall["name"]},
        "seats": [],
        "qrCode": f"DEMO-QR-{secrets.token_urlsafe(8)}",
    }
    for seat in body.seats:
        sid = str(seat["seatId"])
        try:
            row_s, num_s = sid.rsplit("-", 2)[-2:]
            row, num = int(row_s), int(num_s)
        except (ValueError, IndexError):
            row, num = 1, 1
        booking["seats"].append({"id": sid, "row": row, "number": num})
    store.bookings_by_user.setdefault(user_id, []).insert(0, booking)
    if body.savePaymentMethod:
        methods = store.payment_methods.setdefault(user_id, [])
        if not any(m["last4"] == "4242" for m in methods):
            methods.append(
                {
                    "id": f"pm-{secrets.token_hex(4)}",
                    "bank": "Demo Bank",
                    "brand": "visa",
                    "first6": "424242",
                    "last4": "4242",
                }
            )
    save_state("reserved_seats", "bookings_by_user", "payment_methods")
    url = f"{settings.frontend_url.rstrip('/')}/account/tickets/callback"
    return {"url": url}


@router.get("/payment/methods")
def list_payment_methods(user_id: UserId):
    return store.payment_methods.get(user_id, [])


@router.post("/payment/methods")
def create_payment_method(user_id: UserId):
    mid = f"pm-pending-{secrets.token_hex(4)}"
    store.pending_methods[mid] = user_id
    save_state("pending_methods")
    url = f"{settings.frontend_url.rstrip('/')}/account/payment-methods/callback?payment_method_id={mid}"
    return {"url": url}


@router.post("/payment/methods/verify")
def verify_payment_method(
    user_id: UserId,
    payment_method_id: str | None = Query(None, alias="payment_method_id"),
):
    if not payment_method_id:
        raise HTTPException(status_code=400, detail="payment_method_id required")
    uid = store.pending_methods.pop(payment_method_id, None)
    if uid != user_id:
        raise HTTPException(status_code=400, detail="Unknown payment method")
    methods = store.payment_methods.setdefault(user_id, [])
    new_id = f"pm-{secrets.token_hex(5)}"
    methods.append(
        {
            "id": new_id,
            "bank": "Demo Bank",
            "brand": "mir",
            "first6": "220220",
            "last4": "1234",
        }
    )
    save_state("pending_methods", "payment_methods")
    return {"ok": True}


@router.delete("/payment/methods/{method_id}")
def delete_payment_method(user_id: UserId, method_id: str):
    methods = store.payment_methods.get(user_id, [])
    store.payment_methods[user_id] = [m for m in methods if m["id"] != method_id]
    save_state("payment_methods")
    return {"ok": True}


@router.get("/bookings/@me")
def my_bookings(user_id: UserId):
    return store.bookings_by_user.get(user_id, [])


@router.post("/refunds")
def refunds(user_id: UserId, body: RefundBody):
    books = store.bookings_by_user.get(user_id, [])
    store.bookings_by_user[user_id] = [b for b in books if b["id"] != body.bookingId]
    save_state("bookings_by_user")
    return {"ok": True}
