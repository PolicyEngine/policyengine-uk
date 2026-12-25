"""Throwaway table for a review of the National Insurance page. Not for merging."""
import json
import re
from pathlib import Path

import numpy as np
import pytest

from policyengine_uk import Simulation

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs/book/programs/gov/hmrc/national-insurance.ipynb"


def test_page():
    import pandas as pd
    import plotly.graph_objects as go

    L = []
    book = json.loads(PAGE.read_text())
    space = {}
    import ast
    for i, c in enumerate(book["cells"]):
        if c["cell_type"] != "code":
            continue
        tree = ast.parse("".join(c["source"]))
        last = tree.body.pop() if isinstance(tree.body[-1], ast.Expr) else None
        exec(compile(tree, "cell", "exec"), space)
        value = eval(compile(ast.Expression(last.value), "cell", "eval"), space) if last else None
        out = c["outputs"]
        if isinstance(value, pd.DataFrame):
            stored = pd.read_html("".join(out[0]["data"]["text/html"]) if False else __import__("io").StringIO("".join(out[0]["data"]["text/html"])), index_col=0, keep_default_na=False)[0] if "text/html" in out[0]["data"] else None
            text = "".join(out[0]["data"]["text/plain"])
            L.append(f"cell {i} table same text {repr(value).split() == text.split()} rows {len(value)}")
            L += [f"  {name}: " + " ".join(str(x) or "-" for x in row) for name, row in zip(value.index, value.values)]
        elif isinstance(value, go.Figure):
            new = json.loads(value.to_json())
            old = out[0]["data"].get("application/vnd.plotly.v1+json")
            def ys(f):
                return [(t["name"], json.dumps(t["y"])) for t in f["data"]]
            L.append(f"cell {i} figure traces {len(new['data'])} same y {ys(new) == ys(old) if old else None} same all {all(new['data'][k] == old['data'][k] for k in range(len(new['data'])))} layout {new['layout'].get('title')==old['layout'].get('title')}")
        else:
            L.append(f"cell {i} {type(value)} outputs {len(out)}")
    prose = " ".join("".join(c["source"]) for c in book["cells"] if c["cell_type"] == "markdown")
    from policyengine_uk.system import system
    names = set(re.findall(r"`((?:ni_|total_|national_|trading_|benefits_|gov_)\w+)`", prose))
    L.append("unknown names " + str([n for n in sorted(names) if n not in system.variables]))
    L.append("links " + str(sorted(set(re.findall(r"\]\(([^)]+)\)", prose)))))
    pytest.fail("\n".join(x[:390] for x in L))


def calc(year, people, names):
    ids = {f"p{i}": {k: {str(year): v} for k, v in p.items()} for i, p in enumerate(people)}
    sim = Simulation(situation=dict(people=ids, benunits={f"b{i}": {"members": [f"p{i}"]} for i in range(len(people))}, households={f"h{i}": {"members": [f"p{i}"]} for i in range(len(people))}))
    return {n: np.round(np.array(sim.calculate(n, year), dtype=float), 2).tolist() for n in names}


def test_claims():
    L = []
    def show(tag, year, people, names):
        try:
            L.append(f"{tag} {year}: " + "; ".join(f"{k} {v}" for k, v in calc(year, people, names).items()))
        except Exception as e:
            L.append(f"{tag} {year}: {type(e).__name__} {str(e)[:200]}")
    wage = dict(employment_income=30000)
    se = dict(self_employment_income=30000)
    main = ["ni_class_1_employee", "ni_class_1_employer", "ni_class_1a", "ni_class_2", "ni_class_3", "ni_class_4", "national_insurance", "ni_employer", "total_national_insurance"]
    for y in (2020, 2021, 2022, 2023, 2024, 2025, 2026):
        show("wage 60000 @40, SE 60000 @40, bik 1000", y, [dict(age=40, employment_income=60000), dict(age=40, self_employment_income=60000), dict(age=40, benefits_in_kind=1000)], ["ni_class_1_employee", "ni_class_1_employer", "ni_class_1a", "ni_class_2", "ni_class_4"])
    show("employer: ages 15,16,20,21,24 apprentice,24,40,70,", 2026, [dict(age=a, employment_income=60000, **({"is_apprentice": True} if ap else {})) for a, ap in ((15, 0), (16, 0), (20, 0), (21, 0), (24, 1), (25, 1), (24, 0), (40, 0), (70, 0))], ["ni_class_1_employer", "ni_class_1_employee"])
    show("primary by birthday (age 16 / 66 half years)", 2025, [dict(age=a, **wage) for a in (15.6, 16.0, 16.3, 65.6, 66.0, 66.2, 66.6)], ["ni_class_1_employee", "ni_class_1_employer"])
    show("class 4 by age", 2025, [dict(age=a, **se) for a in (15.6, 16.2, 16.5, 16.6, 65.6, 66.2, 66.4, 66.5, 66.6)], ["ni_class_4"])
    show("class 2 weeks by age", 2023, [dict(age=a, **se) for a in (15.6, 16.2, 40, 65.6, 66.2, 66.6)], ["ni_class_2_weeks", "ni_class_2"])
    show("class 2 weeks", 2019, [dict(age=40, **se)], ["ni_class_2_weeks", "ni_class_2"])
    show("class 2 weeks", 2020, [dict(age=40, **se)], ["ni_class_2_weeks", "ni_class_2"])
    show("class 2 at SPT-1, SPT, LPT, LPT+1", 2021, [dict(age=40, self_employment_income=x, trading_allowance_deduction=0) for x in (6514, 6515, 9568)], ["ni_class_2"])
    show("class 2 at", 2022, [dict(age=40, self_employment_income=x) for x in (6724, 6725, 11908, 11909)], ["ni_class_2"])
    show("class 2 at", 2023, [dict(age=40, self_employment_income=x) for x in (6725, 12570, 12571)], ["ni_class_2"])
    show("class 2 gone", 2024, [dict(age=40, **se)], ["ni_class_2", "ni_class_4"])
    show("class 3 default, input", 2026, [dict(age=40, **wage), dict(age=40, ni_class_3=900, **wage)], main)
    show("totals all", 2023, [dict(age=40, employment_income=30000, self_employment_income=20000, benefits_in_kind=500, ni_class_3=100)], main + ["ni_employee", "ni_self_employed", "gov_tax", "income_tax"])
    show("loss 5000 of 30000; wage 30000+loss", 2026, [dict(age=40, trading_loss=5000, **se), dict(age=40, trading_loss=5000, **wage), dict(age=40, trading_loss=40000, **se)], ["ni_class_4_profits", "ni_class_4", "ni_class_1_employee", "ni_class_4_losses_carried_forward"])
    show("class 4 maximum: wage 50000+SE 60000, SE only", 2026, [dict(age=40, employment_income=50000, self_employment_income=60000), dict(age=40, self_employment_income=60000)], ["ni_class_4", "ni_class_4_maximum"])
    show("director 2022, 30000", 2022, [dict(age=40, is_full_year_category_a_director=True, **wage), dict(age=66.2, is_full_year_category_a_director=True, **wage), dict(age=40, **wage)], ["ni_class_1_employee"])
    show("small trade and capital allowances", 2026, [dict(age=40, self_employment_income=20000, capital_allowances=4000), dict(age=40, self_employment_income=900)], ["ni_class_4_profits_before_losses", "ni_class_4"])
    pytest.fail("\n".join(x[:390] for x in L))
