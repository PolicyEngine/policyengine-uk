from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country
from policyengine_uk.variables.household.demographic.locations import LocalAuthority

# Scheme selection takes has_pensioner per claim: whether the applicant's own
# family is a pensioner for Council Tax Reduction (council_tax_reduction_pensioner).


def is_england_pensioner_scheme(country, has_pensioner):
    return (country == Country.ENGLAND) & has_pensioner


def is_scotland_scheme(country):
    return country == Country.SCOTLAND


def uses_pre_2022_scottish_ctr(benunit, period, parameters):
    scotland = is_scotland_scheme(benunit.household("country", period))
    p = parameters(period).gov.local_authorities.scotland.council_tax_reduction
    return scotland & (not p.working_age.in_effect)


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


def uses_pre_appendix_3_oxford_ctr(benunit, period, parameters):
    household = benunit.household
    oxford = is_oxford_area(
        household("local_authority", period), household("country", period)
    )
    if not oxford.any():
        return oxford
    ctr = parameters(period).gov.local_authorities.oxford.council_tax_reduction
    return (
        (not ctr.universal_credit.in_effect)
        & oxford
        & ~benunit("council_tax_reduction_pensioner", period)
    )


def counts_floor_in_universal_credit_income(benunit, period):
    """Whether the council's scheme takes the Secretary of State's income
    figure for an award of Universal Credit, minimum income floor included
    (WSI 2013/3029 Sch 6 para 9; Default Scheme, SI 2012/2886 Sch para 37)."""
    area = benunit.household("local_authority", period)
    country = benunit.household("country", period)
    return (
        is_wales_scheme(country)
        | is_merton_area(area, country)
        | is_newham_area(area, country)
        | is_westminster_area(area, country)
        | is_kingston_upon_thames_area(area, country)
    )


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
