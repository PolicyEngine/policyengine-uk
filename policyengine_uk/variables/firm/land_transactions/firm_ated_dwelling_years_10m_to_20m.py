from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ated_dwelling_years_10m_to_20m(Variable):
    value_type = float
    entity = Firm
    label = "ATED chargeable dwelling-years, £10 million to £20 million"
    documentation = (
        "Chargeable dwelling-years for the annual tax on enveloped dwellings in the "
        "band more than £10 million but not more than £20 million: the sum, over the "
        "firm's single-dwelling interests with a taxable value in that band, of the "
        "days in the chargeable period beginning on 1 April of the model year on which "
        "the firm is within the charge and the day is not relievable, divided by the "
        "days in that period (Finance Act 2013 ss.94, 99, 132). A dwelling held all "
        "year and never relieved counts 1; one within the charge for 90 of 365 days "
        "counts 90/365. Relievable days, for example of letting, development, trading "
        "or a farmhouse (ss.133-150), count 0, once s.135 has taken relief away for "
        "occupation by a non-qualifying individual. Leave out exempt dwellings, such "
        "as those of charities and public bodies. The firm supplies the band, from the "
        "taxable value on its return: the model does not value dwellings. Individuals "
        "are not within the charge, so a sole trader or a partnership of individuals "
        "leaves this at 0. Negative values are treated as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/ukpga/2013/29/section/94",
        "https://www.legislation.gov.uk/ukpga/2013/29/section/99",
        "https://www.legislation.gov.uk/ukpga/2013/29/section/132",
        "https://www.legislation.gov.uk/ukpga/2013/29/section/135",
    )
