"""Integration tests for matchup endpoints."""
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import create_access_token, hash_password
from app.models import Show, User, UserShow

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _make_show(db: AsyncSession, tmdb_id: int, title: str) -> Show:
    """Insert a minimal Show row and return it."""
    show = Show(id=tmdb_id, title=title)
    db.add(show)
    await db.commit()
    await db.refresh(show)
    return show


async def _add_show_to_user(db: AsyncSession, user_id: int, show_id: int) -> UserShow:
    """Add a show to a user's list and return the UserShow row."""
    us = UserShow(user_id=user_id, show_id=show_id)
    db.add(us)
    await db.commit()
    await db.refresh(us)
    return us


async def _make_user_with_token(db: AsyncSession, suffix: str = "") -> tuple[User, str]:
    """Create a user and return (user, token)."""
    user = User(
        email=f"matchup{suffix}@example.com",
        username=f"matchupuser{suffix}",
        password_hash=hash_password("testpass123"),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user, create_access_token(user.id)


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# GET /matchup
# ---------------------------------------------------------------------------


async def test_matchup_less_than_two_shows(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """GET /matchup returns 422 when user has < 2 active shows."""
    user, token = test_user
    response = await client.get("/matchup", headers=_auth(token))
    assert response.status_code == 422
    assert "2 shows" in response.json()["detail"]


async def test_matchup_one_show(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """GET /matchup with exactly 1 show still returns 422."""
    user, token = test_user
    show = await _make_show(db, 1001, "Show A")
    await _add_show_to_user(db, user.id, show.id)
    response = await client.get("/matchup", headers=_auth(token))
    assert response.status_code == 422


async def test_matchup_two_shows(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """GET /matchup with 2 shows returns both in a MatchupOut."""
    user, token = test_user
    show_a = await _make_show(db, 2001, "Breaking Bad")
    show_b = await _make_show(db, 2002, "The Wire")
    await _add_show_to_user(db, user.id, show_a.id)
    await _add_show_to_user(db, user.id, show_b.id)

    response = await client.get("/matchup", headers=_auth(token))
    assert response.status_code == 200
    data = response.json()
    assert "show_a" in data
    assert "show_b" in data
    assert data["show_a"]["id"] != data["show_b"]["id"]


# ---------------------------------------------------------------------------
# POST /matchup/choose
# ---------------------------------------------------------------------------


async def test_choose_happy_path(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """POST /matchup/choose updates ELOs and returns winner/loser."""
    user, token = test_user
    show_a = await _make_show(db, 3001, "Sopranos")
    show_b = await _make_show(db, 3002, "Mad Men")
    await _add_show_to_user(db, user.id, show_a.id)
    await _add_show_to_user(db, user.id, show_b.id)

    response = await client.post(
        "/matchup/choose",
        json={"winner_show_id": show_a.id, "loser_show_id": show_b.id},
        headers=_auth(token),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["winner"]["elo_score"] > 1500.0
    assert data["loser"]["elo_score"] < 1500.0
    assert data["winner"]["comparison_count"] == 1
    assert data["loser"]["comparison_count"] == 1


async def test_choose_show_not_in_list(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """POST /matchup/choose with a show not in user's list returns 403."""
    user, token = test_user
    show_a = await _make_show(db, 4001, "Seinfeld")
    show_b = await _make_show(db, 4002, "Frasier")
    await _add_show_to_user(db, user.id, show_a.id)
    # show_b is NOT in user's list

    response = await client.post(
        "/matchup/choose",
        json={"winner_show_id": show_a.id, "loser_show_id": show_b.id},
        headers=_auth(token),
    )
    assert response.status_code == 403


async def test_choose_show_belongs_to_other_user(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """POST /matchup/choose with a show belonging to a different user returns 403."""
    user, token = test_user
    other_user, _ = await _make_user_with_token(db, suffix="_other")

    show_a = await _make_show(db, 5001, "Curb")
    show_b = await _make_show(db, 5002, "Arrested Development")
    await _add_show_to_user(db, user.id, show_a.id)
    await _add_show_to_user(db, other_user.id, show_b.id)  # belongs to other user

    response = await client.post(
        "/matchup/choose",
        json={"winner_show_id": show_a.id, "loser_show_id": show_b.id},
        headers=_auth(token),
    )
    assert response.status_code == 403


async def test_choose_same_show_twice(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """POST /matchup/choose with same winner and loser returns 400."""
    user, token = test_user
    show = await _make_show(db, 6001, "Succession")
    await _add_show_to_user(db, user.id, show.id)

    response = await client.post(
        "/matchup/choose",
        json={"winner_show_id": show.id, "loser_show_id": show.id},
        headers=_auth(token),
    )
    assert response.status_code == 400


async def test_choose_can_be_called_again_after_first_choice(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """Calling POST /matchup/choose a second time for the same pair still works."""
    user, token = test_user
    show_a = await _make_show(db, 7001, "Better Call Saul")
    show_b = await _make_show(db, 7002, "Ozark")
    await _add_show_to_user(db, user.id, show_a.id)
    await _add_show_to_user(db, user.id, show_b.id)

    r1 = await client.post(
        "/matchup/choose",
        json={"winner_show_id": show_a.id, "loser_show_id": show_b.id},
        headers=_auth(token),
    )
    assert r1.status_code == 200

    # Second call should also succeed (idempotent behaviour — multiple comparisons allowed)
    r2 = await client.post(
        "/matchup/choose",
        json={"winner_show_id": show_a.id, "loser_show_id": show_b.id},
        headers=_auth(token),
    )
    assert r2.status_code == 200
    # ELO should have moved further
    assert r2.json()["winner"]["elo_score"] > r1.json()["winner"]["elo_score"]


async def test_matchup_after_all_pairs_compared(
    client: AsyncClient,
    db: AsyncSession,
    test_user: tuple[User, str],
) -> None:
    """GET /matchup still returns a pair after all pairs have been compared once."""
    user, token = test_user
    show_a = await _make_show(db, 8001, "Game of Thrones")
    show_b = await _make_show(db, 8002, "House of the Dragon")
    await _add_show_to_user(db, user.id, show_a.id)
    await _add_show_to_user(db, user.id, show_b.id)

    # Compare the only pair
    r = await client.post(
        "/matchup/choose",
        json={"winner_show_id": show_a.id, "loser_show_id": show_b.id},
        headers=_auth(token),
    )
    assert r.status_code == 200

    # Should still get a matchup (closest-ELO fallback)
    response = await client.get("/matchup", headers=_auth(token))
    assert response.status_code == 200
    data = response.json()
    assert "show_a" in data
    assert "show_b" in data
