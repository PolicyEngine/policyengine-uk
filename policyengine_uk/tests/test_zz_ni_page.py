import ast
import json
from pathlib import Path


def test_stored_tables_match():
    page = Path(__file__).parents[2] / "docs/book/programs/gov/hmrc/national-insurance.ipynb"
    scope, compared = {}, 0
    for cell in json.loads(page.read_text())["cells"]:
        if cell["cell_type"] != "code":
            continue
        tree = ast.parse("".join(cell["source"]))
        last = tree.body.pop() if isinstance(tree.body[-1], ast.Expr) else None
        exec(compile(tree, "cell", "exec"), scope)
        if last is None:
            continue
        value = eval(compile(ast.Expression(last.value), "cell", "eval"), scope)
        stored = [o["data"] for o in cell["outputs"] if "data" in o]
        if hasattr(value, "to_string") and stored:
            text = "".join(stored[-1]["text/plain"])
            for row in value.itertuples():
                for item in row:
                    assert str(item).split(" ")[0] in text, (item, text)
            compared += 1
        elif stored:
            new = json.loads(value.to_json())
            old = next(d[k] for d in stored for k in d if "plotly" in k)
            assert len(new["data"]) == len(old["data"])
            assert [t["name"] for t in new["data"]] == [t["name"] for t in old["data"]]
            compared += 1
    assert compared == 5, compared
