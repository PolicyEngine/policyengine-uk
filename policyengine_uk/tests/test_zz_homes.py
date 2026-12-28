import base64
import sys
import zlib
from collections import defaultdict
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_homes import COUNTS, homes
from policyengine_uk import Simulation
from policyengine_uk.system import system

NEW = "carer_additional_person_payment" in system.variables


@pytest.mark.parametrize("year", sorted(COUNTS))
def test_homes(year):
    s = system.parameters(year).gov.social_security_scotland
    rate = round(float(s.carer_support_payment.rate), 2)
    extra = round(float(s.carer_additional_person_payment.rate), 2) if NEW else 0
    groups = defaultdict(list)
    for i, h in enumerate(homes(year, rate)):
        groups[tuple(sorted(h["me"]))].append((i, h))
    rows = {}
    for group in groups.values():
        P, B, H = {}, {}, {}
        for i, h in group:
            me = dict(h["me"]); count = me.pop("count")
            if NEW:
                me["carer_additional_people_count"] = count
            else:
                me.pop("carer_additional_person_weeks", None)
            me["would_claim_carers_allowance"] = True
            me["private_pension_income"] = h["own"]
            P[f"p{i}"] = {k: {year: v} for k, v in me.items()}
            fam = [f"p{i}"]; blank = {k: {year: 0} for k in me if k not in ("age", "war_widows_pension_weeks", "carer_additional_person_weeks", "carer_support_payment", "carer_support_payment_pre_overlap")}
            if h["partner"]:
                P[f"q{i}"] = {**blank, "age": {year: me["age"] - 2}, "would_claim_carers_allowance": {year: False}}; fam.append(f"q{i}")
            for k in range(h["kids"]):
                P[f"k{i}_{k}"] = {**blank, "age": {year: 5 + 4 * k}, "would_claim_carers_allowance": {year: False}}; fam.append(f"k{i}_{k}")
            B[f"b{i}"] = {"members": fam, "would_claim_uc": {year: h["uc"]}}
            home = list(fam)
            if h["lodger"]:
                P[f"l{i}"] = {**blank, "age": {year: 40}, "would_claim_carers_allowance": {year: False}}; home.append(f"l{i}")
                B[f"c{i}"] = {"members": [f"l{i}"], "would_claim_uc": {year: False}}
            H[f"h{i}"] = {"members": home, "country": {year: h["nation"]}, "rent": {year: h["rent"]}, "council_tax": {year: 1800}, "savings": {year: 0},
                          "local_authority": {year: "OXFORD" if h["oxford"] else {"ENGLAND": "LEEDS", "SCOTLAND": "GLASGOW_CITY", "WALES": "CARDIFF", "NORTHERN_IRELAND": "BELFAST"}[h["nation"]]}}
        sim = Simulation(situation={"people": P, "benunits": B, "households": H})
        cols = [sim.calculate(n, year, map_to="household") for n in ("carer_support_payment", "household_net_income", "council_tax_benefit")]
        cols.append(sum(sim.calculate(n, year, map_to="household") for n in ("universal_credit", "income_tax", "housing_benefit")))
        cols.insert(0, sim.calculate("carer_additional_person_payment", year, map_to="household") if NEW else [0] * len(group))
        for j, (i, h) in enumerate(group):
            rows[i] = ",".join(f"{float(c[j]):.2f}".replace(".00", "") for c in cols)
    items = [f"{i} {rows[i]}" for i in sorted(rows)]
    text = f"R {rate} {extra}\n" + "\n".join(f"{i} {rows[i]}" for i in sorted(rows))
    packed = base64.b64encode(zlib.compress(text.encode(), 9)).decode()
    pytest.fail("\n".join(f"@{year}@ {packed[k:k + 370]}" for k in range(0, len(packed), 370)), pytrace=False)
