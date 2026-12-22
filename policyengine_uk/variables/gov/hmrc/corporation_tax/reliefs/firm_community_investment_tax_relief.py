from policyengine_uk.model_api import *


class firm_community_investment_tax_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm community investment tax relief"
    documentation = (
        "Reduction in the company's corporation tax for community investment "
        "tax relief: 5% of the invested amount for the year (CTA 2010 "
        "s.220(3)), up to the corporation tax before credits. It comes off "
        "at Step 2 of Finance Act 1998 Schedule 18 paragraph 8(1), before "
        "double taxation relief, and the R&D and creative expenditure "
        "credits then discharge what is left (CTA 2009 s.1042I). Relief the tax cannot absorb carries "
        "forward (s.220A) and is not modelled; nor is the €200,000 limit "
        "over 3 years on this relief and other de minimis aid (s.220B), "
        "since other aid received is not known."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/220",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/220A",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/220B",
        "https://www.legislation.gov.uk/ukpga/1998/36/schedule/18/paragraph/8",
    )

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.reliefs.community_investment.rate
        invested = max_(firm("firm_community_investment", period), 0)
        tax = max_(firm("corporation_tax_before_credits", period), 0)
        return min_(rate * invested, tax)
