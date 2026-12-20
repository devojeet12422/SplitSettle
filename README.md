# 💸 SplitSettle — Smart Group Expense Splitter

**Who owes whom? SplitSettle figures it out — in the fewest possible payments.**

Every hostel trip, flat-share and group dinner ends the same way: one person paid for the hotel, another for food, a third for the cab… and then comes the messy mental maths, the screenshots, and the awkward *"bhai, paise bhej de"* reminders.

SplitSettle fixes that. Create a group, add expenses as they happen, and it continuously shows each person's balance plus a **simplified settle-up list** — so a group of 6 friends settles in at most 5 payments instead of up to 15.

▶️ **Live demo:** [devojeet12422.github.io/splitsettle.html](https://devojeet12422.github.io/splitsettle.html) — try adding an expense and watch the settle-up list update.

Built by [Devojeet Dey](https://github.com/devojeet12422) · [Portfolio](https://devojeet12422.github.io/)

---

## ✨ Features

- 👥 **Groups & members** — trips, flats, hostel rooms, events
- 🧾 **Expenses with categories** — who paid, how much, split between whom
- 🎯 **Exact-to-the-paisa splitting** — money is stored as integer paise, never floats, so ₹100 split 3 ways is 3334 + 3333 + 3333 paise with zero rounding loss
- 🔀 **Debt simplification** — a greedy algorithm matches the biggest debtor with the biggest creditor, settling *n* people in at most *n − 1* payments
- 📊 **Live balances** — see who gets money back and who owes, at a glance
- ⬇️ **CSV export** of a group's full expense history
- 🌐 **Web UI + REST API** — a clean single-page interface on top of a documented FastAPI backend
- ✅ **Tested** — unit tests for the money logic and API tests for the full flow

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic |
| Database | SQLite (standard library) |
| Frontend | HTML, CSS, vanilla JavaScript |
| Tests | pytest, FastAPI TestClient |
| Deployment | Uvicorn, Docker |

## 🏗️ How It Works

```
Add expense ──► Split equally in integer paise (remainder distributed fairly)
                        │
                        ▼
              Net balance per member
              (+ gets money back / − owes money, always sums to 0)
                        │
                        ▼
        Greedy debt simplification: biggest debtor ──► biggest creditor
                        │
                        ▼
              At most n−1 payments to settle everyone
```

**Example:** Devojeet pays ₹4,800 for the hotel, Aarav pays ₹1,600 for scooters, Priya pays ₹900 for dinner (split 3 ways). Instead of everyone paying everyone, SplitSettle says exactly who pays whom — and the list is as short as it can be.

## 🚀 Run It Locally

```bash
git clone https://github.com/devojeet12422/SplitSettle.git
cd SplitSettle
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** and click **“Try a demo group”** to see it in action.
API docs are auto-generated at **http://127.0.0.1:8000/docs**.

### With Docker

```bash
docker build -t splitsettle .
docker run -p 8000:8000 splitsettle
```

## 🔌 API Overview

| Method | Endpoint | What it does |
|---|---|---|
| `POST` | `/api/groups` | Create a group with members |
| `GET` | `/api/groups` | List groups with totals |
| `GET` | `/api/groups/{id}` | Members, expenses, balances & settlements |
| `POST` | `/api/groups/{id}/members` | Add a member |
| `POST` | `/api/groups/{id}/expenses` | Add an expense (amount in paise) |
| `DELETE` | `/api/expenses/{id}` | Delete an expense |
| `GET` | `/api/groups/{id}/export.csv` | Download expense history |

## 🧪 Run the Tests

```bash
pip install pytest httpx
pytest
```

## 📂 Project Structure

```
SplitSettle/
├── app/
│   ├── main.py     # FastAPI routes and validation
│   ├── logic.py    # Splitting, balances, debt simplification (pure functions)
│   └── db.py       # SQLite schema and connections
├── static/
│   └── index.html  # Single-page web UI
├── tests/
│   ├── test_logic.py
│   └── test_api.py
├── Dockerfile
└── requirements.txt
```

## 🔭 Roadmap

- [ ] User accounts and shareable group invite links
- [ ] Unequal splits (percentages / exact amounts per person)
- [ ] Mark settlements as paid, with payment history
- [ ] UPI deep links so a settlement opens your payment app pre-filled
- [ ] Multi-currency support for international trips
- [ ] PostgreSQL + deployment for public use

## 📄 Licence

MIT — see [LICENSE](LICENSE).
