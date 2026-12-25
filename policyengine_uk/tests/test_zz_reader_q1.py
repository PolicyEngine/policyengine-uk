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
            text = "".join(out[0]["data"]["text/plain"])
            html = "".join(out[0]["data"].get("text/html", ""))
            cells = [x for x in re.findall(r"<td>(.*?)</td>", html)]
            L.append(f"cell {i} html cells same {cells == [str(x) for x in value.values.ravel()]} n {len(cells)}")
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


