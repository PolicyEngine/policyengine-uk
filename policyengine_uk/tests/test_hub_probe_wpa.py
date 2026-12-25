from policyengine_uk import Simulation


def test_probe():
    out = []
    for wpa in (0, -100, 100):
        for country, region in (("ENGLAND", "LONDON"), ("SCOTLAND", "SCOTLAND")):
            for hours in (0, 35):
                s = Simulation(
                    situation={
                        "people": {
                            "a": {
                                "age": {2024: 35},
                                "care_hours": {2024: hours},
                                "widowed_parents_allowance_reported": {2024: wpa},
                            }
                        },
                        "benunits": {"b": {"members": ["a"]}},
                        "households": {"h": {"members": ["a"], "region": {2024: region}}},
                    }
                )
                r = [
                    round(float(s.calculate(v, 2024).sum()), 2)
                    for v in (
                        "carers_allowance_pre_overlap",
                        "carers_allowance",
                        "carer_support_payment",
                        "household_net_income",
                    )
                ]
                out.append(f"{country} hours {hours} wpa {wpa}: {r}")
    assert False, "\n" + "\n".join(out)
