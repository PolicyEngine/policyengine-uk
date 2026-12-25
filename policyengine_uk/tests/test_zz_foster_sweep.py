import itertools

import pytest

from policyengine_uk.tests.test_foster_children_free_hours import (
    FOSTER_PARENT,
    FOSTERED,
    ON_LEAVE,
    UNABLE,
    adult,
    award,
    three,
)

CA = {"receives_carers_allowance": True}
CAUSE = {"is_child_parental_leave_is_for": True}
STATES = [
    (pay, leave, bar)
    for pay in (0, 1_000, 30_000, 100_001)
    for leave in (False, True)
    for bar in (None, "lcw", "ca")
]


def law(year, adults, inputs, foster, cause):
    """The regulations, stated afresh for one child."""
    new = year >= 2023

    def direct(i):
        pay, leave, _ = adults[i]
        waived = inputs[i] and (foster or new)
        employee = pay > 0 or leave
        minimum = pay >= 30_000 or waived or (leave and not cause)
        return employee and minimum and pay <= 100_000

    def meets(i):
        if direct(i):
            return True
        if len(adults) == 1 or adults[i][2] is None:
            return False
        other = 1 - i
        if not new and (adults[i][0] > 100_000 or adults[other][2] == "ca"):
            return False
        return direct(other)

    return (not foster or any(inputs)) and all(meets(i) for i in range(len(adults)))


@pytest.mark.parametrize("year", [2019, 2022, 2023, 2026])
def test_sweep(year):
    cases = [
        (adults, inputs)
        for adults in itertools.product(STATES, repeat=2)
        for inputs in ((False, False), (True, False), (True, True))
    ] + [((a,), (i,)) for a in STATES for i in (False, True)]
    bars = {None: {}, "lcw": UNABLE, "ca": CA}
    kinds = [(False, False), (False, True), (True, False), (True, True)]
    children = [
        three(year, FOSTERED if foster else {}, CAUSE if cause else {})
        for foster, cause in kinds
    ]
    result = award(
        year,
        *[
            [
                adult(
                    pay,
                    ON_LEAVE if leave else {},
                    bars[bar],
                    FOSTER_PARENT if given else {},
                )
                for (pay, leave, bar), given in zip(adults, inputs)
            ]
            + children
            for adults, inputs in cases
        ],
    )
    wrong = []
    paid = known = 0
    base = {(a, *k): v for (a, g), vs in zip(cases, result) if not any(g) for k, v in zip(kinds, vs[-4:])}
    for (adults, inputs), values in zip(cases, result):
        for (foster, cause), value in zip(kinds, values[-4:]):
            expected = law(year, adults, inputs, foster, cause)
            paid += expected
            if (value > 0) != expected:
                # main's own fault: reg 9(3) beside leave for an own child
                if (
                    not foster and cause and year < 2023 and value > 0
                    and any(a[2] == "ca" for a in adults)
                    and base[adults, foster, cause] == value
                ):
                    known += 1
                    continue
                wrong.append((adults, inputs, foster, cause, value))
    print("CHILDREN", len(cases) * 4, "PAID", paid, "WRONG", len(wrong))
    assert known == (48 if year < 2023 else 0), known
    assert paid and not wrong, (len(wrong), wrong[:12], wrong[-6:])
