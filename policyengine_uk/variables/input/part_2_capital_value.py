from policyengine_uk.model_api import *
from policyengine_uk.utils.part_2_capital import PART_2_CAPITAL_SCHEDULES


class part_2_capital_value(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    label = "Value of Part 2 capital"
    reference = (
        *PART_2_CAPITAL_SCHEDULES,
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/44",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/45",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/49",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/41",
        "https://assets.publishing.service.gov.uk/media/5a7ec5d840f0b6230268b71f/hbgm-bp1-assessment-of-capital.pdf",
        "https://www.legislation.gov.uk/uksi/2012/2885/pdfs/uksiem_20122885_en.pdf",
    )
    documentation = (
        "Total value of the person's capital in Part II of the Pension "
        "Credit capital schedule and Part 2 of the "
        "pension-age Housing Benefit and pensioner Council Tax Reduction "
        "capital schedules. Report each person's share as the scheme assesses "
        "it, valued under that scheme's capital rules. Keep those values out "
        "of the ordinary capital inputs. For example, HB (SPC) reg 45 values "
        "UK capital at its current market or surrender value, less 10% where "
        "sale costs arise and less the amount of any encumbrance secured on "
        "the asset. Reg 49 generally uses equal shares of jointly held capital. "
        "Report retained Equitable Life payments separately in "
        "equitable_life_payment_capital. Pension Credit excludes Part 2 "
        "capital from deemed income. The Great Britain pension-age Housing "
        "Benefit general route excludes it from tariff income and the capital "
        "limit under HB (SPC) reg 44(2), following DWP HBGM BP1 para P1.210. "
        "The Sch 6 Part 2 heading and Sch 5 para 24 label support a literal reading "
        "that counts it for the limit. On the pensioner Council Tax Reduction "
        "general route, English and Welsh councils exclude it from both under "
        "their Council Tax Benefit lineage (SI 2012/2885 Explanatory Memorandum "
        "para 7.5 and DWP HBGM BP1 para P1.210). Scotland's "
        "pensioner Council Tax Reduction general route counts Part 2 capital "
        "for the limit under reg 41(2) and excludes it from tariff income "
        "under reg 31(11)(b). "
        "This input defaults to nil."
    )
