from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_margin_scheme_purchases(Variable):
    label = "Purchase prices of goods sold under the VAT margin scheme"
    documentation = (
        "What the firm paid for the goods whose sales are in "
        "firm_margin_scheme_sales (VAT (Special Provisions) Order 1995 art "
        "12(5)(a)). No input VAT is recoverable on them, as none is charged "
        "on goods bought for the scheme, so leave them out of "
        "firm_input_vat. Defaults to 0; negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/50A",
        "https://www.legislation.gov.uk/uksi/1995/1268/article/12",
    )
