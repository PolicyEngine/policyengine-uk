from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    deduction_per_family,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    council_tax_reduction_joint_liability_non_dep_deductions,
    joint_tenant_non_dependant_of_head,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._national_non_dependants import (
    household_head_family_is_pensioner,
    individual_non_dep_deduction,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_wales_scheme,
)
from policyengine_uk.variables.household.income._householder_rent import (
    commercial_payer_to_head_only,
)


class council_tax_reduction_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "CTR non-dependent deductions"
    documentation = (
        "Deductions for a claiming family's non-dependants, whether in its "
        "own benefit unit or another family's: one per couple, the higher of "
        "the two members' amounts (both, in the Welsh scheme for people who "
        "are not pensioners, when the couple's own Universal Credit award "
        "assesses either member), one for each other non-dependant, each "
        "under the applicant family's own scheme and apportioned between "
        "the jointly liable applicants the non-dependant normally resides "
        "with (see non_dependant_normally_resides_with), by default every "
        "one; none if the applicant or partner is exempt."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/9",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        country = benunit.household("country", period)
        # WSI 2013/3029 Sch 6 para 5(3): from a working-age applicant's claim
        # the council deducts for each member of a non-dependant couple with a
        # Universal Credit award. The award must be the couple's own, one that
        # assesses the claimant or partner. Another member's award as a single
        # claimant leaves the couple one deduction.
        couple_claims_universal_credit = benunit.any(
            person("is_uc_assessed_claimant", period)
            & person("is_claimant_or_partner", period)
        )
        universal_credit_couple = (
            is_wales_scheme(country)
            & couple_claims_universal_credit
            & (benunit("universal_credit_pre_benefit_cap", period) > 0)
        )
        # council_tax_reduction_individual_non_dep_deduction is each person's
        # deduction under the scheme of the household head's family. A jointly
        # liable applicant whose own family is under the other scheme (SI
        # 2012/2885 reg 3) has its deductions recomputed under that scheme.
        head_pensioner = household_head_family_is_pensioner(person, period)
        deductions = {
            "head": person(
                "council_tax_reduction_individual_non_dep_deduction", period
            ),
            "other": person(
                "council_tax_reduction_individual_non_dep_deduction_eligible", period
            )
            * individual_non_dep_deduction(person, period, parameters, ~head_pensioner),
        }
        # By default a non-dependant normally resides with all jointly
        # liable people (SI 2012/2885 reg 9(1)). A supplied residence group
        # can limit that to some applicants. Reg 9(2)(e) excludes the
        # person liable to pay the applicant. Reg 9(2)(a) excludes members
        # of the applicant's own family.
        in_unit = person(
            "is_benefit_unit_non_dependant_for_council_tax_reduction", period
        )
        head_family_pensioner = benunit.any(head_pensioner)
        commercial = commercial_payer_to_head_only(person, period)
        joint_tenant = joint_tenant_non_dependant_of_head(person, period)
        non_dependants = {}
        for scheme, amounts in deductions.items():
            pensioner = head_family_pensioner ^ (scheme == "other")
            both = universal_credit_couple & ~pensioner
            # Reg 9(3)(a) restores the joint tenant for the payee alone.
            # Keep that couple's deduction out of the shared amounts.
            head_only = deduction_per_family(
                benunit, period, amounts * joint_tenant, both
            )
            amounts = amounts * ~joint_tenant
            family_amount = deduction_per_family(benunit, period, amounts, both)
            # Recompute the couple's maximum without a commercial payer
            # before apportioning. Only the difference is exclusive to the
            # other tenants when the payer's partner is a non-dependant too.
            shared = deduction_per_family(benunit, period, amounts * ~commercial, both)
            # The other tenants alone already bear the commercial payer's
            # deduction, including when the payer belongs to their unit.
            own_in_unit = deduction_per_family(
                benunit, period, amounts * in_unit * ~commercial, both
            )
            # A non-dependant of two or more jointly liable people is
            # apportioned equally between them (Sch 1 para 8(5)), and one who
            # resides with only one of them is that one's alone: each
            # family's amount counted once, between the applicants the
            # non-dependant normally resides with.
            head_deduction = benunit.max(
                person.household.sum(
                    person("is_benunit_head", period) * benunit.project(head_only)
                )
            )
            non_dependants[scheme] = (
                council_tax_reduction_joint_liability_non_dep_deductions(
                    benunit, period, shared, family_amount - shared, own_in_unit
                )
                + benunit("benunit_contains_household_head", period) * head_deduction
            )
        own_scheme_is_heads = (
            benunit("council_tax_reduction_pensioner", period) == head_family_pensioner
        )
        # Only a family that claims bears deductions; a non-dependant's own
        # family does not.
        claims = benunit("council_tax_reduction_claimant_benunit", period)
        applicant_exempt = benunit(
            "council_tax_reduction_applicant_has_non_dep_exemption", period
        )
        return where(
            applicant_exempt,
            0,
            claims
            * where(
                own_scheme_is_heads, non_dependants["head"], non_dependants["other"]
            ),
        )
