from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_skills_charge_further_six_month_periods(Variable):
    value_type = float
    entity = Firm
    label = (
        "Further 6-month periods on certificates liable to the immigration "
        "skills charge"
    )
    documentation = (
        "Over the certificates in firm_skills_charge_certificates, the number "
        "of periods of 6 months, or part of 6 months, of prospective "
        "employment beyond the first 12 months (Immigration Skills Charge "
        "Regulations 2017 Schedule). A certificate of 12 months or less "
        "counts 0, one of 36 months counts 4 and one of 60 months counts 8. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2017/499/schedule"
