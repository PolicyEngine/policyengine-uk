from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_for_firms


class firm_is_small_employer_for_statutory_pay(Variable):
    value_type = bool
    entity = Firm
    label = "Firm qualifies for small employers' relief on statutory pay"
    documentation = (
        "Whether the firm qualifies for small employers' relief, under which "
        "it recovers all of its statutory family pay plus a compensation "
        "rate instead of the standard share: its primary and secondary "
        "Class 1 contributions for the qualifying tax year do not exceed "
        "the threshold in "
        "gov.hmrc.statutory_payments.recovery.small_employer.contributions_threshold. "
        "The test reads "
        "firm_prior_year_class_1_contributions. It is False where neither "
        "those contributions nor both firm_paybill and firm_employees for "
        "the year were supplied, since the estimate is then 0 and would "
        "pass the test on no evidence. In 2023 and 2024 the estimate is too "
        "high (see firm_prior_year_class_1_contributions). Set it directly "
        "where known."
    )
    definition_period = YEAR
    default_value = False
    reference = [
        dict(
            title="The Statutory Maternity Pay (Compensation of Employers) and Miscellaneous Amendment Regulations 1994 (SI 1994/1882) reg 2",
            href="https://www.legislation.gov.uk/uksi/1994/1882/regulation/2",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.statutory_payments.recovery
        rests_on_data = supplied_for_firms(
            firm, "firm_prior_year_class_1_contributions", period
        ) | (
            supplied_for_firms(firm, "firm_paybill", period)
            & supplied_for_firms(firm, "firm_employees", period)
        )
        within_limit = (
            firm("firm_prior_year_class_1_contributions", period)
            <= p.small_employer.contributions_threshold
        )
        return rests_on_data & within_limit
