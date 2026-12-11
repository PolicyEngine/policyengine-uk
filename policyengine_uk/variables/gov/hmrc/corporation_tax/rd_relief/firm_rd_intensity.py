from policyengine_uk.model_api import *


class firm_rd_intensity(Variable):
    value_type = float
    entity = Firm
    label = "Firm R&D intensity"
    documentation = (
        "Qualifying research and development expenditure as a share of total "
        "relevant expenditure, for the firm and the companies connected with "
        "it together (section 1045ZA(3)-(4) of the Corporation Tax Act "
        "2009). Connected companies' expenditure is in "
        "firm_connected_companies_rd_expenditure and "
        "firm_connected_companies_total_relevant_expenditure, 0 by default; "
        "where only the combined share is known, supply this variable "
        "instead. Zero where relevant expenditure is zero."
    )
    definition_period = YEAR
    unit = "/1"
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1045ZA"

    def formula(firm, period, parameters):
        rd = add(
            firm,
            period,
            [
                "firm_qualifying_rd_expenditure",
                "firm_connected_companies_rd_expenditure",
            ],
        )
        total = add(
            firm,
            period,
            [
                "firm_total_relevant_expenditure",
                "firm_connected_companies_total_relevant_expenditure",
            ],
        )
        return np.divide(rd, total, out=np.zeros_like(rd), where=total > 0)
