from policyengine_uk.system import system


def test_reported_values_explain_first_uncertain_review():
    for kind in ("residential", "non_residential"):
        name = f"new_{kind}_lease_rent_net_present_value_reported"
        guidance = system.variables[name].documentation
        assert "paragraph 7A" in guidance
        assert "three months" in guidance
        assert "review date" in guidance
