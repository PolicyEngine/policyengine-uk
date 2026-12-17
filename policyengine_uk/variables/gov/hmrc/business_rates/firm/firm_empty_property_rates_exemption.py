from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    bills_before_other_reliefs,
    characteristics,
    property_values,
    total_over_properties,
)


class firm_empty_property_rates_exemption(Variable):
    value_type = float
    entity = Firm
    label = "Empty property rates exemption of the firm"
    documentation = (
        "England and Wales: an unoccupied property pays no rates for its "
        "first 3 months empty (6 for a qualifying industrial property, "
        "firm_is_industrial_property), then full rates. The model "
        "treats an unoccupied property as empty throughout the year, so the "
        "exemption is the bill after any transitional cap times the months of the exemption period "
        "left at the start of the year (after firm_months_empty) over 12. "
        "Property with rateable value below a threshold is exempt for the "
        "whole year while empty (reg 4(g)): £2,900 in England from 2017-18 "
        "and £2,600 in Wales from 2011-12 (WSI 2011/197), with other amounts "
        "before, in the parameters. It is tested on each "
        "property where firm_largest_property_rateable_value is given. The "
        "reoccupation rule in reg 5 and the other unoccupied property "
        "exemptions (listed buildings, charity next use and others) are not "
        "modelled. Scotland and Northern Ireland have their own rules and "
        "are not covered here."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/386/regulation/4",
        "https://www.legislation.gov.uk/wsi/2008/2499/regulation/4",
    )

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        england = rates.reliefs.empty_property
        wales = rates.wales.empty_property
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        bills = bills_before_other_reliefs(firm, period, parameters)
        months_already_empty = firm("firm_months_empty", period)
        exempt_months = where(facts.wales, wales.exempt_months, england.exempt_months)
        industrial_exempt_months = where(
            facts.wales,
            wales.industrial_exempt_months,
            england.industrial_exempt_months,
        )
        exemption_months = where(
            facts.industrial, industrial_exempt_months, exempt_months
        )
        exempt_months_this_year = clip(
            exemption_months - months_already_empty, 0, MONTHS_IN_YEAR
        )
        small_property_threshold = where(
            facts.wales,
            wales.small_property_threshold,
            england.small_property_threshold,
        )
        small = values < small_property_threshold
        exempt_months_this_year = where(small, MONTHS_IN_YEAR, exempt_months_this_year)
        exempt = total_over_properties(
            facts, bills * exempt_months_this_year / MONTHS_IN_YEAR
        )
        in_scope = facts.england | facts.wales
        return where(facts.occupied | ~in_scope, 0, exempt)
