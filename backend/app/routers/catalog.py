import random
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from ..state import (
    screening_public,
    screening_response,
    store,
)

router = APIRouter(tags=["catalog"])


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _movie_list_item(m: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": m["id"],
        "title": m["title"],
        "slug": m["slug"],
        "poster": m["poster"],
        "banner": m["banner"],
        "ratingAge": m.get("ratingAge"),
        "trailer": m.get("trailer"),
        "releaseDate": m["releaseDate"],
    }


@router.get("/movies")
def list_movies(
    category: str | None = None,
    random_flag: bool = Query(False, alias="random"),
    limit: int | None = None,
):
    today = datetime.now(timezone.utc).date()
    cat = category or "now"
    out: list[dict[str, Any]] = []
    for m in store.movies:
        rd = date.fromisoformat(m["releaseDate"])
        cols: list[str] = m.get("collections") or []
        if cat == "now":
            if rd <= today and "now" in cols:
                out.append(m)
        elif cat == "soon":
            if rd > today or "soon" in cols:
                out.append(m)
        elif cat in ("racing", "classic"):
            if cat in cols:
                out.append(m)
        else:
            out.append(m)
    if not out:
        out = list(store.movies)
    if random_flag:
        random.shuffle(out)
    if limit is not None:
        out = out[: max(0, limit)]
    return [_movie_list_item(m) for m in out]


@router.get("/movies/popular")
def popular_movies():
    items = [
        _movie_list_item(m)
        for m in store.movies
        if "now" in (m.get("collections") or [])
    ]
    random.shuffle(items)
    return items[:4]


@router.get("/movies/{slug}")
def movie_by_slug(slug: str):
    for m in store.movies:
        if m["slug"] == slug:
            return {**_movie_list_item(m), "description": m.get("description", "")}
    raise HTTPException(status_code=404, detail="Movie not found")


@router.get("/categories")
def categories():
    return store.categories


@router.get("/theaters")
def theaters():
    return store.theaters


@router.get("/screenings")
def screenings_by_date(
    theaterId: str | None = None,
    date: str | None = None,
):
    d = _parse_date(date) or datetime.now(timezone.utc).date()
    out = []
    for s in store.screenings:
        st = datetime.fromisoformat(s["startAt"].replace("Z", "+00:00")).date()
        if st != d:
            continue
        if theaterId and s["theaterId"] != theaterId:
            continue
        out.append(screening_public(s))
    out.sort(key=lambda x: x["startAt"])
    return out


@router.get("/screenings/{screening_id}")
def screening_by_id(screening_id: str):
    for s in store.screenings:
        if s["id"] == screening_id:
            return {"screening": screening_response(s)}
    raise HTTPException(status_code=404, detail="Screening not found")


@router.get("/screenings/movie/{movie_id}")
def screenings_by_movie(movie_id: str):
    out = [screening_response(s) for s in store.screenings if s["movieId"] == movie_id]
    out.sort(key=lambda x: x["startAt"])
    return out


def _generate_seats(hall_id: str, screening_id: str) -> list[dict[str, Any]]:
    scr = next((s for s in store.screenings if s["id"] == screening_id), None)
    if not scr:
        return []
    prices = [st["price"] for st in scr["seatTypes"]]
    base = min(prices)
    vip = max(prices)
    reserved = store.reserved_seats.get(screening_id, set())
    seats: list[dict[str, Any]] = []
    for row in range(1, 9):
        for num in range(1, 13):
            sid = f"seat-{hall_id}-{row}-{num}"
            seat_type: str = "chair"
            price = vip if row >= 7 else base
            if row == 4 and num in (6, 7):
                seat_type = "sofa2"
                price = int((base + vip) / 2) * 2
            if row == 5 and num in (5, 6, 7):
                seat_type = "sofa3"
                price = vip * 3
            status = "reserved" if sid in reserved else "available"
            seats.append(
                {
                    "id": sid,
                    "row": row,
                    "number": num,
                    "label": f"{row}-{num}",
                    "type": seat_type,
                    "status": status,
                    "price": price,
                }
            )
    return seats


@router.get("/seats/hall/{hall_id}/{screening_id}")
def seats_for_hall(hall_id: str, screening_id: str):
    scr = next((s for s in store.screenings if s["id"] == screening_id), None)
    if not scr or scr["hallId"] != hall_id:
        raise HTTPException(status_code=404, detail="Screening not found for hall")
    return {"seats": _generate_seats(hall_id, screening_id)}
