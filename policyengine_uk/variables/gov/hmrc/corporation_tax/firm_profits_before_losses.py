from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_profits_before_losses(Variable):
    value_type = float
    entity = Firm
    label = "Firm profits before losses brought forward"
    documentation = (
        "Taxable trading profit less capital allowances and the R&D and "
        "theatre, orchestra or museums additional deductions, plus the "
        "taxable R&D, Audio-Visual and Video Games expenditure credits and "
        "non-trading profits, less the Patent Box deduction, with loss "
        "attributable to the theatre, orchestra or museums additional "
        "deduction (firm_cultural_surrenderable_loss) added back. Negative "
        "when the ordinary loss is more than the firm's other profits. The "
        "corporate interest restriction's adjustment "
        "(firm_cir_profit_adjustment) is added: 0 unless the firm supplies "
        "its interest inputs."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/4"

    def formula(firm, period, parameters):
        # The corporate interest restriction adds back disallowed interest
        # (TIOPA 2010 s.376) and takes off reactivated interest (s.379),
        # by default only as the change from baseline.
        return (
            firm("firm_profits_before_patent_box", period)
            - firm("firm_patent_box_deduction", period)
            + firm("firm_cir_profit_adjustment", period)
        )
