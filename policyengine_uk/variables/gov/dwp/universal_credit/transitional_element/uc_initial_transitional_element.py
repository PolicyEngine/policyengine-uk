import numpy as np

from policyengine_uk.model_api import *


class uc_initial_transitional_element(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    unit = GBP
    label = "Initial Universal Credit transitional element"
    documentation = (
        "The initial element in pounds for the month the first assessment "
        "period starts. Enter the claim, start date and migration "
        "assessments under that calendar year. Check the inputs before "
        "interpreting zero. Omitted facts, facts for another year and a "
        "legacy amount equal to indicative UC all give zero. Only a "
        "QUALIFYING migration claim can receive the element. This separate "
        "amount leaves ordinary Universal Credit unchanged and excludes "
        "later periods, which uc_transitional_element adds."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/52",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/61",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/53",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/56",
    )

    def formula(benunit, period, parameters):
        year = period.this_year
        # The Northern Ireland rules match Great Britain's: SR 2016/226 regs 53
        # and 56, in force on the same day. A household with no known country
        # has no element.
        country = benunit.household("country", year)
        region = benunit.household("region", year)
        in_uk = (country != country.possible_values.UNKNOWN) | (
            region == region.possible_values.NORTHERN_IRELAND
        )
        start = benunit("uc_migration_first_assessment_start", year)
        p = parameters(period).gov.dwp.universal_credit.elements
        first_period = (start >= np.datetime64(date(*p.transitional_start_date))) & (
            start.astype("datetime64[M]") == np.datetime64(str(period.start), "M")
        )

        # These are snapshots of assessed monthly amounts, not annual flows.
        # Recover the supplied pennies before subtracting float32 inputs.
        def assessment(name):
            return np.round(benunit(name, year).astype(np.float64), 2)

        legacy = assessment("uc_migration_total_legacy_amount")
        indicative = assessment("uc_migration_indicative_amount")
        maximum = assessment("uc_migration_maximum_amount")
        deduction = assessment("uc_migration_income_deduction")

        # Reg 52 requires a strict excess even when indicative UC is nil.
        claim = benunit("uc_migration_claim", year)
        qualifies = (
            in_uk
            & first_period
            & (claim == claim.possible_values.QUALIFYING)
            & np.isfinite(legacy)
            & (legacy > indicative)
            & (indicative >= 0)
        )
        # Only reg 55(1)(b) needs both extra facts. A cap can also cause
        # a nil award, with no income deduction above the maximum.
        has_detail = (
            np.isfinite(maximum)
            & (maximum >= 0)
            & np.isfinite(deduction)
            & (deduction >= 0)
        )
        excess = max_(deduction - maximum, 0)
        initial = where(indicative > 0, legacy - indicative, legacy + excess)
        return where(qualifies & ((indicative > 0) | has_detail), initial, 0)
