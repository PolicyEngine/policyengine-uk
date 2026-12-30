from policyengine_uk.model_api import *
from policyengine_uk.utils.vat import identified_vat, vat_grossing_factor


class vat(Variable):
    label = "VAT excluding private school fees"
    documentation = (
        "Receipt-calibrated VAT less private school fees' share of VAT "
        "receipts, which private_school_vat counts separately, plus direct "
        "VAT on identified qualifying hospitality and admissions, VAT on "
        "the household's energy bills and the VAT change from road fuel "
        "duty reforms, none of which is grossed up."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "currency-GBP"

    def formula(household, period, parameters):
        full_rate_consumption = household("full_rate_vat_consumption", period)
        reduced_rate_consumption = household("reduced_rate_vat_consumption", period)
        p = parameters(period).gov
        raw_vat = (
            full_rate_consumption * p.hmrc.vat.standard_rate
            + reduced_rate_consumption * p.hmrc.vat.reduced_rate
        )
        # Survey consumption under-records spending, and households bear only
        # part of VAT liabilities, so household VAT on recorded consumption is
        # grossed up to receipts net of VAT on energy bills.
        raw_vat, direct = identified_vat(
            household,
            period,
            p.hmrc.vat,
            raw_vat,
            p.simulation.vat.energy_input_price_basis_rate,
        )
        gross_vat = raw_vat / vat_grossing_factor(p.simulation)
        # Those receipts include VAT on private school fees, which
        # private_school_vat counts. Every household's grossed-up VAT gives up
        # the fees' share of receipts, so the allocation never makes it
        # negative and school-specific reforms change only private_school_vat.
        general_vat = gross_vat * (
            1 - p.simulation.vat.private_school_share_of_receipts
        )
        # VAT on the household's own energy bills is not grossed up and bears
        # no school fees: the bills are calibrated to national energy use and
        # households bear that VAT in full.
        energy_vat = household("domestic_energy_vat", period)
        fuel_duty_vat = household("fuel_duty_vat_change", period)
        return general_vat + energy_vat + fuel_duty_vat + direct
