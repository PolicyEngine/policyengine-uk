"""Made-up households: a table of amounts. Fails on purpose, to print it."""

import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

KNOWN = set(CountryTaxBenefitSystem().variables)


def by_year(inputs, year):
    out = {}
    for k, v in inputs.items():
        if k not in KNOWN:
            continue
        out[k] = v if isinstance(v, dict) else {year: v}
    return out


def one(year, people, unit=None, home=None, outputs=(), extra=None, reform=None):
    """One household: people is a list of input dicts; extra adds more units."""
    s = {"people": {}, "benunits": {}, "households": {}}
    groups = [(people, unit or {})] + list(extra or [])
    everyone = []
    for g, (members, facts) in enumerate(groups):
        names = [f"u{g}p{i}" for i in range(len(members))]
        for n, p in zip(names, members):
            s["people"][n] = by_year(p, year)
        s["benunits"][f"u{g}"] = {"members": names, **by_year(facts, year)}
        everyone += names
    s["households"]["home"] = {
        "members": everyone,
        **by_year(home or {"region": "LONDON"}, year),
    }
    sim = Simulation(situation=s, reform=reform)
    res = []
    for o in outputs:
        if o not in KNOWN:
            res.append("-")
            continue
        v = sim.calculate(o, year, map_to="household").tolist()[0]
        res.append(f"{v:.2f}")
    return res


def show(lines):
    packed, line = [], ""
    for row in lines:
        if len(line) + len(row) > 380:
            packed.append(line)
            line = ""
        line += row + " ; "
    pytest.fail("\n" + "\n".join([*packed, line]), pytrace=False)


def line(tag, *args, **kw):
    try:
        return f"{tag}: " + " ".join(one(*args, **kw))
    except Exception as e:  # noqa
        return f"{tag}: ERR {type(e).__name__} {str(e)[:80]}"


TC = ("tax_credits_current_year_income", "child_tax_credit", "working_tax_credit",
      "targeted_childcare_entitlement", "cost_of_living_means_tested_payment",
      "household_net_income")
NOUC = dict(would_claim_uc=False, would_claim_CTC=True, would_claim_WTC=False)


def ctc(**k):
    return dict(age=35, child_tax_credit_reported=1, hours_worked=0, **k)


