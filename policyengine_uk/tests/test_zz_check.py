from policyengine_uk import Simulation


def test_family():
    out = []
    for y in (2022, 2023):
        for d in (False, True):
            P = {"a": {"age": {y: 40}, "employment_income": {y: 30000}, "is_full_year_category_a_director": {y: d}}, "c": {"age": {y: 6}}, "e": {"age": {y: 3}}}
            s = Simulation(situation=dict(people=P, benunits={"u": {"members": list(P), "would_claim_uc": {y: True}}}, households={"h": {"members": list(P), "region": {y: "LONDON"}, "rent": {y: 15000}, "tenure_type": {y: "RENT_PRIVATELY"}}}))
            out.append((y, d, round(float(s.calculate("universal_credit", y)[0]), 2), round(float(s.calculate("ni_class_1_employee", y)[0]), 2)))
    raise AssertionError("SUMMARY " + str(out))
