"""Carer awards treated as paid for a couple's severe disability premium."""

import numpy as np

from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.demographic.is_cared_for_by_carer_benefit_recipient import (
    match_paid_carers,
)


def stopped_carers(person, period):
    """The caller establishes entitlement for the year and the stay over 28 days."""
    return person(
        "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
        period,
    )


def gb_legacy_stopped_carers(person, period):
    """SI 1987/1967 Sch 2 para 13(3A)(b) and SI 2008/794 Sch 4 para 6(5)(b)."""
    stopped = stopped_carers(person, period)
    if not stopped.any():
        return stopped
    country = person.household("country", period)
    countries = country.possible_values
    gb = (
        (country == countries.ENGLAND)
        | (country == countries.WALES)
        | (country == countries.SCOTLAND)
    )
    # SI 2015/1754 regs 14 and 19, SI 2023/1218 arts 5 and 19.
    benefit = person("carer_benefit_for_caring_for_this_person", period)
    if period.start.year < 2024:
        stopped = stopped & (benefit != benefit.possible_values.CARER_SUPPORT_PAYMENT)
    if period.start.year < 2016:
        stopped = stopped & (
            benefit != benefit.possible_values.UNIVERSAL_CREDIT_CARER_ELEMENT
        )
    return stopped & gb & person("is_claimant_or_partner", period)


def with_stopped_carers(family, period, stopped, actual):
    """Keep supplied links. Only rematch within claims with their own patient."""
    person = family.members
    if not stopped.any():
        return actual
    if is_supplied_input(
        person, "is_cared_for_by_carer_benefit_recipient", period, actual
    ):
        return actual | stopped
    return np.where(
        family.project(family.any(stopped)),
        stopped | match_paid_carers(person, period, left_out=stopped),
        actual,
    )
