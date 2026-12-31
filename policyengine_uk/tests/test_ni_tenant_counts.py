"""NI Schedule 4 paragraph 34(4) divides £12,000 by tenants times listed people."""

import pytest

from policyengine_uk import Simulation


def shared_home(sizes, shares, names, claim, child=None):
    year = 2026
    people, families = {}, {}
    for i, size in enumerate(sizes):
        members = []
        for j in range(size + (child == i)):
            name = f"p{i}_{j}"
            members.append(name)
            age = ([35, 34], [32, 30], [29, 28])[i][j] if j < size else 6
            if shares[0] is None:
                age = ([40, 39], [35, 33], [30])[i][j]
            people[name] = {
                "age": {year: age},
                "is_household_head": {year: i == j == 0},
            }
            # None leaves the defaults intact. Zero records a false liability.
            if names is not None and (
                j < names[i]
                or (not any(names) and (j == size or (child is None and i == j == 0)))
            ):
                people[name]["is_liable_for_household_rent"] = {year: j < names[i]}
        family = families[f"f{i}"] = {
            "members": members,
            "would_claim_uc": {year: i == claim},
            "would_claim_uc_at_legacy_closure": {year: i == claim},
        }
        if shares[i] is not None:
            family["share_of_household_rent"] = {year: shares[i]}
    return {
        "people": people,
        "benunits": families,
        "households": {
            "home": {
                "members": list(people),
                "country": {year: "NORTHERN_IRELAND"},
                "tenure_type": {year: "RENT_FROM_COUNCIL"},
                "rent": {year: 12_000},
            }
        },
    }


@pytest.mark.parametrize(
    "sizes, shares, names, claim, child, expected",
    [
        ("12", (0.333, 0.667), None, 1, None, 8_000.0000),
        ("12", (0.33, 0.67), None, 1, None, 8_000.0000),
        ("12", (None, 2 / 3), None, 1, None, 8_000.0000),
        ("121", (None, 0.5, 0.25), None, 1, None, 6_000.0000),
        ("121", (0.25, 0.5, 0.25), (0, 0, 1), 1, None, 6_000.0000),
        # F1–F9. Two listed adults, plus a listed child where present.
        ("222", (0.2, 0.4, 0.4), None, 1, None, 4_800.0000),
        ("22", (1 / 3, 2 / 3), (0, 0), 1, 0, 8_000.0000),
        ("222", (0.5, 0.25, 0.25), (0, 0, 0), 1, None, 6_000.0000),
        ("222", (0.2, 0.4, 0.4), (0, 0, 0), 1, None, 4_800.0000),
        ("222", (0.2, 0.4, 0.4), (0, 0, 0), 1, 1, 7_200.0000),
        ("222", (1 / 3,) * 3, (2, 1, 0), 0, 0, 6_000.0000),
        ("222", (1 / 3,) * 3, (2, 1, 0), 1, None, 4_000.0000),
        ("222", (0.2, 0.4, 0.4), (1, 1, 0), 0, None, 4_800.0000),
        ("222", (0.2, 0.4, 0.4), (1, 1, 0), 1, None, 4_800.0000),
        ("222", (0.2, 0.4, 0.4), (1, 1, 0), 0, 0, 7_200.0000),
        ("222", (0.2, 0.4, 0.4), (1, 1, 0), 1, 1, 7_200.0000),
        ("22", (1 / 3, 2 / 3), None, 0, 0, 12_000.0000),
        ("222", (0.5, 0.25, 0.25), None, 1, None, 6_000.0000),
        ("222", (0.2, 0.4, 0.4), None, 1, 1, 7_200.0000),
        ("222", (0.4, 0.4, 0.2), None, 1, 1, 7_200.0000),
        # Ambiguous totals (3 or 6, or 2 or 4) keep main's bill test.
        ("222", (0.33,) * 3, None, 1, None, 4_000.0000),
        ("22", (None, 0.5), None, 1, None, 6_000.0000),
        ("22", (0.5, 0.5), None, 0, 0, 6_000.0000),
        ("22", (0.5, 0.5), (0, 0), 1, None, 6_000.0000),
        ("22", (0.5, 0.5), (0, 0), 0, None, 0.0000),
        ("222", (1 / 3,) * 3, (1, 0, 0), 0, 0, 2_400.0000),
        # Entered tenants settle the count. Over the bill, keep shares.
        ("22", (0.5, 0.5), (1, 1), 0, 0, 6_000.0000),
        ("222", (0.2, 0.4, 0.4), (1, 2, 2), 0, None, 4_800.0000),
        ("222", (0.5, 0.25, 0.25), (2, 1, 1), 1, 1, 9_000.0000),
        ("222", (1 / 3,) * 3, (2, 2, 2), 0, 0, 6_000.0000),
        ("22", (1 / 3, 2 / 3), None, 1, 0, 8_000.0000),
        # An explicit zero holds no remainder. Only two singles pay,
        # so the listed child brings the claimant up to the full bill.
        ("111", (0, 0.5, 0.5), None, 1, 1, 12_000.0000),
        # Only the last tenant is named. An omitted quarter gives 2/4.
        # With an entered zero no total fits, so retain the original 2/3.
        ("121", (None, 0.5, 0.25), (0, 0, 1), 1, None, 6_000.0000),
        ("121", (0, 0.5, 0.25), (0, 0, 1), 1, None, 8_000.0000),
    ],
)
def test_shared_tenant_counts(sizes, shares, names, claim, child, expected):
    situation = shared_home(list(map(int, sizes)), shares, names, claim, child)
    sim = Simulation(situation=situation)
    assert sim.calculate("uc_eligible_rent", 2026)[claim] == pytest.approx(
        expected, abs=0.001
    )


def test_later_zero_replaces_omitted_rent_share():
    situation = shared_home([1, 2, 1], (None, 0.5, 0.25), (0, 0, 1), 1)
    sim = Simulation(situation=situation)
    # The omitted quarter gives four tenants and two listed people.
    assert sim.calculate("uc_eligible_rent", 2026)[1] == pytest.approx(
        6_000.0000, abs=0.001
    )
    sim.set_input("share_of_household_rent", 2026, [0, 0.5, 0.25])
    # No total fits the explicit zero. Keep the original £12,000 × 2 / 3.
    assert sim.calculate("uc_eligible_rent", 2026)[1] == pytest.approx(
        8_000.0000, abs=0.001
    )
