from typing import Annotated

from fastapi import Depends, Header, HTTPException

from .security import decode_access_token


async def get_current_user_id(
    authorization: str | None = Header(None, alias="Authorization"),
) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = authorization.removeprefix("Bearer ").strip()
    uid = decode_access_token(token)
    if not uid:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return uid


UserId = Annotated[str, Depends(get_current_user_id)]
