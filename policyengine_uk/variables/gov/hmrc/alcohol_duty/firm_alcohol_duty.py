import numpy as np

from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments

# Each Schedule 9 product category below 8.5%: the gov.hmrc.alcohol_duty.rates
# key for its full (Schedule 7) rate and for its draught (Schedule 8) rate.
# The category also names its inputs and its small producer relief tables.
CATEGORIES = {
    "non_spirits_below_3_5": ("low", "draught_low"),
    "spirits_below_3_5": ("low", "draught_low"),
    "cider_3_5_to_8_5": ("cider", "draught_cider"),
    "beer_3_5_to_8_5": ("beer", "draught_other"),
    "wine_and_other_fermented_3_5_to_8_5": ("other", "draught_other"),
    "spirits_3_5_to_8_5": ("other", "draught_other"),
}


KINDS = ("non_draught", "draught")
COLUMNS = ("marginal", "cumulative")


def small_producer_tables(discount):
    """Every leaf of the Schedule 9 tables, keyed
    ``{kind}.{category}.{column}.{band}.{threshold|amount}``, to segment the
    fiscal year jointly with the rates. ``discount`` is the
    gov.hmrc.alcohol_duty.small_producer_relief.discount node, undated."""
    leaves = {}
    for kind in KINDS:
        for category in CATEGORIES:
            table = discount.children[kind].children[category]
            for column in COLUMNS:
                for band, bracket in enumerate(table.children[column].brackets):
                    for part in ("threshold", "amount"):
                        key = f"{kind}.{category}.{column}.{band}.{part}"
                        leaves[key] = bracket.children[part]
    return leaves


def small_producer_discount(segment, kind, category, bands, production):
    """The s.59 duty discount in £ per litre of alcohol, rounded up to the
    penny, from the table in force in ``segment``: (C + M(A - S)) / A for
    the band whose start threshold A exceeds and whose end threshold it does
    not exceed (s.59(5))."""

    def column(name, part):
        return np.array(
            [
                getattr(segment, f"{kind}.{category}.{name}.{band}.{part}")
                for band in range(bands)
            ],
            dtype=float,
        )

    thresholds = column("marginal", "threshold")
    band = np.clip(
        np.searchsorted(thresholds, production, side="left") - 1, 0, bands - 1
    )
    start = thresholds[band]
    marginal = column("marginal", "amount")[band]
    cumulative = column("cumulative", "amount")[band]
    divisor = np.where(production > 0, production, 1)
    pence = (cumulative + marginal * (production - start)) / divisor * 100
    # Round off float noise before rounding up, so 18.91 stays 18.91.
    return np.ceil(np.round(pence, 6)) / 100


