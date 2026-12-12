from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_employer_ni import secondary_threshold
from policyengine_uk.utils.special_tax_sites import national_insurance_open


class firm_special_tax_site_zero_rated_earnings(Variable):
    value_type = float
    entity = Firm
    label = "Firm earnings zero-rated for special tax site employees"
    documentation = (
        "Earnings of eligible freeport and investment zone employees between "
        "the secondary threshold and the special tax site upper secondary "
        "threshold (£25,000 a year), on which secondary Class 1 is 0% "
        "(National Insurance Contributions Act 2022 s.1): min(their pay, "
        "employees x upper threshold) less employees x secondary threshold, "
        "not below 0. This is exact if every eligible employee earns at least "
        "the upper threshold, or if all earn between the two thresholds; with "
        "mixed pay it overstates the relief (pay of £10,000 and £40,000 gives "
        "£40,000, where the law gives £25,000). From 2022-23 to the third "
        "year after the site's sunset year (s.2(6)). Public authorities "
        "cannot claim it."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/9/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/2",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/8",
    )

    def formula(firm, period, parameters):
        p = parameters(period)
        upper = (
            p.gov.hmrc.special_tax_sites.national_insurance.upper_secondary_threshold
        )
        lower = secondary_threshold(p)
        employees = max_(firm("firm_special_tax_site_employees", period), 0).astype(
            float
        )
        pay = max_(firm("firm_special_tax_site_paybill", period), 0)
        zero_rated = max_(min_(pay, employees * upper) - employees * lower, 0)
        eligible = national_insurance_open(firm, period, parameters) & ~firm(
            "firm_is_public_body", period
        )
        return where(eligible, zero_rated, 0)
