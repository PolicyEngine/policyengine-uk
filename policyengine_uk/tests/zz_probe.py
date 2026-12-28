from policyengine_uk import Simulation

D = "council_tax_reduction_tax_deduction"


def show(name, year, region, people, *variables, married=True, **home):
    names = [f"p{i}" for i in range(len(people))]
    sim = Simulation(situation={"people": {n: {k: {year: v} for k, v in p.items()} for n, p in zip(names, people)},
        "benunits": {"b": {"members": names, "is_married": {year: len(names) > 1 and married}}},
        "households": {"h": {"members": names, "region": {year: region}, "council_tax": {year: 2_000}, **{k: {year: v} for k, v in home.items()}}}})
    print(name, [(v[:45], [round(float(x), 2) for x in sim.calculate(v, year)]) for v in variables or (D, "council_tax_reduction")])


show("scottish couple", 2026, "SCOTLAND", [{"age": 69, "state_pension_reported": 12_700, "employment_income_before_lsr": 5_000, "property_income": 4_000}, {"age": 55, "private_pension_income": 13_738.86}])
english = {"age": 69, "state_pension_reported": 9_582, "employment_income_before_lsr": 5_000, "property_income": 5_969}
show("english couple", 2026, "NORTH_WEST", [english, {"age": 69, "private_pension_income": 13_639}])
show("english single", 2026, "NORTH_WEST", [english])
show("2027 PTA", 2027, "NORTH_WEST", [{"age": 68, "state_pension": 13_036, "savings_interest_income": 600}])
trader = {"age": 76, "state_pension_reported": 10_236, "employment_income_before_lsr": 6_500, "self_employment_income": 2_400}
show("trade couple", 2026, "NORTH_WEST", [trader, {"age": 76, "private_pension_income": 28_870, "dividend_income": 31_000}])
show("supplement", 2026, "SCOTLAND", [{"age": 72, "private_pension_income": 15_000, "employment_income_before_lsr": 5_000, "savings_interest_income": 5_000, "carers_allowance_supplement": 600}])
hb = ["housing_benefit_applicable_income", "legacy_means_test_deducted_income_tax", "council_tax_reduction_tax_deduction", "pension_credit_income", "housing_benefit"]
share = {"age": 72, "private_pension_income": 13_636, "part_2_capital_income": 600, "part_2_capital_income_in_private_pension": 600, "part_2_capital_value": 10_000}
rent = {"rent": 9_000, "tenure_type": "RENT_FROM_COUNCIL"}
show("hb share left out", 2027, "NORTH_WEST", [share], *hb, **rent)
show("hb share counted", 2027, "NORTH_WEST", [{**share, "part_2_capital_value": 10_001}], *hb, **rent)
show("hb no share", 2027, "NORTH_WEST", [{"age": 72, "private_pension_income": 13_036}], *hb, **rent)
show("refund", 2025, "NORTH_WEST", [{"age": 70, "employment_income_before_lsr": 200, "private_pension_income": 15_000, "income_tax_before_winter_fuel_payment_charge": -760}])
