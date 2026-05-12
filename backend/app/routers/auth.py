import secrets
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from ..db import save_state
from ..security import create_access_token, decode_access_token
from ..state import store

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"
DEMO_OTP = "000000"


class SendOtpBody(BaseModel):
    identifier: str
    type: Literal["0", "1"]


class VerifyOtpBody(BaseModel):
    identifier: str
    code: str
    type: Literal["phone", "email"]


class TelegramVerifyBody(BaseModel):
    tgAuthResult: str


class TelegramFinalizeBody(BaseModel):
    accessToken: str
    refreshToken: str


def _otp_key(identifier: str, kind: str) -> str:
    return f"{kind}:{identifier.strip().lower()}"


def _find_or_create_user(
    identifier: str, kind: Literal["phone", "email"]
) -> dict[str, Any]:
    id_key = identifier.strip().lower()
    for u in store.users.values():
        if kind == "phone" and u.get("phone", "").replace(" ", "") == id_key.replace(
            " ", ""
        ):
            return u
        if kind == "email" and u.get("email", "").lower() == id_key:
            return u
    uid = f"user-{secrets.token_hex(6)}"
    u = {
        "id": uid,
        "name": "Зритель TeaCinema",
        "email": id_key if kind == "email" else f"{uid}@guest.local",
        "phone": id_key if kind == "phone" else "+79990000001",
        "avatar": None,
    }
    store.users[uid] = u
    store.bookings_by_user.setdefault(uid, [])
    store.payment_methods.setdefault(uid, [])
    save_state("users", "bookings_by_user", "payment_methods")
    return u


def _set_refresh(response: Response, user_id: str) -> None:
    for tok, uid in list(store.refresh_by_token.items()):
        if uid == user_id:
            del store.refresh_by_token[tok]
    rt = secrets.token_urlsafe(48)
    store.refresh_by_token[rt] = user_id
    save_state("refresh_by_token")
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=rt,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,
        path="/",
    )


def _clear_refresh(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/")


@router.post("/otp/send")
def send_otp(body: SendOtpBody):
    kind = "phone" if body.type == "0" else "email"
    store.otp_codes[_otp_key(body.identifier, kind)] = DEMO_OTP
    return {"ok": True}


@router.post("/otp/verify")
def verify_otp(body: VerifyOtpBody, response: Response):
    key = _otp_key(body.identifier, body.type)
    expected = store.otp_codes.get(key)
    if not expected or body.code != expected:
        raise HTTPException(status_code=400, detail="Invalid code")
    user = _find_or_create_user(body.identifier, body.type)
    _set_refresh(response, user["id"])
    return {"accessToken": create_access_token(user["id"])}


@router.post("/refresh")
def refresh_session(request: Request, response: Response):
    rt = request.cookies.get(REFRESH_COOKIE)
    if not rt:
        raise HTTPException(status_code=401, detail="No refresh session")
    user_id = store.refresh_by_token.get(rt)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid refresh session")
    _set_refresh(response, user_id)
    return {"accessToken": create_access_token(user_id)}


@router.post("/logout")
def logout(request: Request, response: Response):
    rt = request.cookies.get(REFRESH_COOKIE)
    if rt and rt in store.refresh_by_token:
        del store.refresh_by_token[rt]
        save_state("refresh_by_token")
    _clear_refresh(response)
    return {"ok": True}


@router.get("/telegram")
def telegram_init():
    return {"url": "https://t.me/demo_tea_cinema_bot?start=demo"}


@router.post("/telegram/verify")
def telegram_verify(body: TelegramVerifyBody, response: Response):
    if not body.tgAuthResult.strip():
        raise HTTPException(status_code=400, detail="Empty tgAuthResult")
    user = _find_or_create_user("+79998887766", "phone")
    user["name"] = "Telegram зритель"
    save_state("users")
    _set_refresh(response, user["id"])
    return {"accessToken": create_access_token(user["id"])}


@router.post("/telegram/finalize")
def telegram_finalize(body: TelegramFinalizeBody, response: Response):
    uid = decode_access_token(body.accessToken)
    if not uid or uid not in store.users:
        raise HTTPException(status_code=401, detail="Invalid access token")
    _ = body.refreshToken
    _set_refresh(response, uid)
    return {"accessToken": create_access_token(uid)}
