import traceback

from policyengine_uk import Simulation


def test_look():
    p = {
        "age": {2003: 30},
        "trading_loss": {2003: 5000},
        "employment_income": {2003: 0, 2026: 40000},
        "self_employment_income": {2003: 0},
    }
    s = Simulation(
        situation={
            "people": {"a": p},
            "benunits": {"b": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    out = []
    for v in ("income_tax", "ni_class_4_losses_brought_forward", "loss_relief"):
        try:
            out.append(f"{v} {s.calculate(v, 2026)}")
        except Exception as e:
            fs = traceback.extract_tb(e.__traceback__)
            out.append(
                v
                + " "
                + " > ".join(
                    f.filename.split("/")[-1]
                    for f in fs
                    if "policyengine_uk/variables" in f.filename
                )
            )
    raise AssertionError("\n" + "\n".join(out))
