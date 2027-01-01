from policyengine_uk.model_api import *


class PensionCreditNonDependantException(Enum):
    NONE = "None of these"
    ADDITIONAL_SPOUSE = "Another wife or husband of the claimant"
    CHARITY_CARER = "Live-in carer engaged by a charity that charges for the care"
    LODGER_HOUSEHOLD = "Member of a paying lodger's household"
    CO_OWNER = "Owns the home together with the claimant or partner"
    HOME_ELSEWHERE = "Normally has a home somewhere else"
    YOUTH_TRAINING_ALLOWANCE = "Receives a youth training allowance"


class pension_credit_non_dependant_exception(Variable):
    value_type = Enum
    possible_values = PensionCreditNonDependantException
    default_value = PensionCreditNonDependantException.NONE
    entity = Person
    label = "Reason this person brings no deduction from Pension Credit housing costs"
    definition_period = YEAR
    documentation = (
        "Pension Credit takes a weekly deduction from eligible housing costs "
        "(pension_credit_eligible_housing_costs) for most adults who live with "
        "the claimant. The model recognises most of the people who bring no "
        "deduction from its other inputs. It can't recognise the ones below, so "
        "enter them here. Without an entry the person brings a deduction. "
        "ADDITIONAL_SPOUSE: a further wife or husband of the claimant in a "
        "polygamous marriage. "
        "CHARITY_CARER: a carer who lives in the home to care for the claimant "
        "or partner, engaged by a charity or voluntary organisation that "
        "charges them for the care. The carer's partner brings no deduction "
        "either. "
        "LODGER_HOUSEHOLD: someone who belongs to the household of a lodger who "
        "pays the claimant a commercial rent, but whom you enter in a benefit "
        "unit of their own, such as the lodger's adult son. The lodger's own "
        "benefit unit needs no entry. A close relative of the claimant or "
        "partner still brings a deduction. "
        "CO_OWNER: someone who owns the home together with the claimant or "
        "partner. The co-owner's partner brings no deduction either. A co-owner "
        "whose family enters eligible costs or qualifying mortgage debt is "
        "recognised automatically and shares deductions for other people. Enter "
        "CO_OWNER as well if another adult in the home has leave pay or a "
        "reported award, because that can switch the automatic rule off. "
        "HOME_ELSEWHERE: someone who stays with the claimant but whose home is "
        "normally another dwelling. "
        "YOUTH_TRAINING_ALLOWANCE: someone who receives a training allowance "
        "for youth training under section 2 of the Employment and Training Act "
        "1973 or of the Enterprise and New Towns (Scotland) Act 1990. An "
        "apprentice's wage is not such an allowance. "
        "These exceptions also affect the loan when Pension Credit housing "
        "costs and Support for Mortgage Interest share a deduction."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/II/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/III/paragraph/1",
    )
