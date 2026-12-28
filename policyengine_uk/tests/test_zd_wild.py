import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

BASE = "79a448f351230d814cdda590aab320f93b6bdfc5"


def test_wild(tmp_path):
    here = Path(__file__).resolve()
    root = here.parents[2]
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", BASE], check=True)
    old = tmp_path / "base"
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(old), BASE], check=True)
    results = []
    for tree in (old, root):
        out = tmp_path / f"{tree.name}.json"
        r = subprocess.run([sys.executable, str(here.with_name("zd_wild.py")), str(out)], cwd=tree,
                           env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        if r.returncode:
            pytest.fail(f"{tree}\n" + r.stderr[-3000:], pytrace=False)
        results.append(json.loads(out.read_text()))
    sys.path.insert(0, str(here.parent))
    from zd_wild import homes

    b, a = results
    new = [s for s in a["stops"] if s not in b["stops"]]
    count, lines = Counter(), []
    names = ["ctr", "sim", "natcut", "letting", "hb", "uc", "ctb", "net", "pc", "pchc"]
    for i, h in enumerate(homes()):
        x, y = b["rows"][str(i)], a["rows"][str(i)]
        ch = [m for m, p, q in zip(names, x, y) if p != q]
        kind = "one family" if len(h["units"]) == 1 else "families"
        count.update([f"{kind} {'changed ' + ','.join(m for m in ch if m not in ('sim', 'natcut')) if ch else 'same'}"])
        if ch:
            who = [(k[-3:], v["age"], int(v["employment_income"]), "S" * v["in_HE"] + "T" * v["is_in_approved_training"] + "P" * v["pays_rent_to_householder"] + v["householder_rent_agreement_type"][0] + v["householder_relationship"][0], v.get("council_tax_reduction_liable_person", v.get("council_tax_resident_interest", v.get("is_liable_for_household_rent", ""))), v["council_tax_liability_disregard_category"][:2]) for k, v in h["people"].items()]
            lines.append((kind != "one family", h["group"] not in (0, 5), f"{i} {h['year']} {h['home']['local_authority'][:7]} g{h['group']} ct{h['home']['council_tax']} {ch} {x[0]}>{y[0]} natcut {x[2]}>{y[2]} lives {[u['non_dependant_normally_resides_with'][0] + 'r' * u['liable_for_share_of_household_rent'] + str(u.get('council_tax_reduction_joint_liability_share', '')) for u in h['units'].values()]} {who}".replace("'", "")))
    pc = "PCHC homes %d, PC moved %d" % (sum(bool(r[-1]) for r in b["rows"].values()), sum(p[-2:] != q[-2:] for p, q in zip(b["rows"].values(), a["rows"].values())))
    head = [f"stops base {len(b['stops'])} now {len(a['stops'])}", f"NEW STOPS {new[:10]}"] + [f"{k}: {v}" for k, v in sorted(count.items())] + [pc, f"BASE STOPS {b['stops'][:4]}"]
    pytest.fail("\n".join(head + [x[-1] for x in sorted(lines)][:55]), pytrace=False)
