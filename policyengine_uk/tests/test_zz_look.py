import time, warnings
import numpy as np
import pytest
from policyengine_uk import Simulation


def home(people, **kw):
    return {
        "people": people,
        "benunits": {f"{n}_f": {"members": [n]} for n in people},
        "households": {f"{n}_h": {"members": [n]} for n in people},
        **kw,
    }


def test_look():
    out = []

    def tell(label, f):
        t = time.time()
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            try:
                r = f()
            except Exception as e:
                r = f"{type(e).__name__}: {str(e)[:150]}"
        said = sorted(
            {str(x.message)[:90] for x in w if "cannot work out" in str(x.message)}
        )
        out.append(f"{label}: {r} [{time.time() - t:.1f}s] {said}")

    for y in (1995, 2003, 2008, 2010, 2011, 2012, 2013, 2014):
        for age in (30, 70):
            p = {
                "age": {y: age},
                "trading_loss": {y: 5000},
                "employment_income": {y: 0, 2026: 40000},
                "self_employment_income": {y: 0},
            }
            tell(
                f"loss {y} age {age}",
                lambda: [
                    float(Simulation(situation=home({"a": p})).calculate(v, 2026)[0])
                    for v in ("loss_relief", "income_tax")
                ],
            )
            q = {
                "age": {y: age},
                "trading_loss": {y: 5000},
                "trading_allowance_deduction": {y: 0},
                "employment_income": {y: 0},
                "self_employment_income": {y: 0},
                "taxable_social_security_income": {y: 0},
            }
            tell(
                f"loss {y} age {age} given",
                lambda: float(
                    Simulation(situation=home({"a": q})).calculate("loss_relief", 2016)[
                        0
                    ]
                ),
            )
            o = {
                "age": {y: age},
                "loss_relief": {y: 7000},
                "self_employment_income": {y: 3000, y + 1: 0},
            }
            tell(
                f"opening {y} age {age}",
                lambda: float(
                    Simulation(situation=home({"a": o})).calculate(
                        "loss_relief", y + 1
                    )[0]
                ),
            )
            tell(
                f"opening {y} age {age} allow0",
                lambda: float(
                    Simulation(
                        situation=home(
                            {"a": {**o, "trading_allowance_deduction": {y: 0}}}
                        )
                    ).calculate("loss_relief", y + 1)[0]
                ),
            )
            tell(
                f"opening {y} age {age} claimant",
                lambda: float(
                    Simulation(
                        situation=home(
                            {
                                "a": {
                                    **o,
                                    "trading_allowance_claim_status": {y: "CLAIMANT"},
                                }
                            }
                        )
                    ).calculate("loss_relief", y + 1)[0]
                ),
            )
    ann = {
        "age": {2014: 40},
        "loss_relief": {2014: 7000},
        "self_employment_income": {2014: 3000, 2015: 8000},
        "trading_allowance_deduction": {2014: 0, 2015: 0},
    }
    for loss in (0, 5000):
        bob = {
            "age": {2014: 40},
            "loss_relief": {2014: 0},
            "trading_loss": {2014: loss},
        }
        s = {}

        def f():
            s[0] = Simulation(situation=home({"ann": ann, "bob": bob}))
            return [
                s[0].calculate(v, y).tolist()
                for v, y in (
                    ("taxable_self_employment_income", 2014),
                    ("loss_relief", 2015),
                    ("taxable_self_employment_income", 2015),
                )
            ]

        tell(f"report bob {loss}", f)
    trader = {
        "age": {2024: 40},
        "trading_loss": {2024: 10000},
        "employment_income": {2024: 0},
        "self_employment_income": {2024: 0, 2025: 2000},
    }
    A = {k: v for k, v in trader.items() if k != "trading_loss"}
    ax = lambda **k: [[{"min": 0, "max": 7000, "count": 2, **k}]]
    tell(
        "axis opening",
        lambda: Simulation(
            situation=home(
                {"ann": A, "bob": trader},
                axes=ax(name="loss_relief", period="2025", index=0),
            )
        ),
    )
    tell(
        "axis loss",
        lambda: Simulation(
            situation=home(
                {"ann": {**A, "loss_relief": {2025: 7000}}, "bob": A},
                axes=ax(name="trading_loss", period=2024, index=1),
            )
        ),
    )
    tell(
        "text",
        lambda: Simulation(
            situation=home(
                {
                    "ann": {**A, "loss_relief": {2025: "7000"}},
                    "bob": {**A, "trading_loss": {2024: "10000"}},
                }
            )
        ),
    )
    tell(
        "spelling",
        lambda: Simulation(
            situation=home(
                {
                    "ann": {**A, "loss_relief": {2025: 7000}},
                    "bob": {**A, "loss_relief": {"year:2025": 3000}},
                }
            )
        ).calculate("loss_relief", 2025),
    )
    raise AssertionError("\n" + "\n".join(out))
