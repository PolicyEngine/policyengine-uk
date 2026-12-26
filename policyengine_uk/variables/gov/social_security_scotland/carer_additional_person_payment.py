from policyengine_uk.model_api import *


class carer_additional_person_payment(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Carer Additional Person Payment"
    documentation = (
        "From 15 March 2026, each additional qualifying person brings a "
        "tax-exempt payment for each week Carer Support Payment remains "
        "payable after overlap. Supply carer_additional_person_weeks for "
        "known award weeks. Otherwise we use a part-year pre-overlap award "
        "or divide paid CSP by its rate after constant weekly overlap. "
        "The annual snapshot first includes the payment in "
        "2026-27 and misses the March 2026 start."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/uksi/2026/93/made",
        "https://www.legislation.gov.uk/uksi/2026/246/made",
    ]

    def formula(person, period, parameters):
        scotland = parameters(period).gov.social_security_scotland
        count = max_(person("carer_additional_people_count", period), 0)
        paid = person("carer_support_payment", period)
        gross = person("carer_support_payment_pre_overlap", period)
        overlap = person("carer_support_payment_overlapping_benefits", period)
        rate = scotland.carer_support_payment.rate
        # The model calculates a full year or zero before overlap. A smaller
        # positive gross award therefore supplies its own duration.
        full = np.asarray(rate * WEEKS_IN_YEAR, dtype=gross.dtype)
        # Recover pennies before subtraction, especially near full overlap.
        # Compare annual amounts before division: £4,495.40 / 52 can
        # round just below £86.45 and turn one reported week into 52.
        annual_net = np.round(rate * WEEKS_IN_YEAR, 2) - np.round(
            overlap.astype(float), 2
        )
        net_rate = annual_net / WEEKS_IN_YEAR
        safe_rate = where(rate > 0, rate, 1)
        # Allow £1 for rounding when checking whether constant overlap fits.
        # Compare in the stored payment dtype so an exact £1 excess fits.
        limit = np.asarray(annual_net + 1, dtype=paid.dtype)
        # Only a State Pension is usually paid all year at one weekly amount.
        # Another benefit that takes over half the year's payment has more
        # likely stopped it in some weeks: count those at the unreduced rate.
        pension = person("carer_support_payment_overlapping_state_pension", period)
        steady = (overlap <= pension) | (net_rate >= rate / 2)
        constant = steady & (net_rate > 0) & (paid <= limit)
        estimated = paid / where(constant, net_rate, safe_rate)
        full_award = steady & (gross == full) & (paid == gross - overlap)
        estimated = where(
            (gross > 0) & (gross < full),
            gross / safe_rate,
            where(full_award, WEEKS_IN_YEAR, estimated),
        )
        supplied = person("carer_additional_person_weeks", period)
        weeks = min_(where(supplied >= 0, supplied, estimated), WEEKS_IN_YEAR)
        return where(
            (paid > 0) & (rate > 0),
            count * weeks * scotland.carer_additional_person_payment.rate,
            0,
        )
