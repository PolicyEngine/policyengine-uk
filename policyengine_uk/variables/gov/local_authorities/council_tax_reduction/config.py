from policyengine_core.periods import instant

from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country
from policyengine_uk.variables.household.demographic.locations import LocalAuthority

# Scheme selection takes has_pensioner per claim: whether the applicant's own
# family is a pensioner for Council Tax Reduction (council_tax_reduction_pensioner).


def wales_ctr_scheme_parameters(parameters, period):
    """Read Welsh rates for the start of the period or the scheme's annual label.

    A bare year represents the scheme beginning in April of that year. Sample
    30 April, as for other fiscal-year amounts. Read a rolling year at its
    start. WSI 2026/13 regulation 1(3) applies the uprating from 1 April.
    """
    start = period.start
    if start.month == 1 and start.day == 1:
        start = instant(f"{start.year}-04-30")
    return parameters(start).gov.local_authorities.wales.council_tax_reduction


def is_england_pensioner_scheme(country, has_pensioner):
    return (country == Country.ENGLAND) & has_pensioner


def is_scotland_scheme(country):
    return country == Country.SCOTLAND


def is_wales_scheme(country):
    return country == Country.WALES


def is_merton(local_authority):
    return local_authority == LocalAuthority.MERTON


def is_merton_area(local_authority, country):
    return (country == Country.ENGLAND) & is_merton(local_authority)


def is_merton_working_age(local_authority, country, has_pensioner):
    return is_merton_area(local_authority, country) & ~has_pensioner


def is_kingston_upon_thames(local_authority):
    return local_authority == LocalAuthority.KINGSTON_UPON_THAMES


def is_kingston_upon_thames_area(local_authority, country):
    return (country == Country.ENGLAND) & is_kingston_upon_thames(local_authority)


def is_kingston_upon_thames_working_age(local_authority, country, has_pensioner):
    return is_kingston_upon_thames_area(local_authority, country) & ~has_pensioner


def is_newham(local_authority):
    return local_authority == LocalAuthority.NEWHAM


def is_newham_area(local_authority, country):
    return (country == Country.ENGLAND) & is_newham(local_authority)


def is_newham_working_age(local_authority, country, has_pensioner):
    return is_newham_area(local_authority, country) & ~has_pensioner


def is_westminster(local_authority):
    return local_authority == LocalAuthority.WESTMINSTER


def is_westminster_area(local_authority, country):
    return (country == Country.ENGLAND) & is_westminster(local_authority)


def is_westminster_working_age(local_authority, country, has_pensioner):
    return is_westminster_area(local_authority, country) & ~has_pensioner


def is_oxford(local_authority):
    return local_authority == LocalAuthority.OXFORD


def is_oxford_area(local_authority, country):
    return (country == Country.ENGLAND) & is_oxford(local_authority)


def is_oxford_working_age(local_authority, country, has_pensioner):
    return is_oxford_area(local_authority, country) & ~has_pensioner


def is_supported_scheme(country, has_pensioner, local_authority):
    return (
        is_england_pensioner_scheme(country, has_pensioner)
        | is_scotland_scheme(country)
        | is_wales_scheme(country)
        | is_merton_working_age(local_authority, country, has_pensioner)
        | is_kingston_upon_thames_working_age(local_authority, country, has_pensioner)
        | is_newham_working_age(local_authority, country, has_pensioner)
        | is_westminster_working_age(local_authority, country, has_pensioner)
        | is_oxford_working_age(local_authority, country, has_pensioner)
    )
