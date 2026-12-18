"""Year gates and employer NICs relief for freeport and investment zone
("special tax site") reliefs.

Each relief runs in whole model years (April to March), from a first year to
a last year by site, because ordinary parameters are read at 30 April. In the
year a site is designated or a sunset date falls, the firm's inputs leave out
what comes before or after it.
"""

from policyengine_core.model_api import max_, min_, where


def _site(firm, period):
    site = firm("firm_special_tax_site", period)
    return site, site != site.possible_values.NONE


def new_spend_and_hires_open(firm, period, parameters):
    """Whether new spend in the firm's site can get the site capital
    allowances: from the year the first site of its kind was designated to
    the year of its sunset date."""
    p = parameters(period).gov.hmrc.special_tax_sites
    site, has_site = _site(firm, period)
    year = period.start.year
    return has_site & (year >= p.first_year[site]) & (year <= p.last_year[site])


def national_insurance_open(firm, period, rules, year):
    """Whether site employees' earnings can be relieved in ``year`` under
    ``rules`` (the parameters at an instant): from 2022-23, or the year the
    first site of its kind was designated if later, to the third year after
    its sunset year (NICA 2022 s.2(1)(a) and (6))."""
    p = rules.gov.hmrc.special_tax_sites
    site, has_site = _site(firm, period)
    first = max_(p.national_insurance.first_year, p.first_year[site])
    last = p.last_year[site] + p.national_insurance.years_after_sunset
    return has_site & (year >= first) & (year <= last)


def special_tax_site_zero_rated_earnings(firm, period, rules, year):
    """Earnings of eligible site employees in ``period`` between the
    secondary threshold and the site upper secondary threshold, under
    ``rules`` and the year gate of ``year``."""
    from policyengine_uk.utils.firm_employer_ni import secondary_threshold

    upper = (
        rules.gov.hmrc.special_tax_sites.national_insurance.upper_secondary_threshold
    )
    lower = secondary_threshold(rules)
    employees = max_(firm("firm_special_tax_site_employees", period), 0).astype(float)
    pay = max_(firm("firm_special_tax_site_paybill", period), 0)
    zero_rated = max_(min_(pay, employees * upper) - employees * lower, 0)
    eligible = national_insurance_open(firm, period, rules, year) & ~firm(
        "firm_is_public_body", period
    )
    return where(eligible, zero_rated, 0)


def rates_relief_open(firm, period, parameters):
    """Whether the firm's site can have rates relief this year: from the year
    the first site of its kind was designated to 5 years after its last start
    date."""
    p = parameters(period).gov.hmrc.special_tax_sites
    site, has_site = _site(firm, period)
    year = period.start.year
    return (
        has_site
        & (year >= p.first_year[site])
        & (year <= p.business_rates.last_year[site])
    )
