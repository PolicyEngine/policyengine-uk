from policyengine_uk.model_api import *


class would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = (
        "Would receive PIP or ADP daily living, Pension Age Disability Payment "
        "or Scottish adult DLA care but for a hospital stay"
    )
    documentation = (
        "Whether this person would be in receipt of the daily living component "
        "of Personal Independence Payment or Adult Disability Payment at the "
        "standard or enhanced rate, Pension Age Disability Payment, or the "
        "care component of Scottish adult Disability Living Allowance at the "
        "highest or middle rate, but for those benefits' hospital in-patient "
        "rules. State Pension Credit Regulations 2002 Sch I para 1(2)(ba) to "
        "(bd) treat such a person as in receipt for the couple head of the "
        "severe disability addition (para 1(1)(b)) only. Unlike para 1(2)(b), "
        "these heads do not by themselves withhold the reg 6(5)(b) double "
        "rate; a carer benefit for either partner, or the other partner's "
        "reliance on para 1(2)(b), still does. PolicyEngine UK's datasets do "
        "not set this input, so it defaults to false."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/I/paragraph/1",
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
    )