def test_a_3427():
    own = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT"}
    kids = [dict(age=2, date_of_birth=20220331), dict(age=0, date_of_birth=20240405)]
    k8 = [dict(age=8, date_of_birth=20160405)]
    out = []
    for tag, wk in (("lowSMP", {}), ("lowSMP39w", dict(statutory_maternity_pay_weeks=39))):
        out.append(line(tag, 2024, [ctc(employment_income=15000), dict(age=32, hours_worked=0, statutory_maternity_pay=4317.30, **wk), *kids], NOUC, own, TC))
    for tag, wk in (("split", {}), ("split38w", dict(statutory_maternity_pay_weeks=38)),
                    ("split1w23", dict(statutory_maternity_pay_weeks={2023: 1}))):
        out.append(line(tag, 2024, [ctc(employment_income=15000), dict(age=32, hours_worked=0, statutory_maternity_pay={2023: 180, 2024: 6840}, **wk), *kids], NOUC, own, TC))
    for tag, wk in (("six540", {}), ("six540w", dict(statutory_maternity_pay_weeks=6))):
        out.append(line(tag, 2024, [ctc(employment_income=20000), dict(age=32, hours_worked=0, statutory_maternity_pay=3240, **wk), *k8], NOUC, own, TC))
    for tag, wk in (("SPP", {}), ("SPP2w", dict(statutory_paternity_pay_weeks=2))):
        out.append(line(tag, 2024, [ctc(employment_income=20000, statutory_paternity_pay=221.40, **wk), *k8], NOUC, own, TC))
    for ssp in (0, 1000):
        out.append(line(f"SSP{ssp}", 2024, [ctc(employment_income={2023: 20000, 2024: 20000}, statutory_sick_pay=ssp), *k8], NOUC, own, TC))
    # the earlier fault without statutory pay: pay itself rises by 1,000
    out.append(line("rise1000noSSP", 2024, [ctc(employment_income={2023: 20000, 2024: 21000}), *k8], NOUC, own, TC))
    out.append(line("min26", 2024, [ctc(employment_income=28260, statutory_sick_pay=100), kids[0]], NOUC, own, TC))
    out.append(line("min26noSSP", 2024, [ctc(employment_income=28360), kids[0]], NOUC, own, TC))
    for ssp in (0, 1500):
        out.append(line(f"COL{ssp}", 2023, [dict(ctc(employment_income={2022: 25000, 2023: 27500}, statutory_sick_pay={2023: ssp}), child_tax_credit_reported={2022: 1, 2023: 1}), dict(age=8, date_of_birth=20150405)], NOUC, own, TC))
    out.append(line("COLpay29000", 2023, [dict(ctc(employment_income={2022: 25000, 2023: 29000}), child_tax_credit_reported={2022: 1, 2023: 1}), dict(age=8, date_of_birth=20150405)], NOUC, own, TC))
    for ssp in (0, 900):
        out.append(line(f"NDD{ssp}", 2024, [dict(age=55, housing_benefit_reported=1)],
            dict(would_claim_housing_benefit=True, would_claim_uc=False, would_claim_CTC=False, would_claim_WTC=False),
            {"region": "NORTH_EAST", "tenure_type": "RENT_FROM_COUNCIL", "rent": 7800},
            ("child_tax_credit", "working_tax_credit", "housing_benefit", "household_net_income"),
            extra=[([dict(age=28, employment_income=15100, hours_worked=1050, statutory_sick_pay=ssp, child_tax_credit_reported=1, working_tax_credit_reported=1), k8[0]],
                    dict(would_claim_uc=False, would_claim_CTC=True, would_claim_WTC=True, would_claim_housing_benefit=False))]))
    show(out)


EX = ("extended_childcare_entitlement_total_per_child", "universal_childcare_entitlement",
      "targeted_childcare_entitlement", "extended_childcare_entitlement", "household_net_income")
PARENT = dict(age=35, employment_income=40000, is_parent=True)


def test_b_3404():
    out = []
    zero = dict(targeted_childcare_entitlement=0)
    for y, age, dob in ((2024, 2, 20211101), (2024, 3, 20210402), (2024, 3, 20210901),
                        (2025, 2, 20221101), (2025, 1, 20240406), (2017, 4, 20130215), (2017, 3, 20140810)):
        for tag, z in (("", {}), ("+t0", zero)):
            out.append(line(f"{y} b{dob}{tag}", y, [PARENT, dict(age=age, date_of_birth=dob, **z)], outputs=EX))
    for y, age, dob in ((2024, 2, 20220331), (2024, 2, 20220401), (2024, 2, 20220402),
                        (2023, 3, 20200331), (2023, 3, 20200401), (2023, 2, 20210101), (2023, 2, 20201231), (2022, 3, 20190401)):
        out.append(line(f"{y} b{dob}", y, [PARENT, dict(age=age, date_of_birth=dob)], outputs=EX))
    # a second household beside it supplies the zero
    out.append(line("2024 b20211101 in company", 2024, [PARENT, dict(age=2, date_of_birth=20211101)], outputs=EX[:4],
        extra=[([dict(age=35, employment_income=12000), dict(age=8, targeted_childcare_entitlement=0)], {})]))
    show(out)


def test_c_ordinary():
    out = []
    for y in (2015, 2016, 2017, 2018, 2023, 2024, 2025, 2026):
        for age in range(0, 5):
            v = line("", y, [dict(age=35, employment_income=40000), dict(age=age)], outputs=("universal_childcare_entitlement", "extended_childcare_entitlement"))
            out.append(f"{y}a{age}{v}")
    show(out)


