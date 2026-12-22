from policyengine_uk.model_api import *


class firm_statutory_payments_net_cost(Variable):
    value_type = float
    entity = Firm
    label = "Firm net cost of statutory payments"
    documentation = (
        "Statutory sick pay and statutory family pay the firm pays, less the "
        "family pay it recovers from HMRC. A cost to the firm, not a tax. "
        "No statutory sick pay has been recoverable since 6 April 2014 (SI "
        "2014/897 ended the percentage threshold scheme), apart from the "
        "coronavirus rebate of 2020 to 2022, which is not modelled. The cost is negative for a small "
        "employer, by the compensation rate times its family pay: the "
        "compensation is for the employer's National Insurance on the pay. "
        "The pay is part of firm_paybill, so employer National Insurance on "
        "it is in firm_employer_ni when firm_paybill includes it; this is "
        "the part of that pay the firm cannot recover, not an addition to "
        "the paybill. The rules are Great Britain's."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.167",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/167/2025-04-06",
        ),
        dict(
            title="The Statutory Sick Pay Percentage Threshold (Revocations, Transitional and Saving Provisions) (Great Britain and Northern Ireland) Order 2014 (SI 2014/897)",
            href="https://www.legislation.gov.uk/uksi/2014/897/made",
        ),
    ]

    def formula(firm, period, parameters):
        return (
            firm("firm_ssp_paid", period)
            + firm("firm_statutory_family_pay", period)
            - firm("firm_statutory_payments_recovered", period)
        )
