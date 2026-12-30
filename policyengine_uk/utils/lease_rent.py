"""The net present value of the rent payable over the term of a lease."""

import numpy as np


def lease_rent_net_present_value(annual_rent, term, discount_rate):
    """Sum each year's rent over the term, discounted to the grant.

    The rent for year i of the term counts as annual_rent / (1 + discount_rate) ** i
    (Finance Act 2003 schedule 5 paragraph 3; Land and Buildings Transaction Tax
    (Scotland) Act 2013 schedule 19 paragraph 6; Land Transaction Tax and
    Anti-avoidance of Devolved Taxes (Wales) Act 2017 schedule 6 paragraph 31).
    A term that ends part way through a year has that share of the annual rent
    payable in its last year.

    Every year has the same rent here. Under a lease whose rent changes, the law
    may count another rent than the one due: see the reported inputs.
    """
    term = np.maximum(np.asarray(term, dtype=float), 0)
    if discount_rate == 0:
        return annual_rent * term
    whole_years = np.floor(term)
    part_year = term - whole_years
    discount_factor = 1 / (1 + discount_rate)
    # (1 - discount_factor**whole_years) / discount_rate, in a form that keeps its
    # precision when a reform sets a rate close to zero.
    whole_year_factor = (
        -np.expm1(-whole_years * np.log1p(discount_rate)) / discount_rate
    )
    part_year_factor = part_year * discount_factor ** (whole_years + 1)
    return annual_rent * (whole_year_factor + part_year_factor)
