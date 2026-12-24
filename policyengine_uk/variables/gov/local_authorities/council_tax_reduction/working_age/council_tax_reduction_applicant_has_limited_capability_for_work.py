from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_applicant_or_partner,
)


class council_tax_reduction_applicant_has_limited_capability_for_work(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction applicant has limited capability for work"
    documentation = (
        "Whether the working-age Council Tax Reduction applicant has, or is "
        "treated as having, limited capability for work, as Employment and "
        "Support Allowance decides it. Such an applicant gets no disability "
        "premium in Scotland, Wales, Merton, Kingston upon Thames, Newham or "
        "Westminster. A partner's limited capability for work "
        "does not count here. In Scotland it does in law where the partner has "
        "Universal Credit or shares a joint award, and the model applies that "
        "without this input. The model reads this only for the disability "
        "premium of someone whose disability benefit stopped in hospital "
        "(council_tax_reduction_working_age_adult_premiums and "
        "council_tax_reduction_premiums). It does not take away a disability "
        "premium that is due on other grounds. "
        "Enter it where it is known. Otherwise the model takes it from the "
        "applicant's own award of Employment and Support Allowance "
        "(has_own_esa_award). Where is_council_tax_reduction_applicant does not "
        "say which partner applies, a couple counts only where both have an "
        "award. An applicant who has only National Insurance credits for "
        "limited capability for work needs this input, because the same "
        "credits also cover weeks of statutory sick pay."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/12",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/paragraph/10/2022-03-31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2012/2886/appendix/3/regulation/10/made",
        "https://www.legislation.gov.uk/ukpga/2007/5/section/1",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        applicant_or_partner = working_age_applicant_or_partner(person, period)
        named = (
            applicant_or_partner
            & person("council_tax_reduction_liable_person", period)
            & person("is_council_tax_reduction_applicant", period)
        )
        one_named = benunit.project(benunit.sum(named) == 1)
        applicant = applicant_or_partner & (named | ~one_named)
        has_award = applicant & person("has_own_esa_award", period)
        return benunit.any(has_award) & (
            benunit.sum(has_award) == benunit.sum(applicant)
        )
