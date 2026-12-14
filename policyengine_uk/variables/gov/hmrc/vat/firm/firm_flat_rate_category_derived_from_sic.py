from policyengine_uk.model_api import *
from policyengine_core.enums import EnumArray

from policyengine_uk.entities import Firm
from policyengine_uk.utils.flat_rate_scheme import SIC_SECTION_DEFAULT_CATEGORY
from policyengine_uk.variables.firm.vat.firm_flat_rate_category import (
    FlatRateCategory,
)


class firm_flat_rate_category_derived_from_sic(Variable):
    label = "VAT flat rate scheme category from the SIC section"
    documentation = (
        "PolicyEngine's default flat rate category for the firm's SIC "
        "section (SIC_SECTION_DEFAULT_CATEGORY in "
        "policyengine_uk/utils/flat_rate_scheme.py), used where "
        "firm_flat_rate_category is not supplied. HMRC publishes no mapping "
        "from SIC codes to categories; this one is a modelling assumption "
        "that gives each section its most likely category: A farming (6.5%), "
        "B mining or quarrying (10%), C manufacturing not listed elsewhere "
        "(9.5%), F general building (9.5%; labour-only building is 14.5%), G "
        "retailing not listed elsewhere (7.5%), H transport or storage "
        "(10%), I catering (12.5%), J computer and IT consultancy (14.5%), K "
        "financial services (13.5%), L real estate not listed elsewhere "
        "(14%), M management consultancy (14%), N business services not "
        "listed elsewhere (12%), R entertainment or journalism (12.5%), S "
        "hairdressing or beauty (13%), and any other activity (12%) for D, "
        "E, O, P, Q, T and U. UNSET where the section is unknown."
    )
    entity = Firm
    definition_period = YEAR
    value_type = Enum
    possible_values = FlatRateCategory
    default_value = FlatRateCategory.UNSET
    reference = "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55K"

    def formula(firm, period, parameters):
        sic_section = firm("firm_sic_section", period)
        # The category index for each SIC section, by the section's index.
        lookup = np.array(
            [
                FlatRateCategory[
                    SIC_SECTION_DEFAULT_CATEGORY.get(
                        section.name, FlatRateCategory.UNSET.name
                    )
                ].index
                for section in sic_section.possible_values
            ]
        )
        return EnumArray(lookup[np.asarray(sic_section)], FlatRateCategory)
