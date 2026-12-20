"""Core money logic for SplitSettle.

All amounts are stored as integer *paise* (1 rupee = 100 paise) so that
splitting never suffers from floating-point rounding errors. A bill of
Rs. 100 split between 3 people is 3334 + 3333 + 3333 paise -- exactly
10000 paise, every time.
"""

from __future__ import annotations


def split_amount(amount_paise: int, participant_ids: list[int]) -> dict[int, int]:
    """Split ``amount_paise`` equally between participants.

    The remainder (at most ``len(participants) - 1`` paise) is distributed
    one paisa at a time to the first participants, so the shares always
    add up to the exact total.

    >>> split_amount(10000, [1, 2, 3])
    {1: 3334, 2: 3333, 3: 3333}
    """
    if amount_paise <= 0:
        raise ValueError("amount must be positive")
    if not participant_ids:
        raise ValueError("at least one participant is required")
    if len(set(participant_ids)) != len(participant_ids):
        raise ValueError("participants must be unique")

    base, remainder = divmod(amount_paise, len(participant_ids))
    return {
        member_id: base + (1 if index < remainder else 0)
        for index, member_id in enumerate(participant_ids)
    }


def compute_balances(
    member_ids: list[int],
    expenses: list[dict],
) -> dict[int, int]:
    """Return each member's net balance in paise.

    Positive  -> the group owes this member money.
    Negative  -> this member owes the group money.
    Zero      -> settled up.

    ``expenses`` items look like::

        {"payer_id": 1, "amount_paise": 90000,
         "shares": {1: 30000, 2: 30000, 3: 30000}}

    The balances always sum to exactly zero.
    """
    balances = {member_id: 0 for member_id in member_ids}
    for expense in expenses:
        payer_id = expense["payer_id"]
        if payer_id not in balances:
            raise ValueError(f"payer {payer_id} is not a group member")
        balances[payer_id] += expense["amount_paise"]
        for member_id, share in expense["shares"].items():
            if member_id not in balances:
                raise ValueError(f"participant {member_id} is not a group member")
            balances[member_id] -= share
    return balances


def simplify_debts(balances: dict[int, int]) -> list[dict]:
    """Turn net balances into a short list of settlement payments.

    Instead of everyone paying everyone else (up to n*(n-1)/2 payments),
    repeatedly match the biggest debtor with the biggest creditor. This
    greedy approach settles a group of n people in at most n-1 payments.

    Returns a list of ``{"from_id", "to_id", "amount_paise"}`` dicts.
    """
    if sum(balances.values()) != 0:
        raise ValueError("balances must sum to zero")

    # Work on copies sorted by amount so the largest debts settle first.
    debtors = sorted(
        ([member_id, -amount] for member_id, amount in balances.items() if amount < 0),
        key=lambda item: item[1],
        reverse=True,
    )
    creditors = sorted(
        ([member_id, amount] for member_id, amount in balances.items() if amount > 0),
        key=lambda item: item[1],
        reverse=True,
    )

    settlements: list[dict] = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        debtor_id, owes = debtors[i]
        creditor_id, is_owed = creditors[j]
        payment = min(owes, is_owed)
        settlements.append(
            {"from_id": debtor_id, "to_id": creditor_id, "amount_paise": payment}
        )
        debtors[i][1] -= payment
        creditors[j][1] -= payment
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return settlements
