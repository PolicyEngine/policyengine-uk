from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class digital_services_tax(Variable):
    value_type = float
    entity = Firm
    label = "Digital services tax"
    documentation = (
        "Digital services tax (Finance Act 2020 Part 2) with the group's "
        "election for the alternative basis of charge (s.48) and its claim "
        "for relief on cross-border marketplace transactions (s.50). "
        "A group is liable where its worldwide digital services revenues "
        "exceed £500 million and its UK digital services revenues exceed £25 "
        "million (s.46); the group totals default to the firm's own UK "
        "revenues, and the threshold test uses the "
        "revenues before the s.50 disregard. Half of the cross-border "
        "revenues is disregarded in the group's total UK revenues, and half "
        "of the cross-border expenses in the elected categories' expenses. "
        "The £25 million allowance is shared between the elected and other "
        "revenues in proportion to them (s.48(4) step 3). The elected "
        "revenues are charged at 0.8 times the operating margin, (revenues "
        "less relevant operating expenses) over revenues and nil where "
        "expenses are at least the revenues (step 4), times their net "
        "revenues; the rest at 2% (step 5). Each member pays its share of "
        "the group amount in proportion to its UK revenues before the "
        "disregard. With no election or claim it is 2% of the group's UK "
        "revenues above £25 million, shared by UK revenues (s.47). Not modelled: the reduction of the allowance "
        "for a period shorter than a year (s.48(5))."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2020/14/section/46",
        "https://www.legislation.gov.uk/ukpga/2020/14/section/47",
        "https://www.legislation.gov.uk/ukpga/2020/14/section/48",
        "https://www.legislation.gov.uk/ukpga/2020/14/section/49",
        "https://www.legislation.gov.uk/ukpga/2020/14/section/50",
        "https://www.gov.uk/hmrc-internal-manuals/digital-services-tax/dst43410",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.digital_services_tax
        own = max_(firm("firm_uk_digital_services_revenues", period), 0)
        group_uk = max_(firm("firm_group_uk_digital_services_revenues", period), own)
        group_world = max_(
            firm("firm_group_digital_services_revenues", period), group_uk
        )
        liable = (group_world > p.threshold.worldwide_revenues) & (
            group_uk > p.threshold.uk_revenues
        )
        disregard = p.cross_border_relief.disregarded_share
        # s.50(2): half of the cross-border revenues is left out of step 1.
        cross_border = clip(
            firm("firm_group_dst_cross_border_revenues", period), 0, group_uk
        )
        total = group_uk - disregard * cross_border
        # Cross-border revenues are marketplace revenues, taken to be among
        # the elected revenues as far as they go.
        elected_before = clip(
            firm("firm_group_dst_alternative_charge_revenues", period), 0, group_uk
        )
        elected = elected_before - disregard * min_(cross_border, elected_before)
        other = max_(total - elected, 0)
        # s.48(4) step 3: each category's share of the allowance.
        elected_share = np.divide(
            elected, total, out=np.zeros_like(total), where=total > 0
        )
        elected_net = max_(elected - p.allowance * elected_share, 0)
        other_net = max_(other - p.allowance * (1 - elected_share), 0)
        # Step 4: operating margin after the s.50(3) expense disregard.
        expenses_before = max_(
            firm("firm_group_dst_relevant_operating_expenses", period), 0
        )
        cross_border_expenses = clip(
            firm("firm_group_dst_cross_border_expenses", period), 0, expenses_before
        )
        expenses = expenses_before - disregard * cross_border_expenses
        margin = np.divide(
            elected - expenses,
            elected,
            out=np.zeros_like(elected),
            where=elected > expenses,
        )
        group_amount = (
            p.alternative_charge.margin_multiplier * margin * elected_net
            + p.rate * other_net
        )
        share = np.divide(own, group_uk, out=np.zeros_like(own), where=group_uk > 0)
        return where(liable, group_amount * share, 0)
