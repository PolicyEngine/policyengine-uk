from policyengine_uk.model_api import *


class has_flexibly_accessed_pension(Variable):
    value_type = bool
    entity = Person
    label = "Has flexibly accessed a pension"
    documentation = (
        "Whether the person first flexibly accessed pension rights in this or "
        "an earlier tax year (FA 2004 s. 227G), for example by drawing income "
        "from flexi-access drawdown or taking an uncrystallised funds pension "
        "lump sum. Taking only a tax-free lump sum, an ordinary lifetime "
        "annuity or an ordinary defined-benefit pension does not count, but an "
        "annuity whose payments can fall, or a pension from a scheme paying "
        "fewer than 11 others, can. The money purchase annual "
        "allowance then applies. In the year of first access only later "
        "contributions count in law; the model counts the whole year's. "
        "Surveys do not record flexible access, so the default is no."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/2004/12/section/227G"
