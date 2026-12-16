from policyengine_uk.model_api import *


def personal_direct_rent(person, period):
    """Personal rents net of payments to the householder."""
    paid = add(person, period, ["rent_paid_as_boarder", "rent_paid_as_lodger"])
    return max_(0, person("personal_rent", period) - paid)


def householder_rent_amounts(benunit, period):
    """Separate each family's external rent from members' lodging liabilities."""
    person = benunit.members
    share = benunit("share_of_household_rent", period)
    landlord_rent = where(
        benunit("benunit_contains_household_head", period),
        0,
        max_(0, share * benunit.household("rent", period)),
    )
    # Reserve the landlord's rent against the tenants' own amounts first.
    # Only the balance sits on the family head by default (personal_rent).
    amounts = personal_direct_rent(person, period) * person(
        "is_liable_for_household_rent", period
    )
    total = benunit.sum(amounts)
    fraction = min_(1, landlord_rent / where(total > 0, total, 1))
    balance = max_(0, landlord_rent - total)
    personal = max_(
        0,
        person("personal_rent", period)
        - amounts * benunit.project(fraction)
        - benunit.project(balance) * person("is_benunit_head", period),
    )
    return landlord_rent, personal


class pays_rent_to_householder(Variable):
    value_type = bool
    entity = Person
    label = "liable to pay the householder rent as a boarder or lodger"
    documentation = (
        "Whether this person, outside the household head's benefit unit, is "
        "liable to pay the household head for their occupation as a boarder "
        "or lodger. A payment identifies the payer. For unpaid rent, a "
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
            external, personal = householder_rent_amounts(benunit, period)
            unallocated = (benunit.sum(personal) == 0) & (
                benunit("benunit_rent", period) > external
            )
            liable = liable | (known & ((personal > 0) | benunit.project(unallocated)))
        claimant_or_partner = person("is_claimant_or_partner", period)
        # HB Regs 2006 reg 8(1)(b): the partner of a liable person is liable.
        partner_liable = person.benunit.any(liable & claimant_or_partner)
        in_head_benunit = person.benunit("benunit_contains_household_head", period)
        return ~in_head_benunit & (liable | (claimant_or_partner & partner_liable))
