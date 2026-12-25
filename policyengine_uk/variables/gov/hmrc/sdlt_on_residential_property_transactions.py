from policyengine_uk.model_api import *


def ordinary_residential_sdlt(price, residential):
    """Charge ordinary rates on the whole price, or on slices of it."""
    scale = residential.purchase.main.subsequent
    if not residential.purchase_charged_on_whole_price:
        return scale.calc(price)
    # The upper limit belongs to the lower band: s. 55 used "not more than",
    # so a price must strictly exceed a threshold.
    thresholds = np.array(scale.thresholds, dtype=float)
    rates = np.array(scale.rates, dtype=float)
    exceeds = np.asarray(price, dtype=float)[:, None] > thresholds[None, :]
    band = exceeds.sum(axis=1) - 1
    whole_price_rate = where(band >= 0, rates[max_(band, 0)], 0)
    return whole_price_rate * price


def main_residence_sdlt(price, first_home, residential):
    """Apply the main-home schedule, retaining pence at the relief limit."""
    if not residential.purchase_in_effect:
        return np.zeros_like(price)
    ordinary_tax = ordinary_residential_sdlt(price, residential)
    first = residential.purchase.main.first
    # The relief began on 22 November 2017, so raising its price limit alone in
    # an earlier year gives no relief. Its rates are empty before then, except
    # that the model carries them back to 2015.
    if not first.relief_applies or first.max <= 0 or len(first.rate.thresholds) == 0:
        return ordinary_tax
    # "Relief may be claimed" (Sch. 6ZA para. 1), so nobody pays more for it.
    return where(
        first_home & (price <= first.max),
        min_(first.rate.calc(price), ordinary_tax),
        ordinary_tax,
    )


def non_resident_surcharge(price, non_resident):
    """Two points on every rate, so on the whole price (FA 2003 s. 75ZA)."""
    return where(price >= non_resident.min, non_resident.surcharge * price, 0)


class sdlt_on_residential_property_transactions(Variable):
    label = "Stamp Duty on residential property"
    documentation = (
        "Tax charge from purchase of residential property. HMRC charges a "
        "purchase of an additional dwelling at the higher rates when "
        "gov.hmrc.stamp_duty.residential.purchase.additional.higher_rates_apply "
        "holds true, and at the main rates when it holds false. Ordinary "
        "purchases use whole-price bands before 4 December 2014 and "
        "marginal bands from that date. From 1 April 2021 a purchase by "
        "someone who is not resident in the UK bears 2 percentage points more."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2003/14/section/55",
        "https://www.legislation.gov.uk/ukpga/2003/14/section/75ZA",
    ]

    def formula(household, period, parameters):
        residential = parameters(period).gov.hmrc.stamp_duty.residential
        # The additional-dwelling parameters start after January 2003.
        if not residential.purchase_in_effect:
            return household.empty_array()

        main_home_price = household("main_residential_property_purchased", period)
        main_residential_purchase_tax = main_residence_sdlt(
            main_home_price,
            household("main_residential_property_purchased_is_first_home", period),
            residential,
        )
        # Tax on second-home purchases: the higher rates for additional
        # dwellings once they apply, and the main rates before then.
        additional = residential.purchase.additional
        second_home_price = household(
            "additional_residential_property_purchased", period
        )
        if additional.higher_rates_apply:
            chargeable = where(second_home_price < additional.min, 0, second_home_price)
            additional_residential_purchase_tax = additional.rate.calc(chargeable)
        else:
            additional_residential_purchase_tax = ordinary_residential_sdlt(
                second_home_price, residential
            )
        tax = main_residential_purchase_tax + additional_residential_purchase_tax

        non_resident = residential.purchase.non_resident
        if non_resident.surcharge == 0:
            return tax
        # Each purchase is a transaction of its own, with its own minimum price.
        surcharge = non_resident_surcharge(
            main_home_price, non_resident
        ) + non_resident_surcharge(second_home_price, non_resident)
        return tax + surcharge * household(
            "residential_property_purchased_by_non_uk_resident", period
        )
