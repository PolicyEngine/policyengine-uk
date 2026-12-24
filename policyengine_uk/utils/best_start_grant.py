"""The Best Start Grant's terms for a fiscal year."""


def best_start_grant_terms(parameters, period):
    """The grant parameters read on 31 December of the fiscal year.

    The amounts change on 1 April, so any later day of the fiscal year gives
    the same ones. Each grant began partway through a fiscal year (10 December
    2018, 29 April 2019 and 3 June 2019), and 31 December follows all three.
    """
    return parameters(
        f"{period.start.year}-12-31"
    ).gov.social_security_scotland.best_start_grant
