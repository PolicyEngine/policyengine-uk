from datetime import date

from policyengine_uk.model_api import *


class uc_mif_suspended_share(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Share of the year with Universal Credit minimum income floor suspended"
    documentation = (
        "Share of the tax year for which the normal floor top-up is waived. "
        "Assume review at the start of staged restoration and an assessment "
        "period ending that day. Supply the actual share for later reviews, "
        "remaining start-up months or discretionary extensions."
    )
    reference = [
        "https://www.legislation.gov.uk/uksi/2021/807/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2020/53/regulation/2/made",
    ]

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.work_requirements.mif_suspension
        year = period.start.year
        start = date(year, 4, 6)
        end = date(year + 1, 4, 6)
        first = max(start, date(*p.start))
        last = min(date(*p.review_start), date(*p.review_end))
        days = max(0, min((end - first).days, (last - first).days + 1))
        share = days / (end - start).days
        # SR 2020/53 permits a zero threshold. Only the full 2020-21
        # suspension is assumed for NI, without importing GB review dates.
        if not share and not p.northern_ireland:
            return 0
        country = person.household("country", period)
        return where(
            country == country.possible_values.NORTHERN_IRELAND,
            p.northern_ireland,
            share,
        )
