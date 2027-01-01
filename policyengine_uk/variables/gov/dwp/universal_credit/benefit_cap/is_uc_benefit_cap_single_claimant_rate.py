from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import has_sixteen_year_old_dependant
from policyengine_uk.utils.entered_couples import is_entered_as_single


class is_uc_benefit_cap_single_claimant_rate(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit benefit cap single claimant rate applies"
    documentation = (
        "Whether the Universal Credit claimant is a single claimant who is "
        "not responsible for a child or qualifying young person (UC Regs 2013 "
        "reg. 80A(2)(a) and (c)). Joint claimants, and a single claimant "
        "responsible for a child or qualifying young person, have the other "
        "rate. The claimants are those the award assesses "
        "(is_uc_assessed_claimant), as in the standard allowance. Two "
        "whom their family's own entry of is_couple or relation_type calls "
        "single are not joint claimants, so the single rate applies, though "
        "the model still gives them the joint allowance. "
        "A member of a couple who "
        "claims as a single person because the other member cannot be a "
        "joint claimant (reg. 3(3)) is a single claimant (ADM E5007 note 3), "
        "although the welfare benefits capped are still the couple's (regs. "
        "78(2) and 79(1)). The annual flag describes the start of the year. "
        "The cap is reassessed from September (reg. 5(1)(a))."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/80A",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/3",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/78",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        # Regulation 80A reads the award's claimants, a single claimant or
        # joint claimants, as regulation 36 does for the standard allowance.
        claimants = person("is_uc_assessed_claimant", period)
        # Two adults entered as single are no couple. Where the entered
        # claimants (is_uc_claimant) are other members, they decide.
        entered_claimants_differ = benunit.any(
            claimants != person("is_claimant_or_partner", period)
        )
        entered_as_single = is_entered_as_single(benunit, period)
        couple = (benunit.sum(claimants) >= 2) & (
            entered_claimants_differ | ~entered_as_single
        )
        single_claimant = ~couple | benunit(
            "uc_member_of_couple_claims_as_single_person", period
        )
        responsible = benunit(
            "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
            period,
        ) | has_sixteen_year_old_dependant(
            benunit, period, excluded=person("uc_pre_september_periods", period) == 0
        )
        return single_claimant & ~responsible
