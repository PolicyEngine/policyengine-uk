from policyengine_uk.model_api import *


class firm_fmd_swine_fever_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Compensation received for animals slaughtered for foot-and-mouth disease or swine fever"
    documentation = (
        "An amount supplied, not a computed rule: compensation the Secretary "
        "of State paid the firm in the year for animals slaughtered to "
        "control foot-and-mouth disease or swine fever (Animal Health Act "
        "1981 Sch. 3, England, Wales and Scotland). It is Exchequer support. "
        "For foot-and-mouth disease the law pays the value of an affected "
        "animal immediately before it became affected, and of any other "
        "animal immediately before it was slaughtered. For swine fever it "
        "pays one half of the value of an affected animal immediately before "
        "it became affected, and the full value of any other animal. Only a "
        "valuation gives an animal's value, so the firm supplies the amount. "
        "Defaults to 0. It is not netted off any tax."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/1981/22/schedule/3",)
