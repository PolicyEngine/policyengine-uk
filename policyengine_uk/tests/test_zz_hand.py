"""Throwaway: the description's examples."""
from policyengine_uk import Simulation

PAY = "low_earners_pension_payment"
C = "employee_pension_contributions"


def run(year, people, region="LONDON", married=False, out=(PAY,)):
    names = [f"p{i}" for i in range(len(people))]
    sim = Simulation(situation={
        "people": {n: {"age": {year: 40}, **{k: {year: v} for k, v in p.items()}} for n, p in zip(names, people)},
        "benunits": {"b": {"members": names, "is_married": {year: married}}},
        "households": {"h": {"members": names, "region": {year: region}}},
    })
    return " ".join(f"{float(x):.2f}" for o in out for x in sim.calculate(o, year))


def w(wages, paid, **more):
    return {"employment_income": wages, C: paid, **more}


def test_hand():
    P, I = "personal_pension_contributions", "savings_interest_income"
    spouse, tax = {"employment_income": 30_000}, "income_tax"
    couple = w(49_000, 38_800, **{P: 13_000, I: 1_400})
    lines = {
        "12000 13000 30000 60000 (120 34 0 514)": [run(2025, [w(a, b)]) for a, b in ((12_000, 600), (13_000, 600), (30_000, 600), (60_000, 50_000))],
        "110k + 10k personal (2974)": run(2025, [w(110_000, 100_000, **{P: 10_000})]),
        "same, chargeable excess (50000)": run(2025, [w(110_000, 100_000, **{P: 10_000})], out=("pension_annual_allowance_chargeable_amount",)),
        "120k all, 60k unused (0); 110k all, same and without unused (514)": [run(2025, [w(120_000, 120_000, unused_pension_annual_allowance=60_000)]), run(2025, [w(110_000, 110_000, unused_pension_annual_allowance=60_000)]), run(2025, [w(110_000, 110_000)])],
        "savings higher rate 2025 2027 2028 (0 300 300)": [run(y, [w(51_270, 1_000, **{P: 2_000, I: 4_000})]) for y in (2025, 2027, 2028)],
        "60k with spouse 30k (514)": run(2025, [w(60_000, 50_000), spouse], married=True, out=(PAY, "marriage_allowance_relinquished")),
        "Wales 60k (0)": run(2025, [w(60_000, 50_000)], "WALES"),
        "couple (0), entered 142, no interest, no personal": [run(2025, [couple, spouse], married=True), run(2025, [{**couple, PAY: 142}, spouse], married=True), run(2025, [{**couple, I: 0}, spouse], married=True), run(2025, [{**couple, P: 0}, spouse], married=True)],
        "relief at source as net pay (120)": run(2025, [w(12_000, 600)]),
        "community 1000, 0": [run(2025, [w(20_000, 5_000, other_tax_credits=1_486)]), run(2025, [w(20_000, 5_000, other_tax_credits=1_486, community_investment_tax_relief=1_486)])],
        "zero tax entered (0): pre charges, income_tax, earned": [run(2025, [w(12_000, 600, **{n: 0})]) for n in ("income_tax_pre_charges", "income_tax", "earned_income_tax")],
        "13000 with ANI 12400 (34)": run(2025, [w(13_000, 600, adjusted_net_income=12_400)]),
        "12000 with ANI 11400 (120)": run(2025, [w(12_000, 600, adjusted_net_income=11_400)]),
        "14000: net income 13000 (0), 14000 (0); taxable pay 13000 (114, tax 0); plain tax (86)": [run(2025, [w(14_000, 1_000, net_income=13_000)]), run(2025, [w(14_000, 1_000, net_income=14_000)]), run(2025, [w(14_000, 1_000, taxable_employment_income=13_000)], out=(PAY, tax)), run(2025, [w(14_000, 1_000)], out=(PAY, tax))],
        "entered marriage_allowance (0); spouse on 9000 (120)": [run(2025, [w(13_800, 600, marriage_allowance=1_260)]), run(2025, [w(13_800, 600), {"employment_income": 9_000}], married=True, out=(PAY, "marriage_allowance_relinquished"))],
        "50270 / 49275 / 8000 (0)": run(2025, [w(50_270, 49_275, **{I: 8_000})]),
        "no allowance: tax only (120), allowance 0 (0)": [run(2025, [w(12_000, 12_000, income_tax_pre_charges=0)]), run(2025, [w(12_000, 12_000, personal_allowance=0)])],
        "docs: 13000 net income entered 13000 (34)": run(2025, [w(13_000, 600, net_income=13_000)]),
        "partner's total entered as 0 (34 without)": [run(2025, [w(13_000, 600, net_income=13_000), {"employment_income": 20_000, "net_income": 0}]), run(2025, [w(13_000, 600, net_income=13_000), {"employment_income": 20_000, "net_income": 20_000}])],
        "England NI Scotland 14000/600 (0 0 6)": [run(2025, [w(14_000, 600)], r) for r in ("LONDON", "NORTHERN_IRELAND", "SCOTLAND")],
    }
    raise AssertionError("\n".join(f"{k}: {v}" for k, v in lines.items()))
