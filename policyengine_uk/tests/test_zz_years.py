import pytest


def test_years():
    from policyengine_uk import Simulation

    lines = []
    for region in ("SOUTH_EAST", "NORTHERN_IRELAND"):
        for year in range(2005, 2041):
            y = lambda **v: {k: {year: x} for k, x in v.items()}  # noqa: B023, E731
            data = {
                "people": {
                    "a": y(age=40, is_household_head=True),
                    "b": y(age=30),
                    "n": y(age=25),
                    "k": y(age=7),
                },
                "benunits": {
                    "a": {"members": ["a"]},
                    "b": {
                        "members": ["b", "k"],
                        **y(liable_for_share_of_household_rent=True),
                    },
                    "n": {"members": ["n"]},
                },
                "households": {
                    "h": {
                        "members": ["a", "b", "n", "k"],
                        **y(rent=9_000, tenure_type="RENT_PRIVATELY", region=region),
                    }
                },
            }
            out = []
            for v in (
                "LHA_allowed_bedrooms",
                "LHA_category",
                "uc_non_dep_deductions",
                "uc_housing_costs_element",
                "housing_benefit",
                "universal_credit",
            ):
                try:
                    r = Simulation(situation=data).calculate(v, year)
                    out.append(",".join(str(x)[:7] for x in r))
                except Exception as e:  # noqa: BLE001
                    out.append(type(e).__name__)
            lines.append(f"@Y {region[:2]}{year} " + " | ".join(out))
    pytest.fail("\n".join(lines), pytrace=False)
