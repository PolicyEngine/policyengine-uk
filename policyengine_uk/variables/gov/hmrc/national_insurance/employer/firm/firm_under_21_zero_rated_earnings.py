from policyengine_uk.model_api import *


class firm_under_21_zero_rated_earnings(Variable):
    value_type = float
    entity = Firm
    label = "Firm Class 1 earnings zero-rated for employees under 21"
    documentation = (
        "Earnings of the firm's employees under 21 between the secondary "
        "threshold and the upper secondary threshold, on which the "
        "age-related secondary percentage is 0% (SSCBA 1992 s.9A). An "
        "apprentice under 21 is zero-rated under s.9B, not s.9A (s.9A(1A) "
        "gives s.9B priority), but goes here by convention, not in "
        "firm_apprentice_zero_rated_earnings. An amount supplied, not a "
        "computed rule: the firm applies the thresholds to each employee's "
        "pay, as the firm-level model has no per-employee pay. It comes off "
        "the secondary Class 1 base with firm_zero_rated_class_1_earnings, "
        "while the under-21 band exists under the parameters (age limit "
        "gov.hmrc.national_insurance.class_1.secondary_zero_rate_age_limits"
        ".under_21_group above 0 and the upper secondary threshold above the "
        "secondary threshold). The household side reads the same parameters, "
        "so a reform that ends the band ends it on both sides; one that only "
        "moves the age limit or the threshold does not change this supplied "
        "amount. One gap: with the under-21 age limit at 0 the household side "
        "still zero-rates an under-21 apprentice under s.9B, but this firm "
        "input, which holds them, no longer counts. Do not put the same "
        "earnings in "
        "firm_zero_rated_class_1_earnings as well. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.9A",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/9A",
        ),
    ]
