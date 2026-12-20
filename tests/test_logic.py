import pytest

from app.logic import compute_balances, simplify_debts, split_amount


def test_split_is_exact_to_the_paisa():
    shares = split_amount(10000, [1, 2, 3])  # Rs. 100 between 3 people
    assert shares == {1: 3334, 2: 3333, 3: 3333}
    assert sum(shares.values()) == 10000


def test_split_rejects_bad_input():
    with pytest.raises(ValueError):
        split_amount(0, [1, 2])
    with pytest.raises(ValueError):
        split_amount(1000, [])
    with pytest.raises(ValueError):
        split_amount(1000, [1, 1])


def test_balances_sum_to_zero():
    expenses = [
        {"payer_id": 1, "amount_paise": 90000, "shares": {1: 30000, 2: 30000, 3: 30000}},
        {"payer_id": 2, "amount_paise": 30000, "shares": {1: 15000, 2: 15000}},
    ]
    balances = compute_balances([1, 2, 3], expenses)
    assert balances == {1: 45000, 2: -15000, 3: -30000}
    assert sum(balances.values()) == 0


def test_simplify_debts_uses_few_payments():
    # A chain of debts collapses into direct payments.
    balances = {1: 45000, 2: -15000, 3: -30000}
    settlements = simplify_debts(balances)
    assert settlements == [
        {"from_id": 3, "to_id": 1, "amount_paise": 30000},
        {"from_id": 2, "to_id": 1, "amount_paise": 15000},
    ]


def test_simplify_debts_settles_everyone():
    balances = {1: 12000, 2: -5000, 3: -7000, 4: 3000, 5: -3000}
    settlements = simplify_debts(balances)
    assert len(settlements) <= len(balances) - 1
    settled = dict(balances)
    for payment in settlements:
        settled[payment["from_id"]] += payment["amount_paise"]
        settled[payment["to_id"]] -= payment["amount_paise"]
    assert all(amount == 0 for amount in settled.values())


def test_simplify_debts_rejects_unbalanced_input():
    with pytest.raises(ValueError):
        simplify_debts({1: 100, 2: -50})
