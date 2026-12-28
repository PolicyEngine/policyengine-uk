"""Made-up pensioner homes: Pension Credit and net income with housing costs
entered, without them (as before the change), and with the law's own addition."""

import base64
import collections
import json
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import made_up_homes as homes  # noqa: E402

from policyengine_uk import Simulation  # noqa: E402
from policyengine_uk.system import system  # noqa: E402

COUNT = 500
YEARS = range(2015, 2028)
ADDITION = "housing_costs_minimum_guarantee_addition"
CHANGED = ADDITION in system.variables


def simulate(drawn, year, costs, addition=None, entries=True):
    tables, first = homes.tables(drawn, costs, entries)
    if addition is not None:
        for unit, value in zip(first, addition):
            names = list(tables["benunits"])
            tables["benunits"][names[unit]][ADDITION] = value * 52
        for unit in tables["benunits"].values():
            unit.setdefault(ADDITION, 0)
    situation = {
        entity: {
            name: {k: v if k == "members" else {year: v} for k, v in record.items()}
            for name, record in table.items()
        }
        for entity, table in tables.items()
    }
    return Simulation(situation=situation), first


def results(sim, first, year):
    pick = lambda name: np.asarray(sim.calculate(name, year), float)[first]  # noqa: E731
    return dict(
        pc=pick("pension_credit"),
        net=np.asarray(sim.calculate("household_net_income", year), float),
        hb=pick("housing_benefit"),
        inc=pick("pension_credit_income"),
        qi=pick("savings_credit_income"),
        mg=pick("minimum_guarantee"),
    )


def projected(year):
    if year <= 2026:
        i = year
        return homes.RATES[i], homes.GUARANTEE[i], homes.THRESHOLD[i]
    pc = system.parameters(f"{year}-04-15").gov.dwp.pension_credit
    scale = pc.guarantee_credit.non_dependant_deduction.amount
    amounts, limits = list(scale.amounts), list(scale.thresholds)
    smg, sct = pc.guarantee_credit.minimum_guarantee, pc.savings_credit.threshold
    return (
        (amounts[0], tuple(limits[1:]), tuple(amounts[1:])),
        (smg.SINGLE, smg.COUPLE),
        (sct.SINGLE, sct.COUPLE),
    )


def award(home, addition, mg, income, counted, guarantee, threshold):
    """State Pension Credit Act 2002 ss.2 and 3, a week."""
    size = len(home["ages"]) == 2
    credit = max(0, mg + addition - income)
    if home["before"] and counted > threshold[size]:
        top = 0.6 * (guarantee[size] - threshold[size])
        credit += max(
            0,
            min(top, 0.6 * (counted - threshold[size]))
            - 0.4 * max(0, income - mg - addition),
        )
    return credit


@pytest.mark.parametrize("entries", [True, False])
@pytest.mark.parametrize("year", YEARS)
def test_year(year, entries):
    drawn = homes.draw(year, COUNT)
    base = results(*simulate(drawn, year, False, None, entries), year)
    lines = [
        f"CHECK {year} {entries} {COUNT} homes, no costs: PC "
        f"{base['pc'].sum():.0f}, net income {base['net'].sum():.0f}, squares "
        f"{(base['pc'] ** 2).sum() / 1e6:.1f} {(base['net'] ** 2).sum() / 1e8:.1f}"
    ]
    out = Path("/tmp/weigh_3609")
    if not CHANGED:
        (out / f"check{year}{entries}.txt").write_text("\n".join(lines))
        return
    rates, guarantee, threshold = projected(year)
    law_add, law_pc, reason = [], [], []
    for i, home in enumerate(drawn):
        deduction, settled = homes.law_deduction(home, year, rates)
        addition = max(0, home["costs"] - deduction)
        week = [base[k][i] / 52 for k in ("mg", "inc", "qi")]
        own_income = sum(home["pensions"])
        lodger = any(f["kind"].startswith("lodger") for f in home["families"])
        law_add.append(addition)
        law_pc.append(52 * award(home, addition, *week, guarantee, threshold))
        without = 52 * award(home, 0, *week, guarantee, threshold)
        plain = not any(f["kind"] == "own" for f in home["families"])
        why = ""
        if not settled:
            why = "h"
        elif abs(without - base["pc"][i]) > 1:
            why = "b"
        elif not lodger and abs(own_income - week[1]) > 0.02:
            why = "i"
        elif (
            plain
            and not home["attendance"]
            and abs(week[0] - guarantee[len(home["ages"]) == 2]) > 0.02
        ):
            why = "g"
        reason.append(why)
    change = results(*simulate(drawn, year, True, None, entries), year)
    law = results(*simulate(drawn, year, False, law_add, entries), year)
    law_pc = np.array(law_pc)
    # Guarantee Credit brings the whole rent less the deductions. Where the model's
    # Housing Benefit differs from that, before or after the change, put it right.
    for i, home in enumerate(drawn):
        if home["rent"] and not reason[i]:
            right = home["rent"] - homes.housing_benefit_deduction(home, year, rates)
            law["net"][i] += right * 52 - law["hb"][i]
    count, rows = collections.Counter(), []
    codes = {"pc": "", "net": ""}
    for i, home in enumerate(drawn):
        why = reason[i] or ("l" if abs(law["pc"][i] - law_pc[i]) > 1 else "")
        for name, right in (("pc", law_pc[i]), ("net", law["net"][i])):
            before = abs(base[name][i] - right)
            after = abs(change[name][i] - right)
            code = why or (
                "U" if abs(after - before) <= 1 else "N" if after < before else "F"
            )
            if not why and after > 1:
                code = code.lower() if code != "U" else "w"
                # n/f: nearer/further but not right; w: unchanged and wrong
                code = {"n": "p", "f": "f", "w": "w"}[code]
            codes[name] += code
        if why or codes["pc"][-1] in "pfw" or codes["net"][-1] in "pfw":
            rows.append(
                [i, codes["pc"][-1], codes["net"][-1]]
                + [
                    round(float(v))
                    for v in (
                        base["pc"][i], change["pc"][i], law_pc[i],
                        base["net"][i], change["net"][i], law["net"][i],
                    )
                ]
            )  # fmt: skip
    largest = {}
    for name, right in (("pc", law_pc), ("net", law["net"])):
        ok = np.array([c in "NFUpfw" for c in codes[name]])
        gain = (np.abs(base[name] - right) - np.abs(change[name] - right)) * ok
        fall = (change[name] - base[name]) * ok
        largest[name] = [
            round(float(v))
            for v in (gain.max(), gain.min(), fall.max(), fall.min(), gain.sum())
        ] + [int(np.argmax(gain)), int(np.argmin(gain)), int(np.argmin(fall))]
    text = json.dumps([year, codes, largest, rows], separators=(",", ":"))
    data = base64.b85encode(zlib.compress(text.encode(), 9)).decode()
    pieces = [data[i : i + 380] for i in range(0, len(data), 380)]
    (out / f"check{year}{entries}.txt").write_text("\n".join(lines))
    (out / f"data{year}{entries}.txt").write_text(
        "\n".join(f"{'@#'[not entries]}{year}{n:02d} {p}" for n, p in enumerate(pieces))
    )
