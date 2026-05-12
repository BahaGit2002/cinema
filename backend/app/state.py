from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _iso(dt: datetime) -> str:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class Store:
    movies: list[dict[str, Any]] = field(default_factory=list)
    categories: list[dict[str, Any]] = field(default_factory=list)
    theaters: list[dict[str, Any]] = field(default_factory=list)
    halls: list[dict[str, Any]] = field(default_factory=list)
    screenings: list[dict[str, Any]] = field(default_factory=list)
    users: dict[str, dict[str, Any]] = field(default_factory=dict)
    otp_codes: dict[str, str] = field(default_factory=dict)
    refresh_by_token: dict[str, str] = field(default_factory=dict)
    bookings_by_user: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    payment_methods: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    pending_methods: dict[str, str] = field(default_factory=dict)
    reserved_seats: dict[str, set[str]] = field(default_factory=dict)
    telegram_tokens: dict[str, str] = field(default_factory=dict)


store = Store()


def _movie(m: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": m["id"],
        "title": m["title"],
        "slug": m["slug"],
        "poster": m["poster"],
        "banner": m["banner"],
        "ratingAge": m.get("ratingAge", "12"),
        "trailer": m.get("trailer"),
        "releaseDate": m["releaseDate"],
        "description": m.get("description", ""),
        "collections": m.get("collections", []),
    }


def seed() -> None:
    today = _today()
    movies_raw = [
        {
            "id": "mv-odyssey",
            "title": "Космическая одиссея",
            "slug": "kosmicheskaya-odisseya",
            "poster": "posters/odyssey.svg",
            "banner": "banners/odyssey.svg",
            "ratingAge": "12",
            "releaseDate": (today - timedelta(days=14)).isoformat(),
            "description": "Демо-фильм для локального запуска: путешествие сквозь звёзды.",
            "collections": ["now"],
        },
        {
            "id": "mv-racers",
            "title": "Гонщики города",
            "slug": "gonshiki-goroda",
            "poster": "posters/racers.svg",
            "banner": "banners/racers.svg",
            "ratingAge": "16",
            "releaseDate": (today - timedelta(days=3)).isoformat(),
            "description": "Ночные гонки и дружба — демо-данные для категории «гонки».",
            "collections": ["now", "racing"],
        },
        {
            "id": "mv-classic",
            "title": "Золотая эра",
            "slug": "zolotaya-era",
            "poster": "posters/classic.svg",
            "banner": "banners/classic.svg",
            "ratingAge": "6",
            "releaseDate": (today + timedelta(days=21)).isoformat(),
            "description": "Ретроспектива классики — скоро в кино.",
            "collections": ["soon", "classic"],
        },
        {
            "id": "mv-comedy",
            "title": "Соседи сверху",
            "slug": "sosedi-sverhu",
            "poster": "posters/comedy.svg",
            "banner": "banners/comedy.svg",
            "ratingAge": "12",
            "releaseDate": (today - timedelta(days=30)).isoformat(),
            "description": "Лёгкая комедия для теста расписания и бронирований.",
            "collections": ["now"],
        },
    ]
    store.movies = [_movie(m) for m in movies_raw]

    store.categories = [
        {
            "id": "cat-racing",
            "title": "Гонки и драйв",
            "slug": "racing",
            "description": "Подборка для любителей скорости",
        },
        {
            "id": "cat-classic",
            "title": "Классика",
            "slug": "classic",
            "description": "Пересмотр легендарного кино",
        },
    ]

    store.theaters = [
        {
            "id": "th-nevsky",
            "name": "TeaCinema Невский",
            "address": "Санкт-Петербург, Невский пр., 28",
        },
        {
            "id": "th-petrograd",
            "name": "TeaCinema Петроградка",
            "address": "Санкт-Петербург, Каменноостровский пр., 42",
        },
    ]

    store.halls = [
        {"id": "hall-a1", "theaterId": "th-nevsky", "name": "Зал 1 — IMAX"},
        {"id": "hall-a2", "theaterId": "th-nevsky", "name": "Зал 2"},
        {"id": "hall-b1", "theaterId": "th-petrograd", "name": "Зал 1"},
    ]

    screenings: list[dict[str, Any]] = []
    times = [10, 13, 16, 19, 22]
    hall_cycle = [
        ("hall-a1", "th-nevsky"),
        ("hall-a2", "th-nevsky"),
        ("hall-b1", "th-petrograd"),
    ]
    idx = 0
    for day_offset in range(8):
        d = today + timedelta(days=day_offset)
        for t_h in times:
            hall_id, th_id = hall_cycle[idx % len(hall_cycle)]
            idx += 1
            m = store.movies[(idx + day_offset) % len(store.movies)]
            start = datetime(d.year, d.month, d.day, t_h, 0, tzinfo=timezone.utc)
            end = start + timedelta(hours=2)
            sid = f"s-{m['slug']}-{d.isoformat()}-{t_h}"
            screenings.append(
                {
                    "id": sid,
                    "movieId": m["id"],
                    "hallId": hall_id,
                    "theaterId": th_id,
                    "startAt": _iso(start),
                    "endAt": _iso(end),
                    "seatTypes": [
                        {"type": "standard", "price": 450},
                        {"type": "vip", "price": 750},
                    ],
                }
            )
    store.screenings = screenings


def screening_public(s: dict[str, Any]) -> dict[str, Any]:
    movie = next(m for m in store.movies if m["id"] == s["movieId"])
    hall = next(h for h in store.halls if h["id"] == s["hallId"])
    theater = next(t for t in store.theaters if t["id"] == s["theaterId"])
    return {
        "id": s["id"],
        "startAt": s["startAt"],
        "endAt": s["endAt"],
        "hallId": s["hallId"],
        "theater": {
            "id": theater["id"],
            "name": theater["name"],
            "address": theater["address"],
        },
        "hall": {"id": hall["id"], "name": hall["name"]},
        "movie": {
            "id": movie["id"],
            "title": movie["title"],
            "slug": movie["slug"],
            "banner": movie["banner"],
        },
        "seatTypes": s["seatTypes"],
    }


def screening_response(s: dict[str, Any]) -> dict[str, Any]:
    return screening_public(s)


def user_by_id(uid: str) -> dict[str, Any] | None:
    return store.users.get(uid)
