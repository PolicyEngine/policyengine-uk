def in_receipt_for_housing_benefit(benunit, period, parameters, *, guarantee):
    """Include awards withheld solely under Pension Credit's small-award rule."""
    component = (
        "in_receipt_of_guarantee_credit"
        if guarantee
        else "in_receipt_of_savings_credit_only"
    )
    receipt = benunit(component, period)
    withheld = benunit("pension_credit_withheld_for_small_award", period)
    if not withheld.any():
        return receipt

    # Regulation 2(5) uses the award that would be paid but for regulation 13.
    # A frozen award follows the baseline's component.
    baseline = benunit.simulation.baseline
    if parameters(period).gov.contrib.freeze_pension_credit and baseline is not None:
        benunit = baseline.populations["benunit"]
    has_guarantee_credit = benunit("guarantee_credit", period) > 0
    return receipt | (withheld & (has_guarantee_credit == guarantee))
