from policyengine_uk.model_api import *


class CarerBenefitForCaringForThisPerson(Enum):
    NOT_STATED = "Not stated"
    CARERS_ALLOWANCE = "Carer's Allowance"
    UNIVERSAL_CREDIT_CARER_ELEMENT = "Universal Credit carer element"
    CARER_SUPPORT_PAYMENT = "Carer Support Payment"


class carer_benefit_for_caring_for_this_person(Variable):
    value_type = Enum
    possible_values = CarerBenefitForCaringForThisPerson
    default_value = CarerBenefitForCaringForThisPerson.NOT_STATED
    entity = Person
    label = "Carer benefit for caring for this person"
    documentation = (
        "Which carer benefit someone is paid for caring for this person, or "
        "was paid until this person's hospital stay stopped it. Enter it for "
        "the person cared for, not the carer. Council Tax Reduction schemes do "
        "not all list the same ones: Wales does not list Carer Support Payment, "
        "and Universal Credit's carer element counts only from 2016-17 in "
        "England and Scotland and from 2017-18 in Wales. "
        "It says which benefit, not whether there is one, except in a home "
        "where a couple's carer award stopped and a carer lives: there the "
        "model takes one to be paid for this person. Otherwise "
        "is_cared_for_by_carer_benefit_recipient says that one is paid, and "
        "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay "
        "that one stopped. For a carer with more than one, enter one that the "
        "scheme lists. Where is_cared_for_by_carer_benefit_recipient is entered, "
        "the model does not compare a stated benefit with what the carers in the "
        "household receive. Where it is not, the carer is taken to be one in the "
        "household, unless nobody there could be, and counts only if one who could be this person's gets a benefit that "
        "the scheme lists. If no benefit is stated, the model takes a "
        "benefit that stopped to be one that the scheme lists. It takes a paid "
        "one to be listed unless a carer in the household who could be this "
        "person's gets only a benefit that the scheme leaves out. Where another "
        "carer in the household who could be this person's gets a benefit that "
        "the scheme lists, a couple with no premium under the shared rules "
        "still get none. Pension "
        "Credit doesn't read it. Housing Benefit lists all three, and reads it "
        "only in a home where a couple's carer award stopped: for whom the "
        "carers in the home care, and, before Universal Credit's carer element "
        "counted there, whose carer is left out. "
        "council_tax_reduction_pensioner_severe_disability_premium reads it, "
        "and so does council_tax_reduction_severe_disability_premium in "
        "Scotland and Wales, for a couple whom the hospital rules reach."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
    )
