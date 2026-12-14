from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class FlatRateCategory(Enum):
    ACCOUNTANCY_OR_BOOKKEEPING = "Accountancy or book-keeping"
    ADVERTISING = "Advertising"
    AGRICULTURAL_SERVICES = "Agricultural services"
    ANY_OTHER_ACTIVITY = "Any other activity not listed elsewhere"
    ARCHITECT_ENGINEER_OR_SURVEYOR = (
        "Architect, civil and structural engineer or surveyor"
    )
    BOARDING_OR_CARE_OF_ANIMALS = "Boarding or care of animals"
    BUSINESS_SERVICES_NOT_LISTED = "Business services that are not listed elsewhere"
    CATERING = "Catering services including restaurants and takeaways"
    COMPUTER_AND_IT_CONSULTANCY = "Computer and IT consultancy or data processing"
    COMPUTER_REPAIR = "Computer repair services"
    WASTE_OR_SCRAP = "Dealing in waste or scrap"
    ENTERTAINMENT_OR_JOURNALISM = "Entertainment or journalism"
    ESTATE_AGENCY_OR_PROPERTY_MANAGEMENT = (
        "Estate agency or property management services"
    )
    FARMING_OR_AGRICULTURE_NOT_LISTED = (
        "Farming or agriculture that is not listed elsewhere"
    )
    FILM_RADIO_TELEVISION_OR_VIDEO_PRODUCTION = (
        "Film, radio, television or video production"
    )
    FINANCIAL_SERVICES = "Financial services"
    FORESTRY_OR_FISHING = "Forestry or fishing"
    GENERAL_BUILDING_OR_CONSTRUCTION = "General building or construction services"
    HAIRDRESSING_OR_BEAUTY = "Hairdressing or other beauty treatment services"
    HIRING_OR_RENTING_GOODS = "Hiring or renting goods"
    HOTEL_OR_ACCOMMODATION = "Hotel or accommodation"
    INVESTIGATION_OR_SECURITY = "Investigation or security"
    LABOUR_ONLY_BUILDING_OR_CONSTRUCTION = (
        "Labour-only building or construction services"
    )
    LAUNDRY_OR_DRY_CLEANING = "Laundry or dry-cleaning services"
    LAWYER_OR_LEGAL_SERVICES = "Lawyer or legal services"
    LIBRARY_ARCHIVE_MUSEUM_OR_CULTURAL = (
        "Library, archive, museum or other cultural activity"
    )
    MANAGEMENT_CONSULTANCY = "Management consultancy"
    MANUFACTURING_FABRICATED_METAL = "Manufacturing fabricated metal products"
    MANUFACTURING_FOOD = "Manufacturing food"
    MANUFACTURING_NOT_LISTED = "Manufacturing that is not listed elsewhere"
    MANUFACTURING_YARN_TEXTILES_OR_CLOTHING = "Manufacturing yarn, textiles or clothing"
    MEMBERSHIP_ORGANISATION = "Membership organisation"
    MINING_OR_QUARRYING = "Mining or quarrying"
    PACKAGING = "Packaging"
    PHOTOGRAPHY = "Photography"
    POST_OFFICES = "Post offices"
    PRINTING = "Printing"
    PUBLISHING = "Publishing"
    PUBS = "Pubs"
    REAL_ESTATE_NOT_LISTED = "Real estate activity not listed elsewhere"
    REPAIRING_PERSONAL_OR_HOUSEHOLD_GOODS = "Repairing personal or household goods"
    REPAIRING_VEHICLES = "Repairing vehicles"
    RETAILING_FOOD_TOBACCO_NEWSPAPERS_OR_CHILDRENS_CLOTHING = (
        "Retailing food, confectionery, tobacco, newspapers or children's clothing"
    )
    RETAILING_PHARMACEUTICALS_MEDICAL_GOODS_OR_TOILETRIES = (
        "Retailing pharmaceuticals, medical goods, cosmetics or toiletries"
    )
    RETAILING_NOT_LISTED = "Retailing that is not listed elsewhere"
    RETAILING_VEHICLES_OR_FUEL = "Retailing vehicles or fuel"
    SECRETARIAL_SERVICES = "Secretarial services"
    SOCIAL_WORK = "Social work"
    SPORT_OR_RECREATION = "Sport or recreation"
    TRANSPORT_OR_STORAGE = (
        "Transport or storage, including couriers, freight, removals and taxis"
    )
    TRAVEL_AGENCY = "Travel agency"
    VETERINARY_MEDICINE = "Veterinary medicine"
    WHOLESALING_AGRICULTURAL_PRODUCTS = "Wholesaling agricultural products"
    WHOLESALING_FOOD = "Wholesaling food"
    WHOLESALING_NOT_LISTED = "Wholesaling that is not listed elsewhere"
    UNSET = "Not supplied"


class firm_flat_rate_category(Variable):
    label = "VAT flat rate scheme category of business"
    documentation = (
        "The category of business in the regulation 55K table that fixes the "
        "firm's flat rate percentage: the one its main business activity "
        "falls in, judged by expected turnover (reg 55K(3) to (4); VAT Notice "
        "733 section 4.8). Defaults to UNSET, which takes the category from "
        "the firm's SIC section (firm_flat_rate_category_derived_from_sic), "
        "or the rate for any other activity where that is unknown. A "
        "building firm whose materials are less than 10% of its building "
        "turnover is LABOUR_ONLY_BUILDING_OR_CONSTRUCTION."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = Enum
    possible_values = FlatRateCategory
    default_value = FlatRateCategory.UNSET
    reference = "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55K"
