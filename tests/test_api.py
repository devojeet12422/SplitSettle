import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    with TestClient(app) as test_client:
        yield test_client


def test_full_flow(client):
    created = client.post(
        "/api/groups",
        json={"name": "Goa trip", "members": ["Devojeet", "Aarav", "Priya"]},
    )
    assert created.status_code == 201
    group = created.json()
    devojeet, aarav, priya = [m["id"] for m in group["members"]]

    # Devojeet pays Rs. 900 for dinner, split between all three.
    response = client.post(
        f"/api/groups/{group['id']}/expenses",
        json={
            "payer_id": devojeet,
            "amount_paise": 90000,
            "description": "Dinner",
            "category": "Food",
            "participant_ids": [devojeet, aarav, priya],
        },
    )
    assert response.status_code == 201
    detail = response.json()
    assert detail["total_spent_paise"] == 90000
    assert detail["balances_paise"] == {
        str(devojeet): 60000,
        str(aarav): -30000,
        str(priya): -30000,
    }
    assert len(detail["settlements"]) == 2
    assert all(s["to_name"] == "Devojeet" for s in detail["settlements"])


def test_validation(client):
    # A group needs at least two unique members.
    assert client.post("/api/groups", json={"name": "Solo", "members": ["Only"]}).status_code == 422
    assert client.post(
        "/api/groups", json={"name": "Dup", "members": ["A", "A"]}
    ).status_code == 422
    # Unknown group.
    assert client.get("/api/groups/9999").status_code == 404


def test_expense_must_use_group_members(client):
    group = client.post(
        "/api/groups", json={"name": "Flat", "members": ["A", "B"]}
    ).json()
    response = client.post(
        f"/api/groups/{group['id']}/expenses",
        json={
            "payer_id": 9999,
            "amount_paise": 10000,
            "description": "Groceries",
            "participant_ids": [group["members"][0]["id"]],
        },
    )
    assert response.status_code == 422
