"""Scottish Child Payment for a year whose terms may change partway through."""

from policyengine_uk.model_api import WEEKS_IN_YEAR


def annual_scottish_child_payment(scp, age):
    """A year's payment for a child of each ``age`` whose family qualifies.

    ``scp`` is the ``scottish_child_payment`` parameter node. The rate and age
    limit in force at the start of the year cover every week except
    ``later_terms.weeks``, which take the later terms' rate and age limit.
    """
    later = scp.later_terms
    return (WEEKS_IN_YEAR - later.weeks) * scp.amount * (
        age < scp.max_age
    ) + later.weeks * later.amount * (age < later.max_age)
