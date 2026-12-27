from policyengine_uk.model_api import *


class firm_apprentice_zero_rated_earnings(Variable):
    value_type = float
    entity = Firm
    label = "Firm Class 1 earnings zero-rated for apprentices under 25"
    documentation = (
        "Earnings of the firm's relevant apprentices under 25 between the "
        "secondary threshold and the apprentice upper secondary threshold, "
        "on which secondary Class 1 is 0% (SSCBA 1992 s.9B, from 6 April "
        "2016). Leave out apprentices under 21: although s.9B, not s.9A, "
        "zero-rates them (s.9A(1A)), they go in "
        "firm_under_21_zero_rated_earnings. An amount supplied, not a "
        "computed rule: the firm applies the thresholds to each apprentice's "
        "pay. It comes off the secondary Class 1 base with "
        "firm_zero_rated_class_1_earnings, while the apprentice band exists "
        "under the parameters (age limit "
        "gov.hmrc.national_insurance.class_1.secondary_zero_rate_age_limits"
        ".relevant_apprentice above 0 and the apprentice upper secondary "
        "threshold above the secondary threshold, which is not the case in "
        "2015-16). The household side reads the same parameters, so a reform "
        "that ends the band ends it on both sides; one that only moves the "
        "age limit or the threshold does not change this supplied amount. Do "
        "not put the same earnings in firm_zero_rated_class_1_earnings as "
        "well. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9B",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9B",
        ),
    ]
