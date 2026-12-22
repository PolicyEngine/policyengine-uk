from policyengine_uk.model_api import *
from policyengine_uk.utils.creative_reliefs import (
    is_cultural_type,
    is_expenditure_credit_type,
)


class firm_creative_qualifying_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm creative relief qualifying expenditure"
    documentation = (
        "UK core expenditure on the firm's production, but no more than 80% "
        "of its core expenditure: the base of the Audio-Visual and Video "
        "Games Expenditure Credits (CTA 2009 s.1179CA steps 1 to 3) and of "
        "the theatre, orchestra and museums and galleries additional "
        "deduction (s.1217J, s.1217RE, s.1218ZCF). Nil unless the firm is a "
        "company, the relief is modelled in the year (expenditure credits "
        "from 2027-28, cultural reliefs from 2025-26) and UK core "
        "expenditure is at least 10% of core expenditure. For an independent "
        "film, no more than £15m of core expenditure counts, UK expenditure "
        "first (s.1179DR(2)), after the 10% test. The law works on "
        "expenditure to date less what earlier claims used; the model uses "
        "the year's expenditure, which can only give less than the law when "
        "the UK share changes from year to year."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179CA",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179DR",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1179DO",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217J",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.creative_reliefs
        relief_type = firm("firm_creative_relief_type", period)
        types = relief_type.possible_values
        legal_form = firm("firm_legal_form", period)
        is_company = legal_form == legal_form.possible_values.COMPANY
        modelled = (
            is_expenditure_credit_type(relief_type) & p.expenditure_credit.in_effect
        ) | (is_cultural_type(relief_type) & p.cultural.in_effect)
        core = max_(firm("firm_creative_core_expenditure", period), 0)
        uk = min_(max_(firm("firm_creative_uk_core_expenditure", period), 0), core)
        meets_uk_condition = (core > 0) & (uk >= p.minimum_uk_share * core)
        independent = relief_type == types.INDEPENDENT_FILM
        cap = p.expenditure_credit.independent_film_core_expenditure_cap
        core_counted = where(independent, min_(core, cap), core)
        uk_counted = where(independent, min_(uk, cap), uk)
        qualifying = min_(uk_counted, p.uk_expenditure_cap * core_counted)
        return where(modelled & is_company & meets_uk_condition, qualifying, 0)
