from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.has_non_dependant_for_severe_disability_premium import (
    counts_for_severe_disability_premium,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.household.demographic.is_cared_for_by_carer_benefit_recipient import (
    match_paid_carers,
)


def _has_counted_resident(benunit, period, counted):
    """Apply the shared resident premises to actual or hospital-deemed receipt."""
    person = benunit.members
    family = person("is_claimant_or_partner", period) | person(
        "is_child_or_qualifying_young_person_for_child_benefit", period
    )
    # Counted residents of the household, less the claimant's family.
    in_household = benunit.max(person.household.sum(counted))
    ordinary_blocker = in_household > benunit.sum(counted & family)

    liable = person("is_liable_for_household_rent", period)
    apply_occupier_exclusion = benunit(
        "severe_disability_premium_joint_occupier_exclusion_applies", period
    ) & benunit.any(liable)
    # The assertion is relative to this family and year. It is never
    # inferred from rent liability or another family's assertion.
    # Own liable claimants and partners are already family: removing
    # them from both counts cancels exactly, leaving only other liable
    # claimants and partners excluded. Non-family adults remain counted.
    counted_after_exclusion = counted & ~liable
    filtered_in_household = benunit.max(person.household.sum(counted_after_exclusion))
    filtered_blocker = filtered_in_household > benunit.sum(
        counted_after_exclusion & family
    )
    return where(apply_occupier_exclusion, filtered_blocker, ordinary_blocker)


def _in_great_britain(country):
    countries = country.possible_values
    return (
        (country == countries.ENGLAND)
        | (country == countries.SCOTLAND)
        | (country == countries.WALES)
    )


def _working_age_hospital_scope(benunit, period, parameters):
    """Covered working-age claims, retaining earlier and unknown-country routes."""
    pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
    if period.start.year < 2006:
        return pension_age & False
    coverage = parameters(
        period
    ).gov.dwp.housing_benefit.hospital_severe_disability_premium
    country = benunit.household("country", period)
    return ~pension_age & (
        (_in_great_britain(country) & coverage.great_britain.ordinary)
        | (
            (country == country.possible_values.NORTHERN_IRELAND)
            & coverage.northern_ireland.ordinary
        )
    )


def _assessed_hospital_rates(
    benunit, period, parameters, hospital_receipt, hospital_carer
):
    """Assess the complete couple head without inferring rates from supplied cash."""
    person = benunit.members
    claimant_or_partner = person("is_claimant_or_partner", period)
    actual_receipt = person(
        "receives_severe_disability_premium_qualifying_benefit", period
    )
    actual_qualifying_member = claimant_or_partner & actual_receipt
    deemed_qualifying_member = claimant_or_partner & (actual_receipt | hospital_receipt)
    actual_counted = counts_for_severe_disability_premium(person, period, parameters)
    actual_blocker = _has_counted_resident(benunit, period, actual_counted)
    deemed_blocker = _has_counted_resident(
        benunit, period, actual_counted & ~hospital_receipt
    )
    actual_carer = person("is_cared_for_by_carer_benefit_recipient", period)
    actual_cared_for = benunit.sum(actual_qualifying_member & actual_carer)
    # The stopped carer already counts for a couple's own patient, so a carer at
    # home cares for somebody else.
    # Universal Credit's carer element came into the lists later in 2015
    # (SI 2015/1754 regs 17 and 18), and in Northern Ireland during 2017
    # (SR 2006/405 Sch 4 para 14).
    country = person.household("country", period)
    not_listed_until = where(
        country == country.possible_values.NORTHERN_IRELAND, 2017, 2015
    )
    other_carer = actual_carer
    if np.any(hospital_carer) and not is_supplied_input(
        person, "is_cared_for_by_carer_benefit_recipient", period, actual_carer
    ):
        other_carer = where(
            benunit.project(benunit.any(claimant_or_partner & hospital_carer)),
            match_paid_carers(
                person,
                period,
                left_out=hospital_carer,
                carer_element_counts=period.start.year > not_listed_until,
            ),
            actual_carer,
        )
    deemed_cared_for = benunit.sum(
        deemed_qualifying_member & (other_carer | hospital_carer)
    )
    is_couple = benunit("is_couple", period)
    couple = is_couple & (benunit.sum(claimant_or_partner) == 2)
    actual_condition = (
        couple
        & (benunit.sum(actual_qualifying_member) == 2)
        & ~actual_blocker
        & (actual_cared_for < 2)
    )
    deemed_couple_head = couple & (benunit.sum(deemed_qualifying_member) == 2)
    deemed_condition = deemed_couple_head & ~deemed_blocker & (deemed_cared_for < 2)
    actual_qualifying = benunit.sum(actual_qualifying_member)
    actual_partner_treated_as_absent = benunit.any(
        claimant_or_partner & ~actual_receipt & person("is_blind", period)
    )
    actual_single_condition = where(
        is_couple,
        (actual_qualifying == 1) & actual_partner_treated_as_absent,
        actual_qualifying >= 1,
    ) & (actual_cared_for == 0)
    actual_shared_rates = (
        where(
            is_couple & (actual_qualifying >= 2),
            max_(2 - actual_cared_for, 0),
            actual_single_condition,
        )
        * ~actual_blocker
    )
    deemed_rates = where(deemed_condition, max_(2 - deemed_cared_for, 0), 0)
    # Both schedules cap the complete couple condition, including residents.
    depends_on_hospital_deeming = deemed_condition & ~actual_condition
    deemed_rates = where(
        depends_on_hospital_deeming, min_(deemed_rates, 1), deemed_rates
    )
    return deemed_rates, actual_shared_rates, deemed_couple_head


class housing_benefit_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Severe disability premium for Housing Benefit"
    documentation = (
        "Annual severe disability component of the Housing Benefit applicable "
        "amount, not a paid award. Covered working-age claims in Great Britain "
        "and Northern Ireland use the shared severe_disability_premium "
        "baseline. The established pension-age and uncovered-route baseline is "
        "pension_age_severe_disability_premium. GB SI 2006/213 Schedule 3 "
        "paragraph 14(5) and NI SR 2006/405 Schedule 4 paragraph 14(5) deem "
        "covered disability receipt and patient-attributed carer awards for "
        "the couple head. Their premium item 6 caps a couple at one rate when "
        "the complete condition, including any resident exception, needs "
        "hospital deeming. One attributable carer gives one rate; two give "
        "none. Actual qualifying receipt takes precedence over a redundant "
        "disability hospital flag. A singleton gets no couple-only deeming. "
        "The GB pension-age paragraph 6(7)/12 assessment also applies in "
        "Northern Ireland for a couple with a stopped carer award under "
        "SR 2006/406 Schedule 4 paragraph 6(7)(b). Other NI pension-age "
        "claims retain their baseline. Family, young-person, blind-person and liable-occupier "
        "premises are retained; another counted resident still blocks the "
        "premium. Immaterial facts return the appropriate baseline, including "
        "a supplied amount, exactly. Jurisdiction and dated current-instrument "
        "masks apply only to the new working-age route. An earliest modern-head "
        "mask does not identify a benefit: callers must establish an active "
        "covered head and lawful hospital condition for that year and country. "
        "Later disability heads and conditional UC carer provisions are not "
        "backdated by a composite flag. Shared CTR, Income Support and Pension "
        "Credit rules are separate. No input producer, hospital duration, "
        "within-year proration or population effect is supplied here; the "
        "three adjudicated inputs keep their false defaults."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/20",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/14",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/paragraph/20",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4/paragraph/6",
    )

    def formula(benunit, period, parameters):
        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        working_age_scope = _working_age_hospital_scope(benunit, period, parameters)
        baseline = where(
            working_age_scope,
            benunit("severe_disability_premium", period),
            benunit("pension_age_severe_disability_premium", period),
        )
        p = parameters(period).gov.dwp.disability_premia
        person = benunit.members
        aa_dla = person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
        modern = person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        carer = person(
            "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
            period,
        )
        pa_rates, pa_actual, pa_couple = _assessed_hospital_rates(
            benunit, period, parameters, aa_dla | modern, carer
        )
        country = benunit.household("country", period)
        ni_stopped = benunit.any(person("is_claimant_or_partner", period) & carer)
        ni_scope = (
            (country == country.possible_values.NORTHERN_IRELAND)
            & (period.start.year >= 2015)
            & ni_stopped
        )
        apply_pa = (
            pension_age
            & (_in_great_britain(country) | ni_scope)
            & pa_couple
            & (pa_rates != pa_actual)
        )
        person_ordinary = aa_dla & False
        person_modern = modern & False
        if period.start.year >= 2006:
            coverage = parameters(
                period
            ).gov.dwp.housing_benefit.hospital_severe_disability_premium
            # A resident is assessed under the claimant household's country,
            # not the resident's own benefit unit's pension-age route.
            person_country = person.household("country", period)
            person_gb = _in_great_britain(person_country)
            person_ni = (
                person_country == person_country.possible_values.NORTHERN_IRELAND
            )
            person_ordinary = (person_gb & coverage.great_britain.ordinary) | (
                person_ni & coverage.northern_ireland.ordinary
            )
            person_modern = person_ordinary & (
                (person_gb & coverage.great_britain.modern_disability)
                | (person_ni & coverage.northern_ireland.modern_disability)
            )
        wa_rates, wa_actual, wa_couple = _assessed_hospital_rates(
            benunit,
            period,
            parameters,
            (aa_dla & person_ordinary) | (modern & person_modern),
            carer & person_ordinary,
        )
        apply_wa = working_age_scope & wa_couple & (wa_rates != wa_actual)
        rates = where(apply_pa, pa_rates, wa_rates)
        weekly_amount = select(
            [rates >= 2, rates == 1],
            [p.severe_couple, p.severe_single],
            default=0,
        )
        return where(apply_pa | apply_wa, weekly_amount * WEEKS_IN_YEAR, baseline)
