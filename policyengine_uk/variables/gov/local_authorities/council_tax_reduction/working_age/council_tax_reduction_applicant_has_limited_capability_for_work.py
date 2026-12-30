from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    applicants_with_hospital_premium,
    possible_applicants,
)


class council_tax_reduction_applicant_has_limited_capability_for_work(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction applicant has limited capability for work"
    documentation = (
        "Whether the working-age Council Tax Reduction applicant has, or is "
        "treated as having, limited capability for work, as Employment and "
        "Support Allowance decides it. Such an applicant gets no disability "
        "premium in Scotland or Wales. A partner's limited capability for work "
        "does not count here. In Scotland it does in law where the partner has "
        "Universal Credit or shares a joint award, and the model applies that "
        "without this input. The model reads this only for the disability "
        "premium of someone whose disability benefit stopped in hospital "
        "(council_tax_reduction_working_age_adult_premiums). "
        "Enter it where it is known. Otherwise the model takes it from the "
        "applicant's own award of Employment and Support Allowance "
        "(has_own_esa_award). In a family with one claimant and no partner it "
        "also takes the answer for Housing Benefit, since that claimant is the "
        "same person (housing_benefit_claimant_has_limited_capability_for_work, "
        "which counts housing_benefit_has_main_phase_esa). In a couple the "
        "Housing Benefit claimant and the applicant can be different people, so "
        "it doesn't. Only a person liable for the council tax can "
        "apply. Where is_council_tax_reduction_applicant does not name one, a "
        "couple may choose. The model then looks at each liable partner whose "
        "application would meet the premium's hospital condition, or at each "
        "liable partner if there is none, and the answer is yes only where all "
        "of them have an award. An applicant who has only National Insurance "
        "credits for limited capability for work needs this input, because the "
        "same credits also cover weeks of statutory sick pay."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/22",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/12",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/paragraph/10/2022-03-31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/13/paragraph/1",
        "https://www.legislation.gov.uk/ukpga/2007/5/section/1",
    )

    def formula(benunit, period):
        with_premium = applicants_with_hospital_premium(benunit, period)
        applicant = where(
            benunit.project(benunit.any(with_premium)),
            with_premium,
            possible_applicants(benunit, period),
        )
        has_award = applicant & benunit.members("has_own_esa_award", period)
        claimant = benunit.members("is_claimant_or_partner", period)
        same_person = (benunit.sum(claimant) == 1) & benunit.any(applicant & claimant)
        return (
            benunit.any(has_award) & (benunit.sum(has_award) == benunit.sum(applicant))
        ) | (
            same_person
            & benunit(
                "housing_benefit_claimant_has_limited_capability_for_work", period
            )
        )
