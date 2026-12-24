"""The savings and dividend deductions depend only on the values
policyengine-core holds.

After a caller deletes a value the deductions read, and the deductions too,
recalculating them gives what a branch holding the same values gives. A
branch copies the simulation's stored values but nothing a population keeps
besides them, such as a cache of the allocation's inputs or its share, which
could still hold the earlier result. The cases come from the independent
review of PolicyEngine/policyengine-uk#1963 at e75fe0e693, which found both
broken by such a cache.
"""

import numpy as np
from policyengine_core.periods import period

from policyengine_uk import Simulation

YEAR = 2026
DEDUCTIONS = [
    "received_allowances_savings_income",
    "received_allowances_dividend_income",
]


def couple(gift_aid=None):
    # With an 800 gift the basic rate limit is 38,700, and income after the
    # 12,570 allowance is 39,200: the limit plus the 500 savings allowance. The
    # recipient wins the Marriage Allowance by setting 2,500 against dividends,
    # which leaves 500 at the dividend nil rate: 38,200 x 20% - 252 = 7,388. The
    # whole allowance against pay costs 7,533.75 and does not win it.
    recipient = {
        "age": {YEAR: 45},
        "employment_income": {YEAR: 39_770},
        "savings_interest_income": {YEAR: 9_000},
        "dividend_income": {YEAR: 3_000},
        "makes_marriage_allowance_election": {YEAR: False},
    }
    if gift_aid is not None:
        recipient["gift_aid"] = {YEAR: gift_aid}
    return Simulation(
        situation={
            "people": {
                "recipient": recipient,
                "partner": {
                    "age": {YEAR: 45},
                    "makes_marriage_allowance_election": {YEAR: True},
                },
            },
            "benunits": {
                "couple": {
                    "members": ["recipient", "partner"],
                    "is_married": {YEAR: True},
                }
            },
            "households": {
                "home": {
                    "members": ["recipient", "partner"],
                    "region": {YEAR: "LONDON"},
                }
            },
        }
    )


def deductions(simulation):
    return [simulation.calculate(name, YEAR).tolist() for name in DEDUCTIONS]


def test_deleting_gift_aid_and_the_deductions_recalculates_them():
    simulation = couple(gift_aid=800)
    first = deductions(simulation)
    assert first == [[0, 0], [2_500, 0]]
    simulation.delete_arrays("gift_aid", period(YEAR))
    for name in DEDUCTIONS:
        simulation.delete_arrays(name, period(YEAR))
    # policyengine-core keeps what it calculated from gift aid (gift aid
    # grossed up, say), so the reference is a branch holding the same values,
    # not a fresh simulation. The branch is made before the simulation
    # recalculates, so it holds no deduction either.
    branch = simulation.get_branch("reference")
    try:
        reference = deductions(branch)
    finally:
        del simulation.branches["reference"]
    assert deductions(simulation) == reference
    # Deleting gift aid changes the deductions here, so a kept result shows.
    assert reference != first


def single(allowances):
    return Simulation(
        situation={
            "people": {
                "you": {
                    "age": {YEAR: 45},
                    "employment_income": {YEAR: 4_000},
                    "savings_interest_income": {YEAR: 6_000},
                    "dividend_income": {YEAR: 11_000},
                    "net_income": {YEAR: 21_000},
                    "allowances": {YEAR: allowances},
                }
            }
        }
    )


def test_a_changed_input_and_a_deleted_deduction_give_a_fresh_result():
    simulation = single(12_570)
    before = deductions(simulation)
    # The allowances change through a copy stored again, as model code must
    # change them: a write into the stored array changes it behind
    # policyengine-core's back (code_health/test_cached_arrays_not_written_in_place.py).
    allowances = np.array(simulation.get_array("allowances", period(YEAR)))
    allowances[0] = 20_000
    simulation.set_input("allowances", period(YEAR), allowances)
    for name in DEDUCTIONS:
        simulation.delete_arrays(name, period(YEAR))
    # The reference is a branch holding the same values, made before the
    # simulation recalculates, as in the test above.
    branch = simulation.get_branch("reference")
    try:
        after = deductions(branch)
    finally:
        del simulation.branches["reference"]
    assert deductions(simulation) == after
    # The deductions differ at the two allowances, so a kept result shows.
    assert before != after
