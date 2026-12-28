import numpy as np

from policyengine_uk.tests.test_low_earners_pension_payment import PAYMENT, simulate, worker
from policyengine_uk.tests.zz_lep_draw import PAY, build, draw, from_model, gather
from policyengine_uk.tests.zz_lep_law import params, payment

CASES = [(14_000, 1_000), (13_300, 800), (20_000, 8_000), (13_000, 600), (12_000, 600), (30_000, 3_000), (60_000, 50_000), (40_000, 40_000), (20_000, 20_000)]
NAMES = ["net_income", "net_income_before_trade_loss_relief", "adjusted_net_income", "taxable_employment_income"]


def test_hand():
    homes = [[f"person_{i}"] for i in range(len(CASES))]
    plain = simulate(2025, [worker(*c) for c in CASES], households=homes)
    out = ["law " + " ".join(f"{x:.2f}" for x in plain.calculate(PAYMENT, 2025))]
    for name in NAMES:
        for how, value in (("after net pay", lambda w, c: w - c), ("before", lambda w, c: w), ("half", lambda w, c: w / 2)):
            sim = simulate(2025, [worker(w, c, **{name: value(w, c)}) for w, c in CASES], households=homes)
            out.append(f"{name} {how}: pay " + " ".join(f"{x:.2f}" for x in sim.calculate(PAYMENT, 2025)) + " | tax " + " ".join(f"{x:.0f}" for x in sim.calculate("income_tax", 2025)))
    raise AssertionError("\n".join(out))


def test_drawn():
    out = []
    for year in (2025, 2028):
        homes = draw(year, 300, 41)
        sim, nations = build(year, homes)
        f = gather(sim, year, nations)
        law = payment(f, params(year, from_model(sim, year)))
        for name in NAMES[:3]:
            held = np.asarray(sim.calculate(name, year), dtype=float)
            for how, v in (("right", held), ("less C", held - f["C"]), ("half", held / 2), ("1.3", held * 1.3)):
                flat, new = 0, []
                for nation, fams in homes:
                    made = []
                    for fam in fams:
                        made.append([{**p, name: float(v[flat + i])} for i, p in enumerate(fam)])
                        flat += len(fam)
                    new.append((nation, made))
                got = np.asarray(build(year, new)[0].calculate(PAY, year), dtype=float)
                far = np.abs(got - law) > law + 0.06
                out.append(f"{year} {name} {how}: payers {(f['C'] > 0).sum()} nearer {(np.abs(got - law) < law - 0.06).sum()} further {far.sum()} most {(np.abs(got - law) - law).max():.2f}")
    raise AssertionError("\n".join(out))
