from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_registration_turnover(Variable):
    label = "Turnover for the VAT registration test"
    documentation = (
        "The value of the firm's supplies tested against the registration "
        "threshold (VATA 1994 Sch 1 para 1): its taxable turnover "
        "(firm_vat_taxable_turnover); plus the full selling price of goods "
        "sold under the second-hand margin scheme (firm_margin_scheme_sales; "
        "HMRC manual VATREG02400); plus the margin, excluding VAT, on supplies "
        "under the tour operators' margin scheme, in and outside the UK "
        "(firm_tour_operators_margin_scheme_margin floored at 0, less "
        "firm_tour_operators_margin_scheme_vat; VAT Notice 709/5 section "
        "4.1); plus the value of services received from abroad under the "
        "reverse charge (firm_reverse_charge_services; s.8(1), VAT Notice "
        "741A section 5.7). With those inputs at their default of 0 it "
        "equals firm_vat_taxable_turnover. Supplies a certified flat-rate "
        "farmer makes from its designated activities are disregarded in "
        "firm_vat_registered, not here."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/schedule/1/paragraph/1",
        "https://www.gov.uk/hmrc-internal-manuals/vat-registration-manual/vatreg02400",
        "https://www.gov.uk/government/publications/vat-notice-7095-tour-operators-margin-scheme/vat-notice-7095-tour-operators-margin-scheme",
        "https://www.gov.uk/guidance/vat-place-of-supply-of-services-notice-741a",
    )

    def formula(firm, period, parameters):
        taxable = firm("firm_vat_taxable_turnover", period)
        margin_sales = max_(firm("firm_margin_scheme_sales", period), 0)
        toms_margin = max_(firm("firm_tour_operators_margin_scheme_margin", period), 0)
        toms_vat = firm("firm_tour_operators_margin_scheme_vat", period)
        services = max_(firm("firm_reverse_charge_services", period), 0)
        return taxable + margin_sales + toms_margin - toms_vat + services
