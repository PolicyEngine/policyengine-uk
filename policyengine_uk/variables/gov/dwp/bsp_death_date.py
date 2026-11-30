from policyengine_uk.model_api import *


class bsp_death_date(Variable):
    value_type = int
    entity = Person
    label = "Date of death for Bereavement Support Payment"
    documentation = "The partner's date of death in YYYYMMDD format. Zero means the date is unknown."
    definition_period = ETERNITY
    unit = "date"
    reference = "https://www.legislation.gov.uk/ukpga/2014/19/section/30"
