from policyengine_uk import Simulation

S = dict(age=40, is_parent=True, current_education="TERTIARY", maintenance_loan_in_higher_education=True, childcare_grant_full_time_student=True)
S28 = {**S, "age": 28}
S24 = {**S, "age": 24}
C = dict(age=5, childcare_expenses=15000)
T = dict(age=17, current_education="UPPER_SECONDARY", employment_income=12000)
P = dict(age=30, is_parent=True)
R = {
    "r1 ssp": ([S, C, {**T, "statutory_sick_pay": 1000}], {}, 8107.24),
    "r1 ssp entered ni": ([S, C, {**T, "statutory_sick_pay": 1000, "national_insurance": 34.40}], {}, 8107.24),
    "r1 ssp entered ni and tax": ([S, C, {**T, "statutory_sick_pay": 1000, "national_insurance": 34.40, "income_tax": 86}], {}, 8107.24),
    "r1 esa entered tax 100": ([S, C, {**T, "esa_contrib_reported": 2000, "income_tax": 100}], {}, 8107.24),
    "r2 maintenance paid": ([S, C, {**T, "maintenance_expenses": 1000}], {}, 8107.24),
    "r3 class 3 nil": ([S, C, {**T, "age": 19}], {}, 8107.24),
    "r3 class 3 500": ([S, C, {**T, "age": 19, "ni_class_3": 500}], {}, 8107.24),
    "r4 alone": ([{**S, "adult_dependants_grant_other_adult_income": 12000}, C], {}, 10380.24),
    "r4 both": ([{**S, "adult_dependants_grant_other_adult_income": 12000, "adult_dependants_grant_has_other_adult_dependant": True}, C], {}, 8107.24),
    "b1 spouse 26000": ([S28, {**P, "employment_income": 26000}, dict(age=3, childcare_expenses=6000), dict(age=5, childcare_expenses=6000)], {}, 2914.48),
    "b2 div 24000": ([{**S28, "dividend_income": 24000}, dict(age=4, childcare_expenses=10000)], {}, 8500),
    "b3 teen": ([S, C, T], {}, 8107.24),
    "b4 div 24000 spouse 22000": ([{**S28, "dividend_income": 24000}, {**P, "employment_income": 22000}, C], {}, 0),
    "b5 partner 12000 costs 5000": ([S28, {**P, "employment_income": 12000}, dict(age=5, childcare_expenses=5000)], {}, 4250),
    "b6 div 50000": ([{**S28, "dividend_income": 50000}, dict(age=5, childcare_expenses=12000)], {}, 10200),
    "b7 aged 24 unmarried partner 22000": ([S24, {**P, "age": 25, "employment_income": 22000}, C], {"is_married": False}, 10380.24),
    "b8 aged 25 unmarried partner 12000": ([{**S24, "age": 25}, {**P, "age": 25, "employment_income": 12000}, C], {"is_married": False}, 8107.24),
    "e1 other adult 20107.23": ([{**S, "adult_dependants_grant_other_adult_income": 20107.23, "adult_dependants_grant_has_other_adult_dependant": True}, C], {}, 0.01),
    "e2 child savings 20107.23 isa": ([S, C, {**T, "employment_income": 0, "tax_free_savings_income": 20107.23}], {}, 0.01),
    "e3 child isa 20107.24": ([S, C, {**T, "employment_income": 0, "tax_free_savings_income": 20107.24}], {}, 0),
    "e4 child isa 9727": ([S, {**C, "childcare_expenses": 20000}, {**T, "employment_income": 0, "tax_free_savings_income": 9727}], {}, 10380.24),
    "e5 child isa 9727.01": ([S, {**C, "childcare_expenses": 20000}, {**T, "employment_income": 0, "tax_free_savings_income": 9727.01}], {}, 10380.23),
    "n1 child negative trade": ([S, C, {**T, "self_employment_income": -3000}], {}, 8107.24),
    "n2 child negative property misc": ([S, C, {**T, "property_income": -500, "miscellaneous_income": -500}], {}, 8107.24),
    "n3 negative ssp": ([S, C, {**T, "statutory_sick_pay": -500}], {}, 8107.24),
    "n4 negative entered tax": ([S, C, {**T, "income_tax": -50, "national_insurance": -5}], {}, 8107.24),
    "n5 entered zero tax with ssp": ([S, C, {**T, "statutory_sick_pay": 1000, "income_tax": 0, "national_insurance": 0}], {}, 8107.24),
    "n6 trading loss": ([S, C, {**T, "trading_loss": 700}], {}, 8107.24),
}


def build(people, benunit=None, country="ENGLAND", year=2026, **kw):
    ids = [f"p{i}" for i in range(len(people))]
    return Simulation(situation=dict(
        people={n: {k: {year: v} for k, v in p.items()} for n, p in zip(ids, people)},
        benunits=dict(b=dict(members=ids, **{k: {year: v} for k, v in (benunit or {}).items()})),
        households=dict(h=dict(members=ids, country={year: country}))), **kw)


def test_households():
    out = []
    for name, (people, benunit, should) in R.items():
        s = build(people, benunit)
        got = float(s.calculate("childcare_grant", 2026)[0])
        kids = "-"
        try:
            kids = ",".join(f"{x:.2f}" for x in s.calculate("student_support_child_net_income", 2026))
        except Exception:
            pass
        flag = "" if abs(got - should) < 0.005 else "   <<<<<<"
        out.append(f"{name}: {got:.2f} should {should:.2f} children {kids}{flag}")
    raise AssertionError("\n" + "\n".join(out))
