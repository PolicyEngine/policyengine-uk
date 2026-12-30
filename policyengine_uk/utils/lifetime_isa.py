def disqualified_in_launch_year(person, period):
    """ISA Regulations 1998 reg 4(12)-(13), inserted by SI 2017/466 reg 6(9)."""
    if period.start.year != 2017:
        return False
    # Transfers, death and Schedule paragraph 11 removals are excluded
    # from the input. Any other withdrawal voids the whole account unless
    # the investor is terminally ill.
    return (person("lifetime_isa_withdrawals", period) > 0) & ~person(
        "lifetime_isa_terminally_ill", period
    )
