"""The partner of a couple that is entered as one, whatever the age gap."""


def is_claimant_or_entered_partner(person, period):
    """Whether each member is the claimant or partner, trusting an entered couple.

    ``is_claimant_or_partner`` presumes a member 20 or more years younger than
    the claimant to be their child. It can't read ``is_married``, ``is_couple``
    or ``relation_type``, which are worked out from it. So where the benefit
    unit is entered as a couple and only one of the two is found, the eldest
    other member aged 16 or over is the partner here (TCA 2002 s.3(3)).
    """
    member = person("is_claimant_or_partner", period)
    benunit = person.benunit
    couple = benunit("is_couple", period) | benunit("is_married", period)
    other_adult = ~person("is_child_for_child_tax_credit", period) & ~member
    eldest_other = other_adult & (
        person.get_rank(benunit, -person("age", period), condition=other_adult) == 0
    )
    return member | (couple & (benunit.sum(member) == 1) & eldest_other)