class firm_alcohol_duty(Variable):
    value_type = float
    entity = Firm
    label = "Alcohol duty paid by the firm"
    documentation = (
        "Alcohol duty on the alcoholic products the firm releases for "
        "consumption at the excise duty point, as producer, importer or "
        "warehousekeeper (Finance (No. 2) Act 2023 ss.47-49). Litres of "
        "alcohol in each Schedule 9 product category below 8.5%, draught or "
        "not, bear the Schedule 7 or Schedule 8 rate for that category; "
        "products from 8.5% to 22% bear the high rate and those above 22% "
        "the spirits rate. While the s.115 easement ran (to 31 January "
        "2025), wine from 11.5% to 14.5% is charged as if of 12.5% "
        "strength. The gov.hmrc.alcohol_duty.rates schedule that household "
        "alcohol_duty reads is day-weighted over the fiscal year, so a rate "
        "reform moves both. Small producer relief (ss.54-59) applies to "
        "products below 8.5% when firm_alcohol_small_producer is true and "
        "the relevant production amount firm_alcohol_production_hectolitres "
        "is above 0 and not above the small production limit: the discount "
        "(C + M(A - S)) / A from the Schedule 9 table for the category, "
        "rounded up to the penny, is taken from the rate in each segment. "
        "The Schedule 9 tables keep their statutory dates and segment the "
        "year with the rates, so each part of the year pairs a rate with the "
        "table in force with it (Finance Act 2025 s.63(6), Finance Act 2026 "
        "s.89(6)), and a change to a table alone also opens a segment. The "
        "discounted rate is floored at 0 as a guard; under matched tables "
        "the first band's discount does not exceed the rate. The under-8.5% "
        "test (s.55(1)(a)) is carried by the inputs: only the twelve inputs "
        "below 8.5% get relief. Before 2024-25 the duty is 0: the regime "
        "started on 1 August 2023 and the earlier duties are not modelled. "
        "Not modelled: the reliefs and exemptions in Chapters 4 and 6; the "
        "s.58(c) exclusion of products made after the year's production "
        "passes the limit; one relevant production amount serves the whole "
        "fiscal year, so products made from 1 February, in the next "
        "production year (s.54(4)), keep the earlier year's amount; SPR "
        "rates fixed at the production date; merger and Northern Ireland "
        "rules. This is a term of firm_tax only: household alcohol_duty "
        "taxes the same goods, so it must not be added to gov_tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/part/2",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/7",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/8",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/9",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/115",
    )

    def formula_2024(firm, period, parameters):
        p = parameters(period).gov.hmrc.alcohol_duty
        production = np.asarray(
            firm("firm_alcohol_production_hectolitres", period), dtype=float
        )
        relieved = (
            firm("firm_alcohol_small_producer", period)
            & (production > 0)
            & (production <= p.small_producer_relief.small_production_limit)
        )
        tables = p.small_producer_relief.discount
        relievable = [
            (
                kind,
                category,
                key,
                len(tables[kind][category].marginal.thresholds),
                max_(firm(f"firm_alcohol_lpa_{category}{suffix}", period), 0),
            )
            for category, (rate, draught_rate) in CATEGORIES.items()
            for kind, suffix, key in (
                ("non_draught", "", rate),
                ("draught", "_draught", draught_rate),
            )
        ]
        high = max_(firm("firm_alcohol_lpa_8_5_to_22", period), 0)
        above_22 = max_(firm("firm_alcohol_lpa_above_22", period), 0)
        easement_litres = max_(firm("firm_alcohol_wine_easement_litres", period), 0)
        easement_alcohol = max_(firm("firm_alcohol_wine_easement_lpa", period), 0)
        alcohol_duty = parameters.gov.hmrc.alcohol_duty
        schedule = {
            **alcohol_duty.rates.children,
            **small_producer_tables(
                alcohol_duty.small_producer_relief.children["discount"]
            ),
        }
        total = 0
        # Which wine input each part of the year charges, from the schedule
        # itself, so a reform to the easement's dates moves the check below.
        reads_litres = reads_alcohol = False
        for segment, share in fiscal_year_segments(schedule, period.start.year):
            reads_litres |= bool(np.any(segment.wine_easement))
            reads_alcohol |= not bool(np.all(segment.wine_easement))
            duty = high * segment.high + above_22 * segment.spirits
            wine = where(
                segment.wine_easement,
                easement_litres * p.wine_easement_abv,
                easement_alcohol,
            )
            duty += wine * segment.high
            for kind, category, key, bands, litres in relievable:
                discount = small_producer_discount(
                    segment, kind, category, bands, production
                )
                rate = getattr(segment, key) - where(relieved, discount, 0)
                duty += litres * max_(rate, 0)
            total += duty * share
        one_without_the_other = (
            reads_litres & (easement_litres == 0) & (easement_alcohol > 0)
        ) | (reads_alcohol & (easement_alcohol == 0) & (easement_litres > 0))
        if np.any(one_without_the_other):
            year = period.start.year
            raise ValueError(
                f"firm_alcohol_duty for {year}-{str(year + 1)[2:]}: "
                f"{int(np.sum(one_without_the_other))} firm(s) supply only one "
                "of firm_alcohol_wine_easement_litres and "
                "firm_alcohol_wine_easement_lpa, and the one left at 0 is "
                "charged in this year, so their wine would be under-taxed. Both "
                "describe the same wine: supply the litres of product and the "
                "litres of alcohol together."
            )
        return total
