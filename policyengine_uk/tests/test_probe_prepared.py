from policyengine_uk import Simulation

def test_list_parameter():
    s = {"people": {"a": {"age": {"2026": 40}, "employment_income": {"2026": 30000}}}}
    first = Simulation(situation=s)
    out = [f"tax {first.calculate('income_tax', 2026)}"]
    node = first.tax_benefit_system.parameters.get_child("gov.hmrc.income_tax.step_5_tax_components")
    kept = [list(p.value) for p in node.values_list]
    out.append(str(kept)[:300])
    for p in node.values_list: p.value.clear()
    out.append(f"later simulation {Simulation(situation=s).calculate('income_tax', 2026)}")
    raise AssertionError(" | ".join(out))
