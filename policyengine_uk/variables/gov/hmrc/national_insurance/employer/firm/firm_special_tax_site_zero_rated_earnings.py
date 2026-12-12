from policyengine_uk.model_api import *
from policyengine_uk.utils.special_tax_sites import (
    special_tax_site_zero_rated_earnings,
)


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
        "£40,000, where the law gives £25,000). From 2022-23, or the year "
        "the first site of its kind was designated if later, to the third "
        "year after the site's sunset year (s.2(6)). Public authorities "
        "cannot claim it. The threshold after 2026-27 is assumed to stay at "
        "£25,000: National Insurance Contributions Act 2022 s.8(1) sets it "
        "only to 2026-27."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2022/9/section/1",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/2",
        "https://www.legislation.gov.uk/ukpga/2022/9/section/8",
    )

    def formula(firm, period, parameters):
        return special_tax_site_zero_rated_earnings(
            firm, period, parameters(period), period.start.year
        )
