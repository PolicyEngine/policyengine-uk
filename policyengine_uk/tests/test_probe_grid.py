"""Made-up households: grids of amounts. Fails on purpose, to print them."""

from policyengine_uk.tests.test_probe_table import CAP, E6, EX, KNOWN, NOUC, PARENT, TC, ctc, line, show, sweep

MW = dict(statutory_maternity_pay_weeks=39)


def ints(tag, values):
    v = [f"{x:.0f}" for x in values]
    return [f"{tag}[{i}] " + ",".join(v[i : i + 50]) for i in range(0, len(v), 50)]


def test_g_smp_grid():
    """Low-paid mother, 39 weeks at 110.70. Pay of the partner by 500."""
    out = []
    for y in (2023, 2024):
        for home, region in (("E", "LONDON"), ("S", "SCOTLAND")):
            for claims in ("ctc", "both"):
                fams = {"n": [], "w": []}
                for pay in range(6000, 46000, 1000):
                    for tag, wk in (("n", {}), ("w", MW)):
                        a = dict(age=35, employment_income=pay, hours_worked=0 if claims == "ctc" else 1950, statutory_maternity_pay=0, child_tax_credit_reported=1, working_tax_credit_reported=int(claims == "both"), date_of_birth=0, is_parent=True)
                        m = dict(a, age=32, employment_income=0, hours_worked=0, statutory_maternity_pay=4317.30)
                        a["statutory_maternity_pay_weeks"] = -1
                        m["statutory_maternity_pay_weeks"] = -1
                        m.update(wk)
                        c = dict(a, employment_income=0, hours_worked=0, is_parent=False, statutory_maternity_pay_weeks=-1, child_tax_credit_reported=0, working_tax_credit_reported=0)
                        kids = [dict(c, age=2, date_of_birth=(y - 2) * 10000 + 331), dict(c, age=8, date_of_birth=(y - 8) * 10000 + 405), dict(c, age=0, date_of_birth=y * 10000 + 405)]
                        fams[tag].append(([a, m, *kids], dict(NOUC, would_claim_WTC=claims == "both"), {"region": region, "tenure_type": "OWNED_OUTRIGHT"}))
                for tag in ("n", "w"):
                    if tag == "w" and "statutory_maternity_pay_weeks" not in KNOWN:
                        continue
                    out += ints(f"{y}{home}{claims}{tag}", sweep(y, fams[tag], ("household_net_income",))[0])
    show(out)


def test_h_more():
    out = []
    own = {"region": "LONDON", "tenure_type": "OWNED_OUTRIGHT"}
    ks = [dict(age=8, date_of_birth=20160405), dict(age=10, date_of_birth=20140405), dict(age=0, date_of_birth=20250310)]
    ks = ks[:2]
    for tag, wk in (("six lone", {}), ("six lone w", dict(statutory_maternity_pay_weeks=6))):
        out.append(line(tag, 2024, [ctc(employment_income=24000, statutory_maternity_pay=3240, **wk), *ks], NOUC, own, TC))
    ha = {"region": "LONDON", "tenure_type": "RENT_FROM_HA"}
    fam = [dict(age=35, care_hours=35, carers_allowance_reported=3229.20, income_support_reported=1, child_tax_credit_reported=1, housing_benefit_reported=1)] + [dict(age=a) for a in (3, 4, 5, 6, 7)]
    for r in (9000, 26000, 31200):
        for spec in (False, True):
            out.append(line(f"HBfam2015 r{r} s{int(spec)}", 2015, fam, dict(would_claim_uc=False, in_specified_or_temporary_accommodation=spec), dict(ha, rent=r), CAP + ("child_tax_credit",)))
    nc = [dict(fam[0], care_hours=0, carers_allowance_reported=0)] + fam[1:]
    out.append(line("HBfam2015 nocarer r31200 s1", 2015, nc, dict(would_claim_uc=False, in_specified_or_temporary_accommodation=True), dict(ha, rent=31200), CAP + ("child_tax_credit",)))
    out.append(line("UCfam2015 r9000", 2015, [dict(age=35, care_hours=35, carers_allowance_reported=3229.20)] + fam[1:], dict(would_claim_uc=True), dict(ha, rent=9000), CAP))
    # the website's own questions, with caring left unsaid
    out.append(line("plain2015", 2015, [dict(age=35)] + fam[1:], {}, {"region": "LONDON"}, CAP))
    p = dict(age=34, is_parent=True)
    lv = dict(tax_free_childcare_qualifying_temporary_absence=True)
    for tag, c in (("dflt", {}), ("notfor", dict(is_child_parental_leave_is_for=False))):
        out.append(line(f"baby1015 {tag}", 2026, [dict(p, employment_income=9200, **lv), dict(age=0, date_of_birth=20251015, **c)], dict(would_claim_uc=False), own, E6))
    out.append(line("ssp2026a1", 2026, [dict(p, employment_income=4500, statutory_sick_pay=500), dict(age=1, date_of_birth=20250110)], dict(would_claim_uc=False), own, E6))
    out.append(line("ssp2026a1flag", 2026, [dict(p, employment_income=4500, statutory_sick_pay=500, **lv), dict(age=1, date_of_birth=20250110)], dict(would_claim_uc=False), own, E6))
    out.append(line("start2017a3 b20131101", 2017, [dict(p, self_employment_income=1800, tax_free_childcare_self_employment_start_up_period=True), dict(age=3, date_of_birth=20131101)], dict(would_claim_uc=False), own, E6))
    out.append(line("lone2024 b20210401", 2024, [PARENT, dict(age=3, date_of_birth=20210401)], outputs=EX))
    show(out)


def test_i_births():
    """Extended and universal hours by date of birth, zero targeted given."""
    out = []
    for y in (2017, 2024, 2025, 2026):
        rows = [(by, m) for by in range(y - 5, y + 1) for m in range(1, 13)]
        fam = []
        for by, m in rows:
            age = y - by - (m >= 11)
            if not 0 <= age <= 4:
                continue
            z = dict(targeted_childcare_entitlement=0)
            a = dict(PARENT, date_of_birth=(y - 35) * 10000 + 601, **z)
            c = dict(age=age, date_of_birth=by * 10000 + m * 100 + 1, employment_income=0, is_parent=False, **z)
            fam.append(([a, c], {}, {"region": "LONDON"}))
        u, e = sweep(y, fam, ("universal_childcare_entitlement", "extended_childcare_entitlement"))
        out += ints(f"{y}u", u) + ints(f"{y}e", e)
        for people, _, _ in fam:
            for q in people:
                q.pop("targeted_childcare_entitlement")
        u, e = sweep(y, fam, ("universal_childcare_entitlement", "extended_childcare_entitlement"))
        out += ints(f"{y}U", u) + ints(f"{y}E", e)
    show(out)
