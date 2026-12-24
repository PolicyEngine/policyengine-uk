def test_count():
    from policyengine_uk import CountryTaxBenefitSystem

    docs = [v.documentation for v in CountryTaxBenefitSystem().variables.values()]
    text = [d for d in docs if isinstance(d, str)]
    assert (len(text), sum(not d.strip().endswith(".") for d in text)) == (1312, 96)
