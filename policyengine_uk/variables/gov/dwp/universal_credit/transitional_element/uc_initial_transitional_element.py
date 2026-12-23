import numpy as np

from policyengine_uk.model_api import *


class uc_initial_transitional_element(Variable):
    value_type = float
    entity = BenUnit
    definition_period = MONTH
    unit = GBP
    label = "Initial Universal Credit transitional element in Great Britain"
    documentation = (
        "The initial element in pounds for the month the first assessment "
        "period starts. Enter the claim, start date and migration "
        "assessments under that calendar year. Check the inputs before "
        "interpreting zero. Omitted facts, facts for another year and a "
        "legacy amount equal to indicative UC all give zero. Only a "
        "QUALIFYING migration claim can receive the element. This separate "
        "amount leaves ordinary Universal Credit unchanged and excludes "
        "later periods."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/52",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/55",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/61",
    )

    def formula(benunit, period, parameters):
        year = period.this_year
        country = benunit.household("country", year)
        countries = country.possible_values
        gb_country = (
            (country == countries.ENGLAND)
            | (country == countries.SCOTLAND)
            | (country == countries.WALES)
        )
        # Country decides, as elsewhere in the model, so a known GB country
        # counts even where the finer region is unknown. When another
        # household supplies country, Core fills a missing one with England,
        # so a Northern Ireland region still rules out GB.
        region = benunit.household("region", year)
        gb = gb_country & (region != region.possible_values.NORTHERN_IRELAND)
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
            gb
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
