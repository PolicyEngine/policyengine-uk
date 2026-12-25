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
        "It says which benefit, not whether there is one: "
        "is_cared_for_by_carer_benefit_recipient says that one is paid, and "
        "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay "
        "that one stopped. For a carer with more than one, enter the first that "
        "applies of Carer's Allowance, the carer element and Carer Support "
        "Payment. The model does not compare a stated benefit with what the "
        "carers in the household receive: where "
        "is_cared_for_by_carer_benefit_recipient is not entered, someone stated "
        "to have a carer on the carer element can still be given one on Carer's "
        "Allowance. If it is not stated, the model takes a benefit that stopped "
        "to be one that the scheme lists, and works out a paid one from the "
        "carers in the household. It does not affect Housing Benefit or Pension "
        "Credit, which list all three. "
        "council_tax_reduction_pensioner_severe_disability_premium reads it, "
        "for a couple whom the hospital rules reach."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/6",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1/paragraph/7",
    )
