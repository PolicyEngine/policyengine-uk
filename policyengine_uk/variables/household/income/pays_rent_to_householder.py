from policyengine_uk.model_api import *
from policyengine_uk.utils.contributed_rent import (
    recorded_family_rent,
    recorded_personal_rent,
)
from policyengine_uk.utils.single_precision import exact_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    liable_for_rent_or_site,
    reports_site_payment,
)


def household_total_over_families(benunit, value, families):
    """For each family, the household total of a family-level ``value`` over
    the families marked by ``families``."""
    person = benunit.members
    # Project the same value onto exactly one member of each family.
    once = (benunit.members_position == 0) * benunit.project(value * families)
    return benunit.max(person.household.sum(once))


def personal_rent_amounts(person, period):
    """Direct rent and payments to the head as recorded, in pence for HB regs
    12B and 74."""
    paid = sum(
        exact_pence(person(name, period))
        for name in ("rent_paid_as_boarder", "rent_paid_as_lodger")
    )
    personal = recorded_personal_rent(person, period)
    net = max_(0, exact_pence(personal) - paid)
    # When the tenants account for the bill, unequal direct payments
    # are not evidence of additional lodging. The default personal rent
    # puts an entire family's share on one person and is not a breakdown.
    direct = net * liable_for_rent_or_site(person, period)
    bill = exact_pence(person.household("rent", period))
    accounted_for = (
        is_supplied_input(person, "personal_rent", period, personal)
        & (bill > 0)
        & (person.household.sum(direct) == bill)
    )
    return net, paid, accounted_for


def householder_rent_pence(benunit, period):
    """Separate the family's external rent from personal lodging bills, both as
    recorded, in pence."""
    person = benunit.members
    share = benunit("share_of_household_rent", period)
    landlord_rent = where(
        benunit("benunit_contains_household_head", period),
        0,
        max_(0, share * benunit.household("rent", period)),
    )
    # The landlord's rent comes first out of the tenants' own amounts.
    # The survey can also put the whole bill on someone outside the tenancy.
    # Never use an identified lodging payment to meet that bill.
    net, paid, accounted_for = personal_rent_amounts(person, period)
    liable = liable_for_rent_or_site(person, period)
    landlord_pence = where(
        benunit.any(accounted_for & liable),
        benunit.sum(net * liable),
        exact_pence(landlord_rent),
    )
    # A family total can be the only breakdown of the landlord's rent.
    # Do not infer arrears from the model's default personal amounts.
    gross = recorded_family_rent(benunit, period)
    family_rent = max_(0, exact_pence(gross) - benunit.sum(paid))
    bill = exact_pence(benunit.household("rent", period))
    tenant = benunit.any(liable) | (share > 0)
    family_split = (
        is_supplied_input(benunit, "benunit_rent", period, gross)
        & tenant
        & (bill > 0)
        & (household_total_over_families(benunit, family_rent, tenant) == bill)
    )
    # An owner's own amount for a site or mooring is no unpaid lodging, even if
    # another family reports the same bill.
    family_split = family_split | reports_site_payment(benunit, period)
    landlord_pence = where(family_split, family_rent, landlord_pence)
    balance = landlord_pence
    personal = max_(0, paid)
    for amounts in (net * liable, net * ~liable):
        total = benunit.sum(amounts)
        fraction = min_(1, balance / where(total > 0, total, 1))
        personal = personal + amounts * benunit.project(1 - fraction)
        balance = max_(0, balance - total)
    personal = where(benunit.project(family_split), max_(0, paid), personal)
    return landlord_pence, personal


class pays_rent_to_householder(Variable):
    value_type = bool
    entity = Person
    label = "liable to pay the householder rent as a boarder or lodger"
    documentation = (
        "Whether this person is liable to pay the household head for their "
        "occupation as a boarder or lodger. Within the head's own benefit "
        "unit the model infers no payment, so supply pays_rent_to_householder "
        "explicitly. Elsewhere a payment identifies the payer. For unpaid rent, a "
        "known householder_rent_agreement_type and rent owed beyond the "
        "external tenancy identify a current liability. A classification "
        "carried forward alone does not. A claimant or partner "
        "shares the other partner's liability. HB Regs 2006 and HB (SPC) Regs 2006 reg "
        "8(1)(b) treat the partner of a liable person as liable. The Universal "
        "Credit and council tax reduction rules have no such words. "
        "By default the model assumes that a "
        "couple's room binds both members. Nobody else in the payer's benefit "
        "unit is liable: a payer who is not a claimant or partner, such as a "
        "qualifying young person, makes nobody else liable, and a payer's "
        "adult son or daughter who pays nothing stays a non-dependant. "
        "For CTR, a known commercial payment to the head does not exclude "
        "the payer from another joint tenant's claim (CTR reg 9(2)(e)). "
        "By default the model assumes a commercial agreement with an "
        "unrelated payer. HB and CTR keep a resident close relative as a "
        "non-dependant (HB reg 3(3) with reg 9(1), CTR reg 9(3)). The Family "
        "Resources Survey asks about this rent only for people not related to "
        "the household reference person."
    )
    definition_period = YEAR
    reference = [
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/8",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/8",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/9",
    ]

    def formula(person, period, parameters):
        paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
        agreement = person("householder_rent_agreement_type", period)
        known = agreement != agreement.possible_values.UNKNOWN
        liable = paid > 0
        if known.any():
            # An agreement can carry over after the lodging ends. Unpaid
            # rent appears in personal_rent or, without an allocation to
            # people, in the family total above its external rent.
            benunit = person.simulation.populations["benunit"]
            external, personal = householder_rent_pence(benunit, period)
            # Compare whole pence so storing a share in single precision
            # cannot create an unpaid lodging bill.
            gross = exact_pence(recorded_family_rent(benunit, period))
            unallocated = (np.rint(benunit.sum(personal)) == 0) & (
                np.rint(gross) > np.rint(external)
            )
            liable = liable | (
                known & ((np.rint(personal) > 0) | benunit.project(unallocated))
            )
        claimant_or_partner = person("is_claimant_or_partner", period)
        # HB Regs 2006 reg 8(1)(b): the partner of a liable person is liable.
        partner_liable = person.benunit.any(liable & claimant_or_partner)
        in_head_benunit = person.benunit("benunit_contains_household_head", period)
        return ~in_head_benunit & (liable | (claimant_or_partner & partner_liable))