def sweep(year, unit_inputs, outputs, reform=None):
    """Many one-family homes in one simulation, every input given for all."""
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, unit, home) in enumerate(unit_inputs):
        names = [f"h{i}p{j}" for j in range(len(people))]
        for n, p in zip(names, people):
            s["people"][n] = by_year(p, year)
        s["benunits"][f"b{i}"] = {"members": names, **by_year(unit, year)}
        s["households"][f"h{i}"] = {"members": names, **by_year(home, year)}
    sim = Simulation(situation=s, reform=reform)
    return [sim.calculate(o, year, map_to="household").tolist() for o in outputs]


def test_d_birth_sweep():
    out = []
    names = ("universal_childcare_entitlement", "extended_childcare_entitlement", "household_net_income")
    for y in (2017, 2024, 2025, 2026):
        rows = []
        for by in range(y - 5, y + 1):
            for m in range(1, 13):
                for d in (1, 15):
                    dob = by * 10000 + m * 100 + d
                    age = y - by - (m * 100 + d > 1006)
                    if 0 <= age <= 4:
                        rows.append((dob, age))
        res = {}
        for tag, z in (("n", {}), ("z", dict(targeted_childcare_entitlement=0))):
            fam = []
            for dob, age in rows:
                a = dict(PARENT, date_of_birth=(y - 35) * 10000 + 601, **z)
                c = dict(age=age, date_of_birth=dob, employment_income=0, is_parent=False, **z)
                fam.append(([a, c], {}, {"region": "LONDON"}))
            res[tag] = sweep(y, fam, names)
        diffs = [(res["z"][2][i] - res["n"][2][i], res["z"][1][i] - res["n"][1][i], rows[i][0], res["z"][0][i], res["z"][1][i], res["n"][0][i], res["n"][1][i]) for i in range(len(rows))]
        n = sum(abs(x[0]) > 0.5 for x in diffs)
        f = lambda x: "/".join(f"{v:.0f}" if isinstance(v, float) else str(v) for v in x)
        out.append(f"{y} n={len(rows)} wrongtotal={n} max {f(max(diffs))} min {f(min(diffs))} extmax {f(max(diffs, key=lambda x: x[1]))} extmin {f(min(diffs, key=lambda x: x[1]))}")
    show(out)


CAP = ("carers_allowance", "income_support", "housing_benefit", "universal_credit_pre_benefit_cap",
       "benefit_cap_reduction", "universal_credit", "household_net_income")


def test_e_3386():
    out = []
    ha = {"region": "LONDON", "tenure_type": "RENT_FROM_HA"}
    carer = dict(age=39, care_hours=35, carers_allowance_reported=3229.20)
    uc = dict(would_claim_uc=True)
    hb = dict(would_claim_uc=False)
    for y, rent in ((2015, 12585.48), (2015, 12597.48), (2015, 13581.48), (2016, 13581.48), (2017, 13581.48)):
        out.append(line(f"UC{y} r{rent}", y, [carer], uc, dict(ha, rent=rent), CAP))
    out.append(line("UC2015 nocarer r14390.16", 2015, [dict(age=39)], uc, dict(ha, rent=14390.16), CAP))
    out.append(line("UC2015 nocarer r14402.16", 2015, [dict(age=39)], uc, dict(ha, rent=14402.16), CAP))
    c2 = dict(carer, income_support_reported=1, housing_benefit_reported=1)
    j2 = dict(age=39, income_support_reported=1, housing_benefit_reported=1)
    for y in (2015, 2016):
        for spec in (False, True):
            for rent in (20800, 31200):
                out.append(line(f"HB{y} spec{int(spec)} r{rent}", y, [c2], dict(hb, in_specified_or_temporary_accommodation=spec), dict(ha, rent=rent), CAP))
    # a family of the same kind with no carer: the older fault
    out.append(line("HB2015 spec nocarer r31200", 2015, [j2], dict(hb, in_specified_or_temporary_accommodation=True), dict(ha, rent=31200), CAP))
    out.append(line("HB2017 spec nocarer r31200", 2017, [j2], dict(hb, in_specified_or_temporary_accommodation=True), dict(ha, rent=31200), CAP))
    out.append(line("HB2025 spec nocarer r31200", 2025, [j2], dict(hb, in_specified_or_temporary_accommodation=True), dict(ha, rent=31200), CAP))
    out.append(line("HB2015 worked before", 2015, [dict(c2, employment_income={2014: 12000, 2015: 0})], hb, dict(ha, rent=20800), CAP))
    out.append(line("UC2016 worked before", 2016, [dict(carer, employment_income={2015: 12000, 2016: 0})], uc, dict(ha, rent=13581.48), CAP))
    show(out)


