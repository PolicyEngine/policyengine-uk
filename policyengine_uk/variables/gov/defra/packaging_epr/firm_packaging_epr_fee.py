from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.packaging_epr import MATERIALS


class firm_packaging_epr_fee(Variable):
    value_type = float
    entity = Firm
    label = "Packaging EPR disposal and administration fees paid by the firm"
    documentation = (
        "Disposal and administration fees the firm pays to PackUK under "
        "packaging extended producer responsibility for the assessment year "
        "that starts on 1 April of the model year (regs 60 to 65), as "
        "published in one fee per tonne: for a large producer that is not a "
        "charity, the household packaging tonnes of each material times the "
        "fee per tonne, with the red and green shares at the red and green "
        "fees and the rest at the amber (base) fee. Packaging not assessed "
        "belongs in the red share (reg 64(8)); with no shares supplied the "
        "fee is the amber fee on all tonnes. The tonnes are those "
        "supplied in the calendar year before the model year. The red share "
        "is limited to 0 to 1 and the green share to what red leaves; the "
        "same shares apply to every material. Negative tonnes count as 0. "
        "The fees are the published pounds per tonne, rounded to £1, which "
        "cover the disposal fee and the administration fee (PackUK's own, "
        "public information and bad debt costs); 2025 "
        "has no modulation, and years after 2026 carry the 2026 fees "
        "forward. The fee is 0 before the 2025 assessment year. In law it "
        "is a fee, but the ONS classes it as a tax on products; it is kept "
        "out of firm_tax, firm_only_tax and firm_borne_tax by design, and is "
        "a term of firm_statutory_cost. Not modelled: the company group "
        "test (set firm_is_large_packaging_producer), offsets, deposit "
        "items and the seller class (leave them out of the tonnes), "
        "registration charges, compliance scheme fees, recycling evidence "
        "(PRN and PERN) costs, recalculation, interest and late payment "
        "sanctions; from 1 January 2026, a producer that stopped being a "
        "producer before the assessment year (reg 60(1)(a)); deferred "
        "modulation for online marketplace operators (reg 64(13)); and a "
        "registered group's holding company paying for its members (Sch 9 "
        "para 6)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/12",
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/23",
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/24",
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/57",
        "https://www.legislation.gov.uk/uksi/2024/1332/part/5/chapter/3",
        "https://www.legislation.gov.uk/uksi/2024/1332/regulation/61",
        "https://www.legislation.gov.uk/uksi/2024/1332/schedule/9",
        "https://www.gov.uk/government/publications/extended-producer-responsibility-for-packaging-2025-base-fees/extended-producer-responsibility-for-packaging-2025-base-fees",
        "https://www.gov.uk/government/publications/confirmed-fees-2026-to-2027-extended-producer-responsibility-for-packaging/extended-producer-responsibility-for-packaging-confirmed-fees-2026-to-2027",
    )

    def formula(firm, period, parameters):
        f = parameters(period).gov.defra.packaging_epr.disposal_fee
        red = min_(max_(firm("firm_packaging_red_share", period), 0), 1)
        green = min_(max_(firm("firm_packaging_green_share", period), 0), 1 - red)
        # Amber is what red and green leave, as before; with the red share
        # at its default it is the supplied amber share.
        amber = 1 - red - green
        fee = 0
        for material in MATERIALS:
            tonnes = max_(
                firm(f"firm_packaging_household_tonnes_{material}", period), 0
            )
            per_tonne = (
                red * f.red[material]
                + green * f.green[material]
                + amber * f.amber[material]
            )
            fee = fee + tonnes * per_tonne
        large = firm("firm_is_large_packaging_producer", period)
        charity = firm("firm_is_charity", period)
        return where(large & ~charity, fee, 0)
