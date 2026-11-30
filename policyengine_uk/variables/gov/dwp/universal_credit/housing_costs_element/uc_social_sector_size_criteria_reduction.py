from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.social_sector_size_criteria._size_criteria import (
    size_criteria_segments,
    social_sector_renter,
    spare_bedroom_rate,
)


class uc_social_sector_size_criteria_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Universal Credit social sector size criteria reduction"
    documentation = (
        "Annual reduction in eligible social rent before housing cost "
        "contributions. Use the Universal Credit bedroom entitlement at its "
        "full size and weight policy changes over the fiscal year. Apply the "
        "pre-bereavement room count for the supplied share of the applicable "
        "period. A missing bedroom count leaves the rent unreduced."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "would_claim_uc_housing_costs_element"
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/35",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/36",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/34",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/35",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        bedrooms = benunit.value_from_first_person(
            person.household("num_bedrooms", period)
        )
        rent = benunit("benunit_rent", period)
        applies = (
            social_sector_renter(benunit, period)
            & (bedrooms > 0)
            & (rent > 0)
            & ~benunit("in_specified_or_temporary_accommodation", period)
        )
        if not applies.any():
            return benunit.empty_array()

        # The joint rent rules exclude the deduction where a person outside
        # the statutory list shares liability for the same payments.
        liable = person("is_liable_for_household_rent", period)
        claimant = person("is_claimant_or_partner", period)
        unlisted = liable & ~claimant
        if unlisted.any():
            unlisted = unlisted & ~person(
                "is_child_or_qualifying_young_person_for_universal_credit", period
            )
        other_liability = (
            benunit.value_from_first_person(person.household.sum(liable))
            > benunit.sum(liable)
        ) | benunit.any(unlisted)
        applies &= ~other_liability
        if not applies.any():
            return benunit.empty_array()

        reduction = benunit.empty_array()
        sanctuary = benunit("meets_social_sector_sanctuary_scheme_exemption", period)
        for rates, year_share, in_force in size_criteria_segments(
            benunit, period, "uc"
        ):
            affected = (
                applies & in_force & ~(sanctuary & rates.sanctuary_scheme_exemption)
            )
            if affected.any():
                allowed = benunit("LHA_allowed_bedrooms", period)
                previous = benunit("uc_social_sector_pre_bereavement_bedrooms", period)
                protected = np.clip(
                    benunit("uc_social_sector_bereavement_protection_share", period),
                    0,
                    1,
                )
                rate = spare_bedroom_rate(rates, bedrooms, allowed)
                protected_rate = spare_bedroom_rate(
                    rates, bedrooms, max_(allowed, previous)
                )
                reduction = reduction + where(
                    affected,
                    year_share * rent * (rate + protected * (protected_rate - rate)),
                    0,
                )
        return reduction
