from policyengine_uk.model_api import *


class support_for_mortgage_interest_loan_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "mortgage and home loan debt that Support for Mortgage Interest covers"
    documentation = (
        "The amount the family still owes on loans that qualify for Support for "
        "Mortgage Interest on the home they live in: for a claimant of Universal "
        "Credit, any loan secured on the home; for the older benefits and "
        "Pension Credit, a loan taken out to buy the home or to make certain "
        "repairs and improvements. If someone outside the family owes part of a "
        "loan, enter the family's share. If that person lives in the same "
        "household, enter their share for their own family: a family with a debt "
        "here counts as a co-owner, and any other family as non-dependants. "
        "For a finance arrangement without interest, enter the price the "
        "provider paid less what the family has paid off. Leave out arrears, and "
        "most loans taken out while already on one of the older benefits or "
        "Pension Credit. The debt is taken at the "
        "date of the first loan payment and brought up to date only on each "
        "anniversary of it. For someone whose benefit already included help "
        "with mortgage interest on 5 April 2018, it is brought up to date on "
        "the anniversary of the date when the benefit first included that help. "
        "Nil unless entered: "
        "mortgage_debt also holds debt on other property, so it does not fill "
        "this."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/3",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11",
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/12",
        "https://www.legislation.gov.uk/uksi/2017/725/schedule/1",
    )
