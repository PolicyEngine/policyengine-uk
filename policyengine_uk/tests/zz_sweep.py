import json, os, re, sys
from multiprocessing import Pool

YEARS = range(*map(int, (os.environ.get("ZZ_YEARS") or "2010,2036").split(",")))
AREAS = [("ENGLAND", "MERTON"), ("ENGLAND", "NEWHAM"), ("ENGLAND", "OXFORD"), ("ENGLAND", "LEEDS"),
         ("SCOTLAND", "CITY_OF_EDINBURGH"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")]
A = dict(is_claimant_or_partner=True)
OWN = dict(A, council_tax_reduction_liable_person=True)
LODGER = dict(A, age=26, employment_income=25220, weekly_hours=35, pays_rent_to_householder=True, householder_rent_agreement_type="COMMERCIAL")
LEAVER = dict(age=18, is_claimant_or_partner=False, is_before_child_benefit_terminal_date=True, current_education="NOT_IN_EDUCATION")
KINDS = {
    "two adults": [[dict(age=45, is_household_head=True)], [dict(age=25)]],
    "one family": [[dict(age=45, is_household_head=True), dict(age=44, is_claimant_or_partner=True), dict(LEAVER)]],
    "student tenants, lodger": [[dict(A, age=45, is_household_head=True, in_HE=True)], [dict(A, age=40, in_HE=True), "R"], [LODGER]],
    "student of 70, lodger": [[dict(A, age=70, is_household_head=True, in_HE=True)], [dict(A, age=70, in_HE=True), "R"], [LODGER]],
    "lodger in head's unit": [[dict(age=52, is_household_head=True, is_claimant_or_partner=False), LODGER], [dict(A, age=42), "R"]],
    "claiming leaver in training": [[dict(OWN, age=45, is_household_head=True)], [dict(OWN, age=43), dict(LEAVER, is_in_approved_training=True)], [dict(A, age=71), "R"]],
    "student's leaver": [[dict(A, age=45, is_household_head=True)], [dict(A, age=43, in_HE=True), dict(LEAVER, is_in_approved_training=True), "R"]],
    "interests": [[dict(A, age=48, is_household_head=True, council_tax_resident_interest="FREEHOLDER"), dict(A, age=46, council_tax_resident_interest="FREEHOLDER")],
                  [dict(A, age=38, council_tax_resident_interest="FREEHOLDER")], [dict(A, age=24, employment_income=28600, weekly_hours=16, council_tax_resident_interest="RESIDENT_ONLY"), "H"]],
}


def one(job):
    import warnings; warnings.filterwarnings("ignore")
    from policyengine_uk import Simulation
    from policyengine_uk.system import system
    (country, council), kind = job
    known = system.variables
    dated = lambda d: {k: {y: v for y in YEARS} for k, v in d.items() if k in known}
    people, units = {}, {}
    for f, unit in enumerate(KINDS[kind]):
        names = []
        extra = dict(would_claim_uc=False, would_claim_child_benefit=False, would_claim_council_tax_reduction=True)
        for i, p in enumerate(unit):
            if p == "R": extra["liable_for_share_of_household_rent"] = True; continue
            if p == "H": extra["non_dependant_normally_resides_with"] = "HOUSEHOLD_HEAD_FAMILY"; continue
            names.append(f"p{f}{i}"); people[names[-1]] = dated(p)
        units[f"u{f}"] = dict(members=names, **dated(extra))
    sit = dict(people=people, benunits=units, households=dict(h=dict(members=list(people), **dated(dict(country=country, local_authority=council, council_tax=1800, rent=7200, savings=0)))))
    out = {}
    names = sorted(n for n in known if "council_tax_reduction" in n or n in EXTRA)
    for v in names:
        for y in YEARS:
            try:
                sim = one.sims.setdefault(job, None) or Simulation(situation=sit); one.sims[job] = sim
                x = sim.calculate(v, y)
                out[f"{v}|{y}"] = [getattr(e, "name", None) or (float(e) if not isinstance(e, str) else e) for e in x]
            except Exception as e:
                out[f"{v}|{y}"] = "STOP " + (re.search(r"parameter '?([^' ]+)", str(e)) or [0, repr(e)[:200]])[1]
    one.sims.clear()
    return f"{council}|{kind}", out


one.sims = {}
EXTRA = {"housing_benefit", "housing_benefit_non_dep_deductions", "household_net_income", "household_benefits", "council_tax_benefit", "universal_credit", "uc_non_dependants_counted", "hbai_household_net_income", "gov_spending", "is_benefit_unit_non_dependant_for_legacy_benefits", "non_dependant_normally_resides_with"}
if __name__ == "__main__":
    jobs = [(a, k) for a in AREAS for k in KINDS]
    with Pool(2) as pool:
        res = dict(pool.imap_unordered(one, jobs))
    json.dump(res, open(sys.argv[1], "w"))
