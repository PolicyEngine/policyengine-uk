from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit_LHA_allowed_bedrooms import (
    housing_benefit_bedrooms_if_able_to_share,
    housing_benefit_child_bedrooms,
    housing_benefit_couple_weights,
    housing_benefit_occupiers_total,
)
from policyengine_uk.variables.gov.dwp.is_child_who_cannot_share_bedroom import (
    children_qualifying_for_own_bedroom,
)


class housing_benefit_LHA_cannot_share_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit bedrooms for children and couples who cannot share"
    documentation = (
        "Housing Benefit allows a separate bedroom for a child who cannot "
        "share because of disability. This rule started on 4 December 2013 "
        "in Great Britain and 20 February 2017 in Northern Ireland. These "
        "dates apply only when the model calculates the child's qualification. "
        "Other children share as usual. There is no increase if the child would "
        "already qualify for a separate room. A couple gets two bedrooms "
        "if either partner cannot share because of disability. This applies "
        "to every couple counted in the claim. The model counts only rooms "
        "available after allowing for the usual bedrooms, overnight care "
        "and qualifying parents or carers. If num_bedrooms is zero, the "
        "bedroom count is unknown and the model assumes enough rooms."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/2828/made",
        "https://www.legislation.gov.uk/nisr/2016/326/made",
        "https://www.legislation.gov.uk/nisr/2016/432/regulation/7/made",
        "https://www.legislation.gov.uk/uksi/2017/213/made",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        occupiers_total = housing_benefit_occupiers_total(benunit, period)
        # GB reg 13D(3)(ba) and NI reg 14D(3)(ba) count children who
        # cannot share before pairing the other children in (c) and (d).
        country = person.household("country", period)
        child = parameters(period).gov.dwp.LHA.cannot_share_bedroom.child
        child_rule_applies = where(
            country == country.possible_values.NORTHERN_IRELAND,
            child.housing_benefit_northern_ireland,
            child.in_effect,
        )
        cannot_share = children_qualifying_for_own_bedroom(
            person, period, child_rule_applies
        )
        child_rooms = housing_benefit_child_bedrooms(
            benunit, period, cannot_share
        ) - housing_benefit_child_bedrooms(benunit, period)
        # Reg 13D(3)(za) and (zb), ahead of (a): each member of a couple one
        # of whom cannot share has their own bedroom, so the couple has two
        # rather than one. This holds for every couple of occupiers, the
        # claimant's own and those of the other families the claim counts
        # (see housing_benefit_occupiers_total): one further bedroom per
        # couple, however many of its members qualify. As in the (a) bedroom,
        # a family counts as a couple only where both members are present.
        member = person("is_member_of_couple_who_cannot_share_bedroom", period)
        couple_rooms = occupiers_total(
            housing_benefit_couple_weights(person, period) * person.benunit.any(member)
        )
        extra = child_rooms + couple_rooms
        # Reg 13D(3), closing words: only if the dwelling has a bedroom
        # additional to those to which the claimant would be entitled if the
        # child or the member of the couple were able to share.
        able_to_share = housing_benefit_bedrooms_if_able_to_share(benunit, period)
        bedrooms = benunit.max(person.household("num_bedrooms", period))
        spare = max_(bedrooms - able_to_share, 0)
        return where(bedrooms > 0, min_(extra, spare), extra)
