from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_is_wales_retail_property(Variable):
    value_type = bool
    entity = Firm
    label = (
        "Firm's Welsh property has a description that pays the retail (from "
        "2027-28, lower) multiplier"
    )
    documentation = (
        "Whether the firm's property in Wales is described on the local "
        "rating list as a kiosk, pharmacy, post office, shop, or shop and "
        "post office, with premises. From 2026-27 such properties with "
        "rateable value below £51,000 pay the Welsh retail multiplier (WSI "
        "2025/1163 reg 3). Local-list properties only. From 2027-28 WSI "
        "2026/133 renames it the lower multiplier and widens it to 37 "
        "descriptions, each with premises, so the flag then means any of "
        "them: bars, public houses and inns, cafés, restaurants and food "
        "courts, hotels, guest houses and hostels, cinemas, clubs, concert "
        "halls, fitness centres, galleries, gymnasiums, libraries, museums, "
        "music venues and theatres, as well as the shops, kiosks, pharmacies "
        "and post offices. Data that sets it for retail descriptions only "
        "understates who pays the lower multiplier from 2027-28. Ignored "
        "outside Wales."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = [
        "https://www.legislation.gov.uk/wsi/2025/1163/made",
        "https://www.legislation.gov.uk/wsi/2026/133/made",
    ]
