from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import carer_support_payable_weeks


class scottish_carer_supplement(Variable):
    value_type = float
    entity = Person
    label = "Scottish Carer Supplement"
    documentation = (
        "From 15 March 2026, Social Security Scotland pays the Scottish Carer "
        "Supplement for each award week in which Carer Support Payment is "
        "payable. Enter carer_support_payment_weeks for known weeks. "
        "Otherwise, if a payment in whole weeks shows that an overlapping "
        "benefit cancelled weeks, only the remaining weeks count. Where "
        "the amounts also fit a steady reduction we keep all the award "
        "weeks. Where a user supplies the payment and the inputs give no "
        "amount before the reduction, the formula divides the payment by the "
        "weekly rate to count the weeks. A carer who moves to England, for "
        "example, keeps Carer Support for 13 weeks after the move. Where the "
        "cared-for person dies in that time, the carer keeps it for up to 25 "
        "weeks and 6 days in all. A move on a Sunday gives 13 complete award "
        "weeks, or up to 25 after such a death, each counted from a Sunday. A "
        "move on any other day spreads the 13 weeks over 14 award weeks. The "
        "count differs from the law in these cases, among others. Where an "
        "overlapping benefit or earnings vary within the year, annual totals "
        "can hide unpaid weeks. Entered Maternity Allowance weeks can show "
        "that a deduction left some payment in every week, or that only "
        "separate ESA weeks were lost. Social Security Scotland pays only for weeks "
        "in which the payment stays payable. Where a user supplies a part-year "
        "payment and also sets inputs that make the person eligible in "
        "Scotland, the formula can count 52 weeks, since the model reads those "
        "inputs as a whole year. Where a user supplies a payment that an "
        "overlapping benefit has reduced, the formula counts fewer weeks than "
        "the award weeks in which that payment is payable, unless the inputs "
        "also give the amount before the reduction. Under "
        "gov.contrib.policyengine.disable_simulated_benefits, a Scottish "
        "carer's reported Carer's Allowance becomes carer_support_payment "
        "while the amount before the reduction stays the model's, so the "
        "formula counts 52 weeks for a reported carer the model finds "
        "eligible, even where the report covers only part of the year, and the"
        " weeks the report implies at each year's weekly rate for any other "
        "reported carer; the reform doesn't uprate the report, so a report of "
        "a full year counts fewer weeks in later years. Where a user supplies "
        "a part-year amount before the overlapping-benefit reduction and the "
        "person has another overlapping benefit besides assessed JSA, "
        "Maternity Allowance beside it with its weeks entered, or a "
        "war widow's pension, the model nets annual amounts for that benefit. Social "
        "Security Scotland compares the weekly amounts in each award week. "
        "The formula also counts part weeks where a payment falls between "
        "whole numbers of weekly rates. Such a payment arises for an award "
        "that starts or ends during an award week or spans an April uprating. "
        "Social Security Scotland instead pays a whole weekly supplement for "
        "each award week in which Carer Support Payment is payable. The "
        "supplement is a component of Carer Support separate from the Carer "
        "Support Payment component. Pension Credit, Housing Benefit and "
        "Scottish Council Tax Reduction, at pension age and working age, do "
        "not count it as income; it is taxable."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/2",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14A",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/42",
        "https://www.legislation.gov.uk/uksi/2026/246/article/17/made",
        "https://www.legislation.gov.uk/uksi/2026/246/article/20/made",
        "https://www.legislation.gov.uk/uksi/2026/246/article/21/made",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/27",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/57",
        "https://www.legislation.gov.uk/uksi/2026/93/made",
    ]

    def formula(person, period, parameters):
        csp = parameters(period).gov.social_security_scotland.carer_support_payment
        return csp.supplement * carer_support_payable_weeks(
            person, period, csp, parameters=parameters
        )
