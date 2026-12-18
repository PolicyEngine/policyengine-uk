from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import prior_year_liabilities_supplied


class firm_prior_year_liabilities_estimated(Variable):
    value_type = bool
    entity = Firm
    label = (
        "Firm's previous-year liabilities for the Employment Allowance are estimated"
    )
    documentation = (
        "Whether the Employment Allowance's previous-year liability limit, in "
        "force from 2020-21 to 2024-25, is tested on an estimate from this "
        "year's contributions or payroll, since neither the previous "
        "year's liabilities nor its contributions or payroll were supplied "
        "(firm_prior_year_secondary_class_1_liabilities). False in years "
        "with no limit, and for a year whose previous year's values were "
        "projected from an earlier dataset table. Its weighted sum shows how many firms rest on the "
        "estimate."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2014/7/section/2/2020-04-06"

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.national_insurance.employment_allowance
        if np.isinf(p.prior_year_liabilities_limit):
            return np.zeros(firm.count, dtype=bool)
        return ~prior_year_liabilities_supplied(firm, period)
