from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.energy_levies import in_northern_ireland, whole_certificates


class firm_supplier_obligation_renewables_obligation(Variable):
    value_type = float
    entity = Firm
    label = "Renewables Obligation owed by the firm as a licensed supplier (memo)"
    documentation = (
        "Memo only: the Renewables Obligation of a licensed electricity "
        "supplier, its relevant electricity supplied "
        "(firm_electricity_supplied_to_customers_kwh) in megawatt hours times "
        "the obligation level for firm_region, rounded to the nearest whole "
        "certificate with one-half rounded upwards (Renewables Obligation "
        "Order 2015 art. 7(4), Renewables Obligation (Scotland) Order 2009 "
        "art. 5(4) and Renewables Obligation Order (Northern Ireland) 2009 "
        "art. 5(4)), times the buy-out price. The certificates are worked out "
        "exactly on the kilowatt hours as written; the model stores every whole "
        "number of kilowatt hours up to 16,777,216 and larger ones to at least six "
        "significant figures. The customers who buy the "
        "electricity bear the same pounds but for that rounding "
        "(firm_renewables_obligation_borne for firms, which is not rounded), so this is never a "
        "term of firm_tax, firm_borne_tax or any other total: each pound is "
        "counted once, where it is borne. It is the value of the obligation, "
        "met mostly with certificates, not cash paid to a public body."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2015/1947/article/7",
        "https://www.legislation.gov.uk/ssi/2009/140/article/5",
        "https://www.legislation.gov.uk/nisr/2009/154/article/5",
    )

    def formula(firm, period, parameters):
        ro = parameters(period).gov.desnz.renewables_obligation
        kwh = max_(firm("firm_electricity_supplied_to_customers_kwh", period), 0)
        certificates = where(
            in_northern_ireland(firm, period),
            whole_certificates(kwh, ro.obligation_level.northern_ireland),
            whole_certificates(kwh, ro.obligation_level.great_britain),
        )
        return certificates * ro.buy_out_price
