from policyengine_uk import CountryTaxBenefitSystem


def test_first_treatment_documentation_distinguishes_law_from_model_default():
    variable = CountryTaxBenefitSystem().get_variable(
        "uc_non_dependant_first_treated_by"
    )
    documentation = variable.documentation
    assert (
        "Paragraph 9(2)(f) excludes a person already treated as a non-dependant "
        "in the claim of another person liable for the same accommodation."
    ) in documentation
    assert (
        "the model's default order is the household head's family, "
        "then the first eligible sharer in input order."
    ) in documentation
