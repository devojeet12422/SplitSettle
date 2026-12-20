"""SplitSettle API -- smart group expense splitting.

Run with:  uvicorn app.main:app --reload
Then open http://127.0.0.1:8000
"""

from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import db
from .logic import compute_balances, simplify_debts, split_amount

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="SplitSettle",
    description="Split group expenses and settle up in the fewest payments.",
    version="1.0.0",
    lifespan=lifespan,
)


# --------------------------------------------------------------------------
# Request models
# --------------------------------------------------------------------------

class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    members: list[str] = Field(min_length=2)


class MemberCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class ExpenseCreate(BaseModel):
    payer_id: int
    amount_paise: int = Field(gt=0)
    description: str = Field(min_length=1, max_length=120)
    category: str = Field(default="General", max_length=40)
    participant_ids: list[int] = Field(min_length=1)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _group_or_404(conn, group_id: int):
    group = conn.execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()
    if group is None:
        raise HTTPException(status_code=404, detail="group not found")
    return group


def _members(conn, group_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT id, name FROM members WHERE group_id = ? ORDER BY id", (group_id,)
    ).fetchall()
    return [dict(row) for row in rows]


def _expenses(conn, group_id: int) -> list[dict]:
    expenses = []
    rows = conn.execute(
        "SELECT * FROM expenses WHERE group_id = ? ORDER BY id DESC", (group_id,)
    ).fetchall()
    for row in rows:
        shares = conn.execute(
            "SELECT member_id, share_paise FROM expense_participants "
            "WHERE expense_id = ?",
            (row["id"],),
        ).fetchall()
        expenses.append(
            {
                "id": row["id"],
                "payer_id": row["payer_id"],
                "amount_paise": row["amount_paise"],
                "description": row["description"],
                "category": row["category"],
                "created_at": row["created_at"],
                "shares": {s["member_id"]: s["share_paise"] for s in shares},
            }
        )
    return expenses


def _group_detail(conn, group_id: int) -> dict:
    group = _group_or_404(conn, group_id)
    members = _members(conn, group_id)
    expenses = _expenses(conn, group_id)
    balances = compute_balances([m["id"] for m in members], expenses)
    names = {m["id"]: m["name"] for m in members}
    settlements = [
        {**s, "from_name": names[s["from_id"]], "to_name": names[s["to_id"]]}
        for s in simplify_debts(balances)
    ]
    return {
        "id": group["id"],
        "name": group["name"],
        "members": members,
        "expenses": expenses,
        "balances_paise": balances,
        "settlements": settlements,
        "total_spent_paise": sum(e["amount_paise"] for e in expenses),
    }


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "SplitSettle"}


@app.post("/api/groups", status_code=201)
def create_group(payload: GroupCreate):
    names = [name.strip() for name in payload.members if name.strip()]
    if len(names) < 2:
        raise HTTPException(status_code=422, detail="a group needs at least 2 members")
    if len(set(names)) != len(names):
        raise HTTPException(status_code=422, detail="member names must be unique")
    with db.connect() as conn:
        cursor = conn.execute("INSERT INTO groups (name) VALUES (?)", (payload.name.strip(),))
        group_id = cursor.lastrowid
        conn.executemany(
            "INSERT INTO members (group_id, name) VALUES (?, ?)",
            [(group_id, name) for name in names],
        )
        return _group_detail(conn, group_id)


@app.get("/api/groups")
def list_groups():
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT g.id, g.name, COUNT(DISTINCT m.id) AS member_count, "
            "COALESCE(SUM(e.amount_paise), 0) AS total_spent_paise "
            "FROM groups g "
            "LEFT JOIN members m ON m.group_id = g.id "
            "LEFT JOIN expenses e ON e.group_id = g.id "
            "GROUP BY g.id ORDER BY g.id DESC"
        ).fetchall()
        return [dict(row) for row in rows]


@app.get("/api/groups/{group_id}")
def get_group(group_id: int):
    with db.connect() as conn:
        return _group_detail(conn, group_id)


@app.post("/api/groups/{group_id}/members", status_code=201)
def add_member(group_id: int, payload: MemberCreate):
    with db.connect() as conn:
        _group_or_404(conn, group_id)
        try:
            conn.execute(
                "INSERT INTO members (group_id, name) VALUES (?, ?)",
                (group_id, payload.name.strip()),
            )
        except Exception:
            raise HTTPException(status_code=422, detail="member already exists in this group")
        return _group_detail(conn, group_id)


@app.post("/api/groups/{group_id}/expenses", status_code=201)
def add_expense(group_id: int, payload: ExpenseCreate):
    with db.connect() as conn:
        _group_or_404(conn, group_id)
        member_ids = {m["id"] for m in _members(conn, group_id)}
        if payload.payer_id not in member_ids:
            raise HTTPException(status_code=422, detail="payer is not a group member")
        if not set(payload.participant_ids) <= member_ids:
            raise HTTPException(status_code=422, detail="all participants must be group members")
        try:
            shares = split_amount(payload.amount_paise, payload.participant_ids)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        cursor = conn.execute(
            "INSERT INTO expenses (group_id, payer_id, amount_paise, description, category) "
            "VALUES (?, ?, ?, ?, ?)",
            (group_id, payload.payer_id, payload.amount_paise,
             payload.description.strip(), payload.category.strip() or "General"),
        )
        expense_id = cursor.lastrowid
        conn.executemany(
            "INSERT INTO expense_participants (expense_id, member_id, share_paise) "
            "VALUES (?, ?, ?)",
            [(expense_id, member_id, share) for member_id, share in shares.items()],
        )
        return _group_detail(conn, group_id)


@app.delete("/api/expenses/{expense_id}")
def delete_expense(expense_id: int):
    with db.connect() as conn:
        row = conn.execute(
            "SELECT group_id FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="expense not found")
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        return _group_detail(conn, row["group_id"])


@app.get("/api/groups/{group_id}/export.csv", response_class=PlainTextResponse)
def export_csv(group_id: int):
    with db.connect() as conn:
        detail = _group_detail(conn, group_id)
    names = {m["id"]: m["name"] for m in detail["members"]}
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["date", "description", "category", "paid_by", "amount_rupees", "split_between"])
    for expense in reversed(detail["expenses"]):
        writer.writerow([
            expense["created_at"],
            expense["description"],
            expense["category"],
            names[expense["payer_id"]],
            f"{expense['amount_paise'] / 100:.2f}",
            "; ".join(names[member_id] for member_id in expense["shares"]),
        ])
    return PlainTextResponse(
        buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="group-{group_id}-expenses.csv"'},
    )
