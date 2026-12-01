from policyengine_core.taxscales import SingleAmountTaxScale

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.housing_benefit._rent_dates import (
    hb_calendar_dates,
    hb_projected_timelines,
    hb_rate_instant,
    hb_timeline_value,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction.household_benefits_individual_non_dep_deduction import (
    hb_non_dep_band_inputs,
    hb_weekly_non_dep_deduction,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    deduction_per_family,
)


class housing_benefit_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "non-dependent deductions"
    documentation = (
        "Deductions for the non-dependants residing with the claimant: "
        "members of other families of the household who are not liable for "
        "rent, and members of a family liable for the rent who are not its "
        "claimant, partner or a child or young person. One deduction for "
        "each non-dependant couple, the higher of the two members' amounts, "
        "and one for each other non-dependant. The council apportions each "
        "between the joint occupiers by their shares of the rent, whichever "
        "family the non-dependant is in. The council selects the claimant's "
        "scheme and rate calendar before applying the rent share. None if the claimant or partner is "
        "exempt. A boarder or lodger bears none, even for a non-dependant in "
        "its own benefit unit, such as an adult son who pays nothing. He "
        "normally resides with the lodger as well as the householder, and we "
        "know of no regulation or decision that settles whether reg 74(5) "
        "would split his deduction between them, or whether the lodger alone "
        "would bear it, since HBGM C1 para 1.185 leaves the household of a "
        "commercial payer out of the householder's non-dependants. The model "
        "charges the householder, as it does when the survey puts him in a "
        "benefit unit of his own. PolicyEngine UK issue 2894 tracks the "
        "question."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
        "https://www.legislation.gov.uk/uksi/1987/1971/regulation/3/made",
        "https://assets.publishing.service.gov.uk/media/5a7ce2b840f0b6629523c64c/hbgm-a5-calculating-benefit.pdf",
        "https://assets.publishing.service.gov.uk/media/5a7bac56e5274a7202e18aeb/hbgm-a4-eligible-rent.pdf",
        "https://assets.publishing.service.gov.uk/media/5a7b97bc40f0b645ba3c550e/hbgm-c1-aggregation-of-needs.pdf",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf",
    )

    def formula(benunit, period, parameters):
        # The council deducts for non-dependants residing with the claimant
        # (HB Regs 2006 reg 74; HB (SPC) Regs 2006 reg 55). Joint occupiers,
        # boarders, lodgers and the landlord's household are not
        # non-dependants (reg 3(2)(d)-(e), 3(4)). For a couple the council deducts once,
        # the higher amount (reg 74(3)). For a non-dependant of more than one joint
        # occupier, the council apportions the deduction by their shares of the
        # payments (reg 74(5); SPC reg 55(5)), so each family liable for the
        # household's rent bears its share; a boarder or lodger bears none of it.
        # A family bearing a share is a joint occupier, never another family's
        # non-dependant, even where the rent is nil and so the family is not
        # benunit_is_rent_liable.
        person = benunit.members
        deductions = person("household_benefits_individual_non_dep_deduction", period)
        in_joint_occupier_family = person.benunit("share_of_household_rent", period) > 0
        other_family = (
            person("is_non_dependant_of_household_head", period)
            & ~in_joint_occupier_family
        )
        # A member of a rent-liable family who is not in its claimant's
        # family under reg 3(2)(a) and (c) is a non-dependant too. That takes
        # in a boarder's or lodger's adult son, whom other_family also counts:
        # what a family pays the householder makes it rent-liable here.
        in_unit = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
        rent_liable = person.benunit("benunit_is_rent_liable", period)
        own_family = in_unit & (~other_family | rent_liable)
        # A non-dependant normally resides with each joint occupier (reg 3(1)
        # and (4)), whichever family they belong to: another family's adult,
        # a joint occupier's own adult son, or a boarder's or lodger's (reg
        # 3(2)(e)(i) excludes only the person liable to pay the claimant).
        # A couple pays one deduction, the higher (reg 74(3)), and each other
        # non-dependant separately, counted once per family. One who is a
        # non-dependant of more than one joint occupier is apportioned
        # between them by their shares of the payments (reg 74(5); SPC reg
        # 55(5)).
        non_dependants = other_family | own_family
        is_head = person("is_benunit_head", period)

        def pooled_deductions(values):
            family_amount = deduction_per_family(
                benunit, period, values * non_dependants, False
            )
            counted = is_head * benunit.project(family_amount)
            return benunit.max(person.household.sum(counted))

        totals = pooled_deductions(deductions)
        country = benunit.household("country", period)
        in_ni = country == country.possible_values.NORTHERN_IRELAND
        p = parameters(period).gov.dwp.housing_benefit.non_dep_deduction
        dates = hb_calendar_dates(benunit, period, parameters, weekly_source=True)
        if (
            np.any(dates) or (p.northern_ireland_working_age_band and np.any(in_ni))
        ) and not is_supplied_input(
            person,
            "household_benefits_individual_non_dep_deduction",
            period,
            deductions,
        ):
            ni_working_age = in_ni
            if np.any(in_ni):
                ni_working_age = in_ni & ~benunit(
                    "housing_benefit_pension_age_regulations_apply", period
                )
            inputs = hb_non_dep_band_inputs(person, period, parameters)
            eligible = person(
                "housing_benefit_individual_non_dep_deduction_eligible", period
            )

            def total_for_scale(scale, ni_band=None):
                weekly = hb_weekly_non_dep_deduction(scale, *inputs, ni_band)
                return pooled_deductions(weekly * WEEKS_IN_YEAR * eligible)

            if p.northern_ireland_working_age_band and np.any(
                ni_working_age & (dates == 0)
            ):
                totals = where(
                    ni_working_age & (dates == 0),
                    total_for_scale(p.amount, p.northern_ireland_working_age_band),
                    totals,
                )

            if np.any(dates):
                timelines = hb_projected_timelines(benunit)
                for day in np.unique(dates[dates > 0]):
                    instant = hb_rate_instant(day)
                    scale, ni_band = hb_deduction_rates_at_date(
                        benunit, timelines, instant
                    )
                    on_date = dates == day
                    totals = where(on_date, total_for_scale(scale), totals)
                    if ni_band and np.any(on_date & ni_working_age):
                        totals = where(
                            on_date & ni_working_age,
                            total_for_scale(scale, ni_band),
                            totals,
                        )
        from_joint_occupiers = benunit("share_of_household_rent", period) * totals
        # A boarder or lodger, with no share of the rent, bears none, even
        # for a non-dependant in its own benefit unit (see the documentation).
        claimant_exempt = benunit(
            "housing_benefit_non_dep_deductions_claimant_exempt", period
        )
        return where(claimant_exempt, 0, from_joint_occupiers)


def hb_deduction_rates_at_date(benunit, timelines, instant):
    """Read the common scale and the Northern Ireland working-age exception."""
    path = "gov.dwp.housing_benefit.non_dep_deduction"
    system = benunit.simulation.tax_benefit_system
    brackets = system.parameters.get_child(f"{path}.amount").brackets
    scale = SingleAmountTaxScale()
    for bracket in brackets:
        threshold = hb_timeline_value(timelines[bracket.threshold.name], instant)
        amount = hb_timeline_value(timelines[bracket.amount.name], instant)
        scale.add_bracket(threshold, amount)
    ni_band = hb_timeline_value(
        timelines[f"{path}.northern_ireland_working_age_band"], instant
    )
    return scale, ni_band
