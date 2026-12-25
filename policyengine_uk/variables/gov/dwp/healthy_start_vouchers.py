from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.utils.supplied_inputs import latest_supplied_input_period
from policyengine_uk.variables.gov.dhsc.healthy_start._qualifying_benefits import (
    mother_on_older_benefits,
    mother_on_pension_credit,
    mother_on_universal_credit,
)
from policyengine_uk.variables.gov.dhsc.healthy_start.healthy_start_mother_location import (
    HealthyStartMotherLocation,
)
from policyengine_uk.variables.household.demographic.country import Country


class healthy_start_vouchers(Variable):
    label = "Healthy Start"
    documentation = (
        "Annual Healthy Start credit for milk, formula, fruit, vegetables and "
        "pulses in England, Wales and Northern Ireland. A supplied amount, "
        "such as the survey's reported vouchers, is used as it is, and a year "
        "with no amount keeps the latest earlier one. As for any input, an "
        "amount supplied for one person means none for people left out. "
        "Without a supplied amount the model pays the weekly rates for "
        "children under four, doubled in the first year, and for the "
        "pregnancy weeks entered, prorated by the child's birth date. It "
        "treats annual circumstances, including a pregnant person's age, as "
        "representative throughout the year. In law the doubling is a second "
        "weekly amount for the child's mother, who must be 16 or over and "
        "covered by a qualifying benefit herself. healthy_start_mother_location "
        "says whether she is in the child's benefit unit, and what the model "
        "presumes if nobody says. The model takes her to be a parent "
        "(is_parent) who is not the claimant or partner, if there is one, and "
        "otherwise the claimant or partner, and of several who qualify the "
        "youngest. The amounts for a child and the "
        "child's mother are both held on the child. "
        "Scotland has Best Start Foods instead. The discretionary extension "
        "for families without access to public funds is not modelled, as the "
        "model does not hold immigration status."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/contents",
        "https://www.legislation.gov.uk/nisr/2006/478/contents",
    )

    def formula(person, period, parameters):
        # Datasets give the reported amount for each year they cover, and
        # later years keep the latest one.
        latest = latest_supplied_input_period(person, "healthy_start_vouchers", period)
        if latest is not None:
            return person("healthy_start_vouchers", latest)
        p = parameters(period).gov.dhsc.healthy_start
        if p.basic_rate == 0:
            return 0
        country = person.household("country", period)
        in_scheme_area = (
            (country == Country.ENGLAND)
            | (country == Country.WALES)
            | (country == Country.NORTHERN_IRELAND)
        )
        age = person("age", period)
        birth = birth_instant(person, period)
        due_date = person("healthy_start_estimated_delivery_date", period)
        due = yyyymmdd_to_grid_months(where(due_date > 0, due_date, 19700106))
        start = grid_month(period.start.year, 4)
        end = start + MONTHS_IN_YEAR
        # The child's own amount, regulation 3(3)(e) and (f).
        child_qualifies = person("healthy_start_eligible_for_children", period)
        last_child_month = birth + p.child_age_limit * MONTHS_IN_YEAR
        first_eligible_month = max_(birth, start)
        child_months = max_(min_(last_child_month, end) - first_eligible_month, 0)

        # The mother's own amount, regulation 3(3)(d), (da) and (db). She must
        # be 16 or over, and a benefit must cover her. A dependant or another
        # adult flagged as a parent is the mother if there is one. Otherwise
        # she is the flagged claimant or partner, or either if neither is
        # flagged. Where several people fit, the youngest stands for her, and
        # her age and her benefit alone count.
        parent = person("is_parent", period)
        claimant_or_partner = person("is_claimant_or_partner", period)
        other_parent = parent & ~claimant_or_partner
        possible_mother = where(
            person.benunit.any(other_parent),
            other_parent,
            where(person.benunit.any(parent), parent, claimant_or_partner),
        )
        on_older_benefits = mother_on_older_benefits(person, period, p)
        covered = (
            on_older_benefits
            | mother_on_universal_credit(person, period, p)
            | mother_on_pension_credit(person, period)
        )
        qualifying = possible_mother & covered
        mother_birth = person.benunit.max(where(qualifying, birth, -np.inf))
        # Of two born at the same time, one on the older benefits is taken.
        mother = qualifying & (birth == mother_birth)
        mother_reaches_age_limit = mother_birth + p.mother_age_limit * MONTHS_IN_YEAR
        location = person("healthy_start_mother_location", period)
        mother_in_benefit_unit = (
            location == HealthyStartMotherLocation.IN_BENEFIT_UNIT
        ) | ((location == HealthyStartMotherLocation.UNKNOWN) & child_qualifies)
        # Paragraph (3)(d)(ii): on the older benefits her amount runs to the
        # first anniversary of the due date if that is later. Paragraphs (da)
        # and (db), for Universal Credit and Pension Credit, stop at the first
        # birthday.
        runs_from_due_date = (due_date > 0) & person.benunit.any(
            mother & on_older_benefits
        )
        last_mother_month = (
            where(runs_from_due_date, max_(birth, due), birth)
            + p.higher_rate_age_limit * MONTHS_IN_YEAR
        )
        if p.higher_rate_multiplier < 1:
            # Such a multiplier lowers the child's amount, so it counts only
            # while the child's amount runs.
            last_mother_month = min_(last_mother_month, last_child_month)
        mother_months = max_(
            min_(last_mother_month, end)
            - max_(first_eligible_month, mother_reaches_age_limit),
            0,
        )
        # Paragraph (5) gives her amount to the child if she does not have
        # parental responsibility, so the total is the same either way.
        mother_qualifies = mother_in_benefit_unit & person.benunit.any(mother)
        # A reform can set the multiplier below 1, which lowers the child's
        # amount but takes nothing from a family with no child's amount.
        paid_months = max_(
            child_months * child_qualifies
            + mother_months * mother_qualifies * (p.higher_rate_multiplier - 1),
            0,
        )
        child_weeks = paid_months * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        pregnancy_weeks = clip(
            person("healthy_start_pregnancy_paid_weeks", period), 0, WEEKS_IN_YEAR
        )
        # Regulation 3(3)(b): under 18, pregnancy needs no qualifying benefit.
        eligible_in_pregnancy = (age < p.pregnancy_benefit_exception_age_limit) | (
            person("healthy_start_eligible_for_pregnancy", period)
        )
        weeks = child_weeks + pregnancy_weeks * eligible_in_pregnancy
        return (
            in_scheme_area
            * person.benunit("would_claim_healthy_start", period)
            * p.basic_rate
            * weeks
        )
