from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day


class personal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Personal Allowance for the year"
    unit = GBP
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007 s. 35, s. 58",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/35",
    )

    def formula(person, period, parameters):
        params = parameters(period)
        PA = params.gov.hmrc.income_tax.allowances.personal_allowance
        personal_allowance = PA.amount
        ANI = person("adjusted_net_income", period)
        # Adjusted net income includes the Gift Aid and pension deductions under s. 58.
        excess = max_(0, ANI - PA.maximum_ANI)
        reduction = excess * PA.reduction_rate
        standard = max_(0, np.ceil(personal_allowance - reduction))
        if period.start.year != 2015:
            return standard

        # Finance Act 2015 s. 5 removes the age-related allowance from 2016–17.
        age_related = PA.age_related
        excess = max_(0, ANI - age_related.taper_threshold)
        tapered = age_related.amount - excess * age_related.taper_rate
        return where(
            birth_day(person, period) < age_related.birth_date_cutoff,
            max_(standard, tapered),
            standard,
        )
