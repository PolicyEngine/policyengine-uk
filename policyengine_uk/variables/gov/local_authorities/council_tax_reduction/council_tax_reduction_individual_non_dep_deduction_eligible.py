from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._legacy import (
    in_other_non_liable_family,
    joint_tenant_non_dependant_of_head,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    is_student_excluded_from_council_tax_reduction,
)


class council_tax_reduction_individual_non_dep_deduction_eligible(Variable):
    value_type = bool
    entity = Person
    label = "eligible person for CTR non-dependent deduction"
    documentation = (
        "A non-dependant aged 18 or over can be an adult in another unit "
        "that cannot claim Council Tax Reduction, including the adult child "
        "of an excluded student who shares the rent, "
        "or a member of any family's benefit unit who is not its "
        "applicant, partner or a child or young person (see "
        "is_benefit_unit_non_dependant_for_council_tax_reduction), including "
        "a boarder's or lodger's adult son. Someone jointly and severally "
        "liable for the council tax with the applicant (such as a joint "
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
        return (person("age", period) >= 18) & (
            ((other_family | in_unit) & ~jointly_liable) | joint_tenant
        )
