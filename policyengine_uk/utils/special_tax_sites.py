"""Year gates for freeport and investment zone ("special tax site") reliefs.

Each relief runs in whole model years (April to March), from a first year to
a last year by site, because ordinary parameters are read at 30 April. In the
year a sunset date falls, the firm's inputs leave out what comes after it.
"""


def _site(firm, period):
    site = firm("firm_special_tax_site", period)
    return site, site != site.possible_values.NONE


def new_spend_and_hires_open(firm, period, parameters):
    """Whether new spend in the firm's site can get the site capital
    allowances, and employments starting now can get the NICs relief."""
    p = parameters(period).gov.hmrc.special_tax_sites
    site, has_site = _site(firm, period)
    year = period.start.year
    return has_site & (year >= p.first_year) & (year <= p.last_year[site])


def national_insurance_open(firm, period, parameters):
    """Whether the firm's site employees' earnings can be relieved this year:
    to the third year after the sunset year (NICA 2022 s.2(6))."""
    p = parameters(period).gov.hmrc.special_tax_sites
    site, has_site = _site(firm, period)
    year = period.start.year
    last = p.last_year[site] + p.national_insurance.years_after_sunset
    return has_site & (year >= p.national_insurance.first_year) & (year <= last)


def rates_relief_open(firm, period, parameters):
    """Whether the firm's site can have rates relief this year."""
    p = parameters(period).gov.hmrc.special_tax_sites.business_rates
    site, has_site = _site(firm, period)
    year = period.start.year
    return has_site & (year >= p.first_year[site]) & (year <= p.last_year[site])
