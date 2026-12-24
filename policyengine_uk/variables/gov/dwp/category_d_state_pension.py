from policyengine_uk.model_api import *
from policyengine_uk.utils.category_d_state_pension import assessed_category_d_mode
from policyengine_uk.utils.parameters import uk_fiscal_year_period


class category_d_state_pension(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Category D retirement pension"
    unit = GBP
    quantity_type = FLOW
    defined_for = "state_pension_use_assessed_category_d"
    documentation = (
        "The separate Category D balance for a complete externally assessed "
        "ordinary claim from 2026-27, using projected rates in later years. "
        "Great Britain and Northern Ireland have the same test and rate. "
        "The annual model reads age on 6 October; "
        "the external full-year conditions must additionally establish age 80 "
        "before the first payable week. A zero in reported mode identifies no "
        "separate D component and does not establish non-entitlement."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/78",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/78",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/2026/148/article/3/made",
        "https://www.legislation.gov.uk/uksi/2026/148/schedule/1/made",
    )

    def formula(person, period, parameters):
        assessed_category_d_mode(person, period)
        fiscal_start = str(uk_fiscal_year_period(period.start.year).start)
        p = parameters(fiscal_start).gov.dwp.state_pension.category_d
        qualifies = (
            person("category_d_state_pension_assessed_conditions_met", period)
            & (person("age", period) >= p.minimum_age)
            & (person("state_pension_age_date", period) < p.state_pension_age_before)
        )
        basic = max_(person("category_d_state_pension_assessed_basic", period), 0)
        balance = max_(p.amount * WEEKS_IN_YEAR - basic, 0)
        return where(qualifies, balance, 0)
