from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_skills_charge_certificates(Variable):
    value_type = float
    entity = Firm
    label = "Certificates of sponsorship liable to the immigration skills charge"
    documentation = (
        "Number of certificates of sponsorship the firm assigned in the year "
        "to skilled workers on which the immigration skills charge is due "
        "(Immigration Skills Charge Regulations 2017 reg. 3), after the "
        "exemptions in reg. 4 (listed occupation codes, short graduate "
        "trainee transfers, further certificates that do not extend the "
        "first, students switching, entry clearance under 6 months, Scale-up "
        "Workers and EU intra-corporate transferees, and a later certificate "
        "for the same role where the first was exempt under reg. 4(d), reg. "
        "4(e); reg. 4(a) was replaced on 16 December 2025, and reg. 4(g) and "
        "(h) apply from 1 January 2023) and the transitional exemption in reg. "
        "7. Each certificate is counted once, whatever its length; the 6-month "
        "periods beyond the first 12 months go in "
        "firm_skills_charge_further_six_month_periods. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/499/regulation/3",
        "https://www.legislation.gov.uk/uksi/2017/499/regulation/4",
    )
