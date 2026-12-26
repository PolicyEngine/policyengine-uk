from policyengine_uk.model_api import *


class is_excluded_from_benefits_under_leaving_care_act(Variable):
    value_type = bool
    entity = Person
    label = "Leaving Care Act excludes this 16- or 17-year-old from benefits"
    documentation = (
        "Whether section 6 of the Children (Leaving Care) Act 2000 applies to "
        "this 16- or 17-year-old. The local authority that looks after them, "
        "or last did, supports them instead of the benefits system. In England "
        "they are an eligible or relevant child, and in Wales a category 1 or "
        "category 2 young person. Broadly, the authority has looked after them "
        "for at least 13 weeks since they were 14, and for some time after "
        "they turned 16. Regulations also cover some Scottish care leavers. "
        "The authority can confirm it. In England and Wales, the Act usually "
        "no longer applies to someone who has left care and has lived for six "
        "months with a parent or another person with parental responsibility. "
        "Council Tax Reduction leaves such a young person out of the family, "
        "except in Scotland's working-age scheme from April 2022 "
        "(is_child_or_young_person_for_council_tax_reduction). In England and "
        "Wales an applicant with no partner is still a lone parent "
        "(is_council_tax_reduction_lone_parent). "
        "Housing Benefit leaves them out too, and there a claimant with nobody "
        "else in the family is a single claimant "
        "(is_care_leaver_outside_housing_benefit_family). In Northern Ireland "
        "that follows section 6 of the Children (Leaving Care) Act (Northern "
        "Ireland) 2002. No other benefit in the model reads this input. For someone still looked "
        "after, set is_looked_after_by_local_authority too."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2000/35/section/6",
        "https://www.legislation.gov.uk/uksi/2001/3074/regulation/2",
        "https://www.legislation.gov.uk/uksi/2004/747/regulation/2",
        "https://www.legislation.gov.uk/uksi/2010/2571/regulation/3",
        "https://www.legislation.gov.uk/anaw/2014/4/section/104",
        "https://www.legislation.gov.uk/wsi/2015/1820/regulation/3",
    )
