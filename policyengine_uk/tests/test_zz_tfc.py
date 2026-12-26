from policyengine_uk import Simulation

OUT = ["tax_free_childcare", "childcare_grant", "universal_credit", "scottish_child_payment", "cost_of_living_means_tested_payment", "winter_heating_payment", "household_net_income"]


def run(year, region, people, unit):
    names = list(people)
    s = {
        "people": {n: {k: {year: v} for k, v in p.items()} for n, p in people.items()},
        "benunits": {"b": {"members": names, **{k: {year: v} for k, v in unit.items()}}},
        "households": {"h": {"members": names, "region": {year: region}}},
    }
    sim = Simulation(situation=s)
    row = []
    for o in OUT:
        try:
            row.append("%s=%.2f" % (o, float(sim.calculate(o, year).sum())))
        except Exception as e:
            row.append("%s=ERR %s" % (o, type(e).__name__))
    return " ".join(row)


def test_print():
    out = []
    adult = dict(is_parent=True, is_claimant_or_partner=True)
    child = dict(is_parent=False, is_claimant_or_partner=False, employment_income=0)
    for flag in (False, True):
        for q in (0, 1, 2, 4, None):
            u = dict(would_claim_uc=False, uc_childcare_element=0, WTC_childcare_element=0)
            if q is not None:
                u["tax_free_childcare_eligible_declaration_periods"] = q
            c = dict(child, age=13, date_of_birth=20130505, childcare_expenses=5200, dla_sc_category="MIDDLE")
            if flag:
                c["is_disabled_for_benefits"] = True
            p = dict(adult, age=39, employment_income=14000, hours_worked=1900, childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
            out.append("ZZ student flag=%s q=%s %s" % (flag, q, run(2026, "LONDON", {"p": p, "c": c}, u)))
    for y in (2022, 2023, 2024):
        p = dict(adult, age=39, employment_income=60000, hours_worked=1900, childcare_grant_full_time_student=False)
        a = dict(child, age=y - 2011, date_of_birth=20110505, childcare_expenses=20000, dla_sc_category="MIDDLE")
        b = dict(child, age=y - 2016, date_of_birth=20160901, childcare_expenses=20000)
        out.append("ZZ cost-of-living %d %s" % (y, run(y, "SCOTLAND", {"p": p, "a": a, "b": b}, dict(would_claim_uc=True))))
    p = dict(adult, age=39, employment_income=47050, hours_worked=1900, childcare_grant_full_time_student=False)
    r = dict(adult, age=37, employment_income=14000)
    c = dict(child, age=6, date_of_birth=20200901, childcare_expenses=12000, dla_m_category="LOWER")
    out.append("ZZ winter 2026 %s" % run(2026, "SCOTLAND", {"p": p, "r": r, "c": c}, dict(would_claim_uc=True)))
    raise AssertionError("\n" + "\n".join(out))
