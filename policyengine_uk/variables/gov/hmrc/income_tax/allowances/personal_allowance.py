from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day


def age_related_allowance_and_reduction(person, period, age_related, standard, income):
    """Return the 2015–16 age-related allowance and the reduction under s. 37."""
    qualifies = birth_day(person, period) < age_related.birth_date_cutoff
    supplement = where(qualifies, max_(0, age_related.amount - standard), 0)
    excess = max_(0, income - age_related.taper_threshold)
    reduction = min_(supplement, age_related.taper_rate * excess)
    return standard + supplement - reduction, reduction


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
        year = period.start.year
        if year < 2010:
            return personal_allowance

        taper = PA
        if year == 2010:
            # Sample the taper on its first day in the 2010–11 tax year.
            taper = parameters(
                "2010-04-06"
            ).gov.hmrc.income_tax.allowances.personal_allowance
        ANI = person("adjusted_net_income", period)
        # Adjusted net income includes the Gift Aid and pension deductions under s. 58.
        excess = max_(0, ANI - taper.maximum_ANI)
        reduction = excess * taper.reduction_rate
        standard = max_(0, np.ceil(personal_allowance - reduction))
        if year != 2015:
            return standard

        # Finance Act 2015 s. 5 removes the age-related allowance from 2016–17.
        allowance, _ = age_related_allowance_and_reduction(
            person, period, PA.age_related, standard, ANI
        )
        return allowance
