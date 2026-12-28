from policyengine_uk.model_api import *


class firm_eu_ets_allowance_cost(Variable):
    value_type = float
    entity = Firm
    label = "EU ETS allowance cost of a Northern Ireland electricity generator"
    documentation = (
        "An amount supplied by the firm, not a computed rule: what a Northern "
        "Ireland electricity generator paid in the year, in pounds, for the "
        "EU Emissions Trading System allowances it must surrender beyond any "
        "it holds free of charge. GOV.UK says these generators remain in the "
        "EU system; the UK scheme has its own inputs. Allowances are bought "
        "at auction or on the market in euros, and the model holds no EU "
        "price. Do not enter the same emissions in firm_uk_ets_emissions. "
        "Like firm_uk_ets_cost it is a cost, not a tax: a term of "
        "firm_borne_tax, outside firm_tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/participating-in-the-uk-ets/participating-in-the-uk-ets"
