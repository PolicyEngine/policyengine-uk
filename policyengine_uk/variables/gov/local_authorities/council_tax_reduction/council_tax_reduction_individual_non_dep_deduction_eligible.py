from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    in_other_non_liable_family,
    joint_tenant_non_dependant_of_head,
    scottish_working_age_excludes_young_person,
    young_person_of_claiming_family,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    is_student_excluded_from_council_tax_reduction,
)


class council_tax_reduction_individual_non_dep_deduction_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for a Council Tax Reduction non-dependant deduction"
    documentation = (
        "This flag records whether at least one applicant’s scheme can count "
        "this person before deduction exemptions and residence are applied. "
        "A person aged 18 or over can count as a non-dependant in another "
        "family’s claim even if their own family shares the rent. For example, "
        "Merton can count the adult child of an excluded student. A school "
        "leaver who still qualifies as a young person for Child Benefit counts "
        "for the other families who can claim, and never for their own. Scotland’s "
        "working-age scheme excludes qualifying young people in other families "
        "from April 2022. Each applicant’s scheme determines the deduction. "
        "Adults outside the applicant’s family can also count within the same "
        "benefit unit. Someone jointly liable with the applicant (such as a joint "
        "tenant or joint owner) and a boarder or lodger who pays the "
        "applicant are normally excluded. A joint tenant paying a resident "
        "close relative or paying non-commercially counts for the payee. The "
        "model uses the same Council Tax liability for the joint-tenant "
        "exclusion as it does for apportionment."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/9",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/9",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/6",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/7",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/8",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/3",
    )

    def formula(person, period, parameters):
        # SI 2012/2885 reg 9(2)(a), (c)-(e) and the Welsh and Scottish
        # equivalents; deductions are for non-dependants aged 18 or over.
        other_family = in_other_non_liable_family(person, period)
        # A member of any family's benefit unit who is not in its applicant's
        # family. Reg 9(2)(e) excludes only the person liable to pay the
        # applicant, so a boarder's or lodger's adult son is a non-dependant.
        in_unit = person(
            "is_benefit_unit_non_dependant_for_council_tax_reduction", period
        )
        # Use the people counted by joint_liability_part. A full-time
        # student excluded from a joint claim does not share the bill with
        # a non-student (in Scotland, LGFA 1992 s.75(4)).
        liable = person("council_tax_reduction_liable_person", period)
        jointly_liable = liable & ~is_student_excluded_from_council_tax_reduction(
            person, period
        )
        joint_tenant = joint_tenant_non_dependant_of_head(person, period)
        # SSI 2012/319 reg 3 has no general exclusion for another family's
        # young person. Keep the person if a pensioner can claim, then apply
        # SSI 2021/249 reg 8(2)(b) to each working-age claim separately.
        excluded = scottish_working_age_excludes_young_person(
            person, period, parameters
        )
        # Early years have no answer to the pensioner test, so ask it only here.
        if excluded.any():
            excluded = excluded & ~person.household.any(
                person.benunit("council_tax_reduction_claimant_benunit", period)
                & person.benunit("council_tax_reduction_pensioner", period)
            )
        return (
            (person("age", period) >= 18)
            & ~excluded
            & (
                ((other_family | in_unit) & ~jointly_liable)
                | joint_tenant
                | young_person_of_claiming_family(person, period)
            )
        )
