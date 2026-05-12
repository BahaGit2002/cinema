from datetime import datetime, timedelta, timezone

import jwt

from .config import settings

ALGORITHM = "HS256"
ACCESS_TTL_HOURS = 24


def create_access_token(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TTL_HOURS)
    return jwt.encode(
        {"sub": user_id, "exp": exp},
        settings.jwt_secret,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        return str(sub) if sub else None
    except jwt.PyJWTError:
        return None