E6 = ("universal_childcare_entitlement", "extended_childcare_entitlement", "tax_free_childcare", "household_net_income")


def test_f_3406():
    out = []
    own = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0}
    nouc = dict(would_claim_uc=False)
    st = dict(tax_free_childcare_self_employment_start_up_period=True)
    lv = dict(tax_free_childcare_qualifying_temporary_absence=True)
    p = dict(age=34, is_parent=True)
    for y, age, dob in ((2015, 3, 20120210), (2016, 3, 20130210), (2017, 4, 20130210), (2017, 3, 20140210), (2018, 3, 20150210)):
        out.append(line(f"start{y}a{age}", y, [dict(p, self_employment_income=1800, **st), dict(age=age, date_of_birth=dob)], nouc, own, E6))
    for tag, f in (("unpaid", lv), ("none", {})):
        out.append(line(f"{tag}2023", 2023, [dict(p, **f), dict(age=4, date_of_birth=20190210), dict(age=1, date_of_birth=20220610)], nouc, own, E6))
    out.append(line("unpaid2023a3", 2023, [dict(p, **lv), dict(age=3, date_of_birth=20200210), dict(age=0, date_of_birth=20221110)], nouc, own, E6))
    out.append(line("start2026", 2026, [dict(p, self_employment_income=2000, **st), dict(age=3, date_of_birth=20230210)], nouc, own, E6))
    out.append(line("start2026two", 2026, [dict(p, self_employment_income=2000, **st), dict(age=3, date_of_birth=20230210), dict(age=1, date_of_birth=20250110)], nouc, own, E6))
    for tag, c in (("own", dict(is_child_parental_leave_is_for=True)), ("notown", dict(is_child_parental_leave_is_for=False))):
        out.append(line(f"adopt2026{tag}", 2026, [dict(p, employment_income=9200, **lv), dict(age=3, date_of_birth=20230210, **c)], nouc, own, E6))
    for y in (2025, 2026):
        for tag, f in (("Lv", lv), ("noLv", {})):
            out.append(line(f"baby{y}{tag}", y, [dict(p, employment_income=9200, **f), dict(age=0, date_of_birth=(y - 1) * 10000 + 1015)], nouc, own, E6))
    for tag, f in (("ssp", {}), ("ssp+flag", lv)):
        out.append(line(f"{tag}2026", 2026, [dict(p, employment_income=4500, statutory_sick_pay=500, **f), dict(age=4, date_of_birth=20220210)], nouc, own, E6))
    for y in (2024, 2025):
        out.append(line(f"start{y}a1", y, [dict(p, self_employment_income=1800, **st), dict(age=1, date_of_birth=(y - 1) * 10000 + 210)], nouc, own, E6))
        out.append(line(f"wage36k{y}a1", y, [dict(p, employment_income=36000), dict(age=1, date_of_birth=(y - 1) * 10000 + 210)], nouc, own, E6))
    out.append(line("carerleave2024", 2024, [dict(p, tax_free_childcare_on_carers_leave=True), dict(age=3, date_of_birth=20210210)], nouc, own, E6))
    show(out)
