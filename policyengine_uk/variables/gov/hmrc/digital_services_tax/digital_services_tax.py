from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

# The categories of revenues in Finance Act 2020 s.48(3).
CATEGORIES = ("social_media", "search_engine", "online_marketplace")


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
        "revenues is disregarded in the group's total UK revenues; where the "
        "online marketplace is elected, the disregard comes off its revenues "
        "and half of the cross-border expenses off its expenses. The £25 "
        "million allowance is shared between the categories in proportion "
        "to their revenues (s.48(4) step 3). Each elected category (social "
        "media, search engine, online marketplace) is charged separately at "
        "0.8 times its operating margin, (revenues less relevant operating "
        "expenses) over revenues and nil where expenses are at least the "
        "revenues (step 4), times its net revenues; the rest is charged at "
        "2% (step 5). Each member pays its share of the group amount in "
        "proportion to its UK revenues before the disregard. With no "
        "election or claim it is 2% of the group's UK revenues above £25 "
        "million, shared by UK revenues (s.47). Not modelled: the reduction "
        "of the allowance for a period shorter than a year (s.48(5))."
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
        share = np.divide(own, group_uk, out=np.zeros_like(own), where=group_uk > 0)
        # s.47, the charge with no election and no cross-border claim.
        ordinary = where(liable, p.rate * max_(group_uk - p.allowance, 0) * share, 0)
        with_election_or_claim, amount = _charge_with_election_or_claim(
            firm, period, p, own, group_uk, group_world
        )
        return where(with_election_or_claim, amount, ordinary)


def _charge_with_election_or_claim(firm, period, p, own, group_uk, group_world):
    """The charge under s.48 and s.50, and the firms that elect or claim.

    It is worked out in double precision: sharing the allowance between the
    categories divides and multiplies by revenues of hundreds of millions,
    which moves a single-precision charge by pennies.
    """
    own, group_uk, group_world = (
        amount.astype(np.float64) for amount in (own, group_uk, group_world)
    )
    # The election per category (s.48(1) to (3)): 0 where not elected.
    elected_before = {
        category: clip(
            firm(
                f"firm_group_dst_{category}_alternative_charge_revenues", period
            ).astype(np.float64),
            0,
            group_uk,
        )
        for category in CATEGORIES
    }
    elected_total = sum(elected_before.values())
    group_uk = max_(group_uk, elected_total)
    group_world = max_(group_world, group_uk)
    liable = (group_world > p.threshold.worldwide_revenues) & (
        group_uk > p.threshold.uk_revenues
    )
    disregard = p.cross_border_relief.disregarded_share
    # s.50(2): half of the cross-border marketplace revenues is left out of
    # step 1, from the marketplace category if elected and otherwise from
    # the revenues outside the election.
    marketplace = elected_before["online_marketplace"]
    marketplace_elected = marketplace > 0
    cross_border = clip(
        firm("firm_group_dst_cross_border_revenues", period).astype(np.float64),
        0,
        where(marketplace_elected, marketplace, group_uk - elected_total),
    )
    total = group_uk - disregard * cross_border

    def net_of_allowance(revenues):
        # Step 3: revenues less the category's share of the allowance.
        allowance = np.divide(
            p.allowance * revenues, total, out=np.zeros_like(total), where=total > 0
        )
        return max_(revenues - allowance, 0)

    group_amount = np.zeros_like(total)
    elected_after = np.zeros_like(total)
    for category, revenues in elected_before.items():
        expenses = max_(
            firm(
                f"firm_group_dst_{category}_relevant_operating_expenses", period
            ).astype(np.float64),
            0,
        )
        if category == "online_marketplace":
            revenues = revenues - disregard * where(
                marketplace_elected, cross_border, 0
            )
            expenses = expenses - disregard * clip(
                firm("firm_group_dst_cross_border_expenses", period), 0, expenses
            )
        # Step 4: the operating margin, nil where expenses reach revenues.
        margin = np.divide(
            revenues - expenses,
            revenues,
            out=np.zeros_like(total),
            where=revenues > expenses,
        )
        # Step 5.
        group_amount += (
            p.alternative_charge.margin_multiplier * margin * net_of_allowance(revenues)
        )
        elected_after += revenues
    group_amount += p.rate * net_of_allowance(max_(total - elected_after, 0))
    share = np.divide(own, group_uk, out=np.zeros_like(own), where=group_uk > 0)
    amount = where(liable, group_amount * share, 0)
    return (elected_total > 0) | (cross_border > 0), amount
