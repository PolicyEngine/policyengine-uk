from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

from policyengine_uk.variables.firm.sector_levies.meat_controls.firm_ni_meat_establishment_type import (
    NIMeatEstablishmentType,
)

# Annex C fills the discount bands with hours in this order of grade.
GRADES = ("official_veterinarian", "senior_meat_inspector", "official_auxiliary")


class firm_ni_meat_controls_charge(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland meat official controls charge"
    documentation = (
        "Charge for official controls at the firm's approved meat "
        "establishment in Northern Ireland, delivered by DAERA for the Food "
        "Standards Agency (EU Regulation 2017/625 arts 79 to 81 as it applies "
        "in Northern Ireland; charges guide 2026-27). Core hours of each grade "
        "times its Annex A hourly rate, less the Annex C discount: 90%, 75% "
        "and 31% on cumulative yearly hours in three bands (poultry up to 675, "
        "1,947 and 4,050 hours; red meat and game up to 240, 792 and 3,021), "
        "then none, with hours filled in the order official veterinarian, "
        "senior meat inspector, official auxiliary. Cutting plants get no "
        "discount. Exact only for an establishment with core hours alone; any "
        "other supplies its whole net charge, which is added. The yearly "
        "ladder ignores the guide's monthly one-twelfth allocation. Rates from "
        "29 March 2026 carry forward (not a forecast)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://assets.publishing.service.gov.uk/media/6a181d7759fb7a60f827f436/Charges_guide_for_Northern_Ireland__2026-27.pdf",
        "https://www.gov.uk/government/publications/charges-for-controls-in-meat-premises",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.fsa.northern_ireland.meat_controls
        kind = firm("firm_ni_meat_establishment_type", period)
        types = kind.possible_values
        cumulative = np.zeros(firm.count)
        charge = 0
        for grade in GRADES:
            hours = max_(firm(f"firm_ni_meat_controls_{grade}_core_hours", period), 0)
            start = cumulative
            cumulative = cumulative + hours
            discounted_hours = select(
                [kind == types.POULTRY, kind == types.RED_MEAT_OR_GAME],
                [
                    p.discount.poultry.calc(cumulative)
                    - p.discount.poultry.calc(start),
                    p.discount.red_meat_and_game.calc(cumulative)
                    - p.discount.red_meat_and_game.calc(start),
                ],
                0,
            )
            charge = charge + p.hourly_rate[grade] * (hours - discounted_hours)
        supplied = max_(firm("firm_ni_meat_controls_charge_supplied", period), 0)
        return charge + supplied
