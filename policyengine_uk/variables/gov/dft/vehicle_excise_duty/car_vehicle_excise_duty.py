import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.pip import (
    adp_award_category,
    award_category,
    mobility_for_duty,
    pip_category,
    pip_weeks,
    scottish_enhanced_award_replaced,
    scottish_mobility_award_ended,
    standard_mobility_points_for_duty,
)
from policyengine_uk.utils.supplied_inputs import supplied_input_periods, supplied_rows


class car_vehicle_excise_duty(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Vehicle excise duty on this person's car"
    reference = "https://www.legislation.gov.uk/ukpga/1994/22/schedule/1"

    def formula_2015(person, period, parameters):
        p = parameters(period).gov.dft.vehicle_excise_duty
        registration = person("car_first_registration_date", period)
        reported = person("car_co2_emissions", period)
        engine = person("car_engine_size", period)
        price = person("car_list_price", period)
        fuel = person("car_fuel_type", period)
        fuel_types = fuel.possible_values
        electric = fuel == fuel_types.ELECTRIC
        emissions = where(electric, 0, max_(reported, 0))
        alternative = fuel == fuel_types.ALTERNATIVE_FUEL

        # An award alone cannot identify the qualifying car. Preserve the
        # previous calculation for unanswered cars in households where someone
        # has, or may have, standard mobility.
        reduction = person("car_ved_reduction", period)
        answers = reduction.possible_values
        rates = parameters(period).gov
        # The stored categories can read NONE beside another person's entry.
        # Use the same per-person category as the applicable mobility award.
        pip = person("pip_m_category", period)
        adp = person("adp_mobility_category", period)
        levels = pip.possible_values
        scottish = rates.social_security_scotland.adult_disability_payment
        uses_adp = person("uses_adp", period)
        paid = award_category(person, period, "m")
        if uses_adp.any():
            paid = where(
                uses_adp,
                adp_award_category(
                    person,
                    period,
                    scottish.mobility.points_thresholds,
                    "m",
                    "adp_mobility_category",
                ),
                paid,
            )
        # An unanswered car keeps full duty when newer points lower the award.
        lowered = scottish_enhanced_award_replaced(
            person, period, uses_adp, paid, scottish
        )
        paid = where(lowered, levels.ENHANCED.index, paid)
        thresholds = rates.dwp.pip.mobility.points_thresholds
        points = pip_category(person, period, thresholds, "m")
        # An entered end of the Scottish award also ends what older points gave.
        ended = scottish_mobility_award_ended(person, period, uses_adp)
        standard = (points == levels.STANDARD.index) & (pip != levels.ENHANCED) & ~ended
        ended = ended & ~supplied_rows(person, "pip_m_category", period)
        enhanced = paid == levels.ENHANCED.index
        for name, category in [("pip_m_category", pip), ("adp_mobility_category", adp)]:
            levels = category.possible_values
            enhanced = enhanced | (category == levels.ENHANCED)
            for year in [period, *supplied_input_periods(person, name)]:
                if year.start <= period.start:
                    entered = person(name, year) == levels.STANDARD
                    if name == "pip_m_category" and year == period:
                        entered = entered & ~ended
                    standard = standard | (entered & (category != levels.ENHANCED))
        # A person with activity descriptors or points has a category of their own,
        # whatever another person's entry stores for them (#1069).
        standard = standard & (paid != levels.ENHANCED.index)
        hidden, recovered = standard_mobility_points_for_duty(
            person, period, rates.dwp.pip, scottish, uses_adp
        )
        hidden = hidden | lowered
        pip_own, pip_capped = mobility_for_duty(person, period, rates.dwp.pip, points)
        adp_own, adp_capped = mobility_for_duty(
            person, period, scottish, points, "adp_mobility_category"
        )
        own = where(uses_adp, adp_own, pip_own)
        capped = where(uses_adp, adp_capped, pip_capped)
        standard = where(own >= 0, own == levels.STANDARD.index, standard)
        enhanced = where(own >= 0, own == levels.ENHANCED.index, enhanced)
        # Any other mobility amount may be standard too: the component itself, or
        # what a total leaves after daily living. An ENHANCED category, which can
        # date from an earlier year or from PIP before a transfer, rules that out
        # only at the enhanced rate: within a tenth for the component, and for all
        # weeks for the rest of a total, whose daily living part may be old too.
        for total, component, daily_living, rate in [
            ("pip", "pip_m", "pip_dl", rates.dwp.pip.mobility.enhanced),
            (
                "adult_disability_payment",
                "adp_mobility",
                "adp_daily_living",
                rates.social_security_scotland.adult_disability_payment.mobility.enhanced,
            ),
        ]:
            award = person(total, period)
            mobility = person(component, period)
            rest = award - person(daily_living, period)
            # Another person's total leaves this person's own at zero.
            unexplained = (award > 0.01) & (np.abs(rest - mobility) > 0.01)
            weeks = (
                pip_weeks(person, period, "m", WEEKS_IN_YEAR)
                if total == "pip"
                else WEEKS_IN_YEAR
            )
            full = rate * weeks
            for amount, margin in [(mobility, full / 10), (rest * unexplained, 1)]:
                at_enhanced_rate = enhanced & (np.abs(amount - full) < margin)
                standard = standard | ((np.abs(amount) > 0.01) & ~at_enhanced_rate)
        # Earlier points hidden by a category have their own eligibility
        # check below, including the date mobility awards began in NI.
        # An entered mobility amount is judged as an amount instead.
        for name in ("pip", "pip_m", "adult_disability_payment", "adp_mobility"):
            entered = supplied_rows(person, name, period)
            hidden = hidden & ~(entered & (person(name, period) > 0.01))
        hidden = hidden & (own < 0)
        previous = (reduction == answers.UNKNOWN) & person.household.any(
            standard & ~capped & ~hidden
        )

        # One twelve-month licence per VED rate year (1 April to 31 March),
        # with uninterrupted annual renewals since first registration.
        year_start = np.datetime64(f"{period.start.year}-04-01")
        year_end = np.datetime64(f"{period.start.year + 1}-04-01")
        registration_year = registration.astype("datetime64[Y]")
        registration_month = registration.astype("datetime64[M]")
        april = registration_year.astype("datetime64[M]") + np.timedelta64(3, "M")
        licence_year = (
            year_start.astype("datetime64[Y]").astype(int)
            - registration_year.astype(int)
            + (registration_month < april)
        )
        imported = person("car_is_used_import", period)
        # Use the actual vehicle class for an import's first ordinary licence,
        # even when the household has not answered the reduction question.
        previous_class = previous & ~((licence_year == 0) & imported)
        # Schedule 1 paragraphs 1A and 1GA both require a certified figure. Since
        # the exemption ended, a zero-emission car's missing figure counts as zero.
        certified = (
            previous_class
            | ~person("car_has_no_emissions_certificate", period)
            | ((electric | (reported == 0)) & (not p.zero_emission_exempt))
        )
        motor_caravan = (
            ~previous_class
            & person("car_is_motor_caravan", period)
            & (registration >= np.datetime64(date(*p.motor_caravan_registration_start)))
        )
        modern = (
            certified
            & ~motor_caravan
            & (registration >= np.datetime64(date(*p.modern_registration_start)))
        )
        graduated = certified & (
            registration >= np.datetime64(date(*p.graduated_registration_start))
        )
        # The applicable CO2 figure exists only on the emissions schedules.
        zero_emission = electric | (~previous_class & graduated & (reported == 0))
        # The previous diesel table used the ordinary first band at zero.
        first_year_rate = where(
            (fuel == fuel_types.DIESEL_NON_RDE2) & ~(previous & (emissions == 0)),
            p.first_year_diesel_non_rde2.calc(emissions, right=True),
            p.first_year.calc(emissions, right=True),
        )
        first_year_rate = max_(
            first_year_rate - alternative * p.alternative_fuel_discount, 0
        )
        threshold = where(
            zero_emission,
            p.zero_emission_expensive_car_threshold,
            p.expensive_car_threshold,
        )
        taxi_exemption = (
            ~previous_class
            & p.taxi_exemption_applies
            & person("car_is_qualifying_taxi", period)
        )
        # VERA 1994 s62(1C). The foreign registration still dates the
        # six-year window for the higher rate (Schedule 1 paragraph 1GE).
        first_licence = (licence_year == 0) & ~imported
        expensive = (
            (price > threshold) & ~first_licence & (licence_year <= p.supplement_years)
        )
        supplement = (
            expensive
            & ~taxi_exemption
            & (
                ~zero_emission
                | (
                    registration
                    >= np.datetime64(
                        date(*p.zero_emission_supplement_registration_start)
                    )
                )
            )
        ) * p.expensive_car_supplement
        modern_rate = where(
            first_licence,
            first_year_rate,
            p.standard_rate - alternative * p.alternative_fuel_discount + supplement,
        )
        graduated_emissions = where(
            registration < np.datetime64(date(*p.band_k_registration_cutoff)),
            min_(emissions, p.band_k_max_emissions),
            emissions,
        )
        # Until April 2017 a first licence had a table of its own. The band K
        # cap applies to later licences only.
        graduated_rate = max_(
            where(
                first_licence & p.graduated_first_year_applies,
                p.graduated_first_year.calc(emissions, right=True),
                p.graduated.calc(graduated_emissions, right=True),
            )
            - alternative * p.alternative_fuel_discount,
            0,
        )
        engine_rate = where(
            (engine <= p.engine_size_threshold) | zero_emission,
            p.small_engine_rate,
            p.large_engine_rate,
        )
        charge = select(
            [modern, graduated & ~motor_caravan],
            [modern_rate, graduated_rate],
            default=engine_rate,
        )
        # From April 2017 to March 2020 expensive zero emission cars paid a rate
        # of their own from the second licence, outside the exemption.
        charge = where(zero_emission & p.zero_emission_exempt, 0, charge)
        own_rate = p.zero_emission_expensive_car_rate
        charge = where(
            zero_emission & modern & expensive & (own_rate > 0),
            where(taxi_exemption, p.standard_rate, own_rate),
            charge,
        )
        # Registration proves construction by that date. A later registration
        # can still qualify through the explicit exemption input.
        cutoff = date(period.start.year - int(p.historic_vehicle_cutoff), 1, 1)
        exempt = (
            person("car_is_ved_exempt", period)
            | (registration < np.datetime64(cutoff))
            | (previous & (period.start.year < 2024))
        )
        # When another person's category hid the driver's points, use the
        # actual rate for their sole car. The previous calculation can lose
        # exemptions or treat a missing certificate as zero emissions.
        inferred = (
            recovered
            & (own < 0)
            & ~enhanced
            & ~previous
            & (reduction == answers.UNKNOWN)
            & (person.household.sum(registration < year_end) == 1)
        )
        charge = where((reduction == answers.YES) | inferred, charge / 2, charge)
        return where((registration < year_end) & ~exempt, charge, 0)
