from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nottingham_workplace_parking_levy(Variable):
    value_type = float
    entity = Firm
    label = "Nottingham Workplace Parking Levy"
    documentation = (
        "Nottingham Workplace Parking Levy paid by an employer for its licence "
        "for the licensing year starting 1 April (Nottingham City Council, "
        "Transport Act 2000 Part 3 Chapter 2; England): £592 per liable "
        "workplace parking place in 2026/27. An employer with 10 or fewer "
        "liable places gets a 100% discount and pays nothing; one with 11 or "
        "more pays on every liable place. Each model year reads the licensing "
        "year that starts in its April. Not modelled: places for Blue Badge "
        "holders and other exempt places, which the firm leaves out of its "
        "count."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.nottinghamcity.gov.uk/information-for-residents/transport-parking-and-streets/workplace-parking-levy/cost-of-a-wpl-licence/",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.local_authorities.road_charges.nottingham_workplace_parking_levy
        places = max_(firm("firm_nottingham_wpl_liable_places", period), 0)
        return where(
            places > p.small_employer_discounted_places,
            places * p.charge_per_place,
            0,
        )


class firm_nottingham_wpl_liable_places(Variable):
    value_type = float
    entity = Firm
    label = "Nottingham Workplace Parking Levy liable places"
    documentation = (
        "Liable workplace parking places the employer provides in Nottingham "
        "City for the licensing year (the most it provides on any day), "
        "excluding places for disabled Blue Badge holders and other exempt "
        "places. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
