from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.meets_marriage_allowance_income_conditions import (
    liable_only_at_marriage_allowance_rates,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.allowances import (
    allowances as baseline_allowances,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.marriage_allowance_tax_reduction import (
    marriage_allowance_tax_reduction as baseline_marriage_allowance_tax_reduction,
)
from policyengine_uk.variables.gov.hmrc.income_tax.net_income import (
    net_income as baseline_net_income,
)
from typing import Optional

CPS_PROPOSAL = (
    "https://cps.org.uk/wp-content/uploads/2023/07/CPS_FAMILY-FRIENDLY_TAXATION.pdf"
)


def uses_full_personal_allowance_transfer(parameters, period):
    expanded_ma = parameters(period).gov.contrib.cps.marriage_tax_reforms.expanded_ma
    return expanded_ma.ma_rate == 1 and expanded_ma.remove_income_condition


def eligible_cps_spouses(person, period, max_child_age, child_education_levels):
    benunit = person.benunit
    couple_member = person("is_claimant_or_partner", period)
    spouse = benunit("is_married", period) & (benunit.sum(couple_member) == 2)
    eligible = spouse & couple_member
    if max_child_age is not None:
        return eligible & benunit.any(
            ~couple_member & (person("age", period) < max_child_age)
        )
    if child_education_levels is not None:
        current_education = person("current_education", period).decode_to_str()
        return eligible & benunit.any(
            ~couple_member & np.isin(current_education, child_education_levels)
        )
    return eligible


def create_expanded_ma_reform(
    max_child_age: Optional[int] = None,
    child_education_levels: Optional[List[str]] = None,
) -> Reform:
    class meets_expanded_ma_conditions(Variable):
        label = "Qualifies for an expanded Marriage Allowance"
        entity = Person
        definition_period = YEAR
        value_type = bool

        def formula(person, period):
            return eligible_cps_spouses(
                person, period, max_child_age, child_education_levels
            )

    class meets_marriage_allowance_income_conditions(Variable):
        label = "Meets Marriage Allowance income conditions"
        documentation = (
            "Whether this person meets the statutory Marriage Allowance income "
            "conditions or this reform's expansion conditions."
        )
        entity = Person
        definition_period = YEAR
        value_type = bool
        reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/55B"

        def formula(person, period, parameters):
            base_eligible = liable_only_at_marriage_allowance_rates(
                person, period, parameters
            )
            # Expand to people liable above those rates who meet the reform's
            # expansion conditions.
            expansion = person("meets_expanded_ma_conditions", period) & ~base_eligible
            return base_eligible | expansion

    class cps_full_marriage_allowance(Variable):
        value_type = float
        entity = Person
        label = "Unused Personal Allowance received under the CPS proposal"
        definition_period = YEAR
        unit = GBP
        reference = CPS_PROPOSAL

        def formula(person, period, parameters):
            if not uses_full_personal_allowance_transfer(parameters, period):
                return 0
            marital = person("marital_status", period)
            recipient = (
                (marital == marital.possible_values.MARRIED)
                & person("is_claimant_or_partner", period)
                & person("meets_expanded_ma_conditions", period)
                & person("would_claim_marriage_allowance", period)
                & (person("net_income", period) > person("personal_allowance", period))
            )
            return where(
                recipient, person("partners_unused_personal_allowance", period), 0
            )

    class cps_personal_allowance_transfer(Variable):
        value_type = float
        entity = Person
        label = "Net Personal Allowance transfer under the CPS proposal"
        definition_period = YEAR
        unit = GBP
        reference = CPS_PROPOSAL

        def formula(person, period):
            received = person("cps_full_marriage_allowance", period)
            given = person.benunit.sum(received) - received
            return where(person("is_claimant_or_partner", period), received - given, 0)

    class allowances(Variable):
        adds = [*baseline_allowances.adds, "cps_personal_allowance_transfer"]

    class marriage_allowance_tax_reduction(Variable):
        def formula(person, period, parameters):
            reduction = baseline_marriage_allowance_tax_reduction.formula(
                person, period, parameters
            )
            return where(
                person("cps_full_marriage_allowance", period) > 0, 0, reduction
            )

    class marriage_allowance(Variable):
        value_type = float
        entity = Person
        label = "Marriage Allowance"
        definition_period = YEAR
        reference = "https://www.legislation.gov.uk/ukpga/2007/3/part/3/chapter/3A"
        unit = GBP

        def formula(person, period, parameters):
            marital = person("marital_status", period)
            married = marital == marital.possible_values.MARRIED
            eligible = (
                married
                & person("is_claimant_or_partner", period)
                & person("meets_marriage_allowance_income_conditions", period)
            )
            transferable_amount = person("partners_unused_personal_allowance", period)
            allowances = parameters(period).gov.hmrc.income_tax.allowances
            capped_percentage = allowances.marriage_allowance.max
            expanded_ma_cap = parameters(
                period
            ).gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate
            capped_percentage = where(
                person("meets_expanded_ma_conditions", period),
                expanded_ma_cap,
                capped_percentage,
            )
            max_amount = allowances.personal_allowance.amount * capped_percentage
            amount_if_eligible_pre_rounding = max_(
                min_(transferable_amount, max_amount), 0
            )
            # Round up.
            rounding_increment = allowances.marriage_allowance.rounding_increment
            amount_if_eligible = (
                np.ceil(amount_if_eligible_pre_rounding / rounding_increment)
                * rounding_increment
            )
            takes_up = person("would_claim_marriage_allowance", period)
            statutory_treatment = eligible * amount_if_eligible * takes_up
            if not uses_full_personal_allowance_transfer(parameters, period):
                return statutory_treatment
            return where(
                person("meets_expanded_ma_conditions", period),
                person("cps_full_marriage_allowance", period),
                statutory_treatment,
            )

    class marriage_allowance_reduction_at_stake(Variable):
        value_type = float
        entity = Person
        label = "Marriage Allowance tax reduction at stake in the share of deductions"
        documentation = (
            "Nil for a person who meets the reform's expansion conditions, "
            "who receives the allowance at any share of reliefs and allowances."
        )
        definition_period = YEAR
        unit = GBP

        def formula(person, period, parameters):
            return where(
                person("meets_expanded_ma_conditions", period),
                0,
                person("marriage_allowance_appropriate_percentage", period)
                * person("marriage_allowance_if_income_conditions_met", period),
            )

    class reform(Reform):
        def apply(self):
            self.add_variable(meets_expanded_ma_conditions)
            self.add_variable(cps_full_marriage_allowance)
            self.add_variable(cps_personal_allowance_transfer)
            self.update_variable(allowances)
            self.update_variable(marriage_allowance_tax_reduction)
            self.update_variable(meets_marriage_allowance_income_conditions)
            self.update_variable(marriage_allowance)
            self.update_variable(marriage_allowance_reduction_at_stake)

    return reform


def create_marriage_neutral_income_tax_reform(
    max_child_age: Optional[int] = None,
    child_education_levels: Optional[List[str]] = None,
) -> Reform:
    class meets_ma_neutral_tax_conditions(Variable):
        label = "Qualifies to split income under the CPS proposal"
        entity = Person
        definition_period = YEAR
        value_type = bool

        def formula(person, period):
            return eligible_cps_spouses(
                person, period, max_child_age, child_education_levels
            )

    class unadjusted_net_income(Variable):
        value_type = float
        entity = Person
        label = "Taxable income after tax reliefs and before allowances"
        definition_period = YEAR
        reference = "Income Tax Act 2007 s. 23"
        unit = GBP

        def formula(person, period, parameters):
            return baseline_net_income.formula(person, period, parameters)

    class cps_elects_to_split_income(Variable):
        value_type = bool
        entity = Person
        label = "Elects to split income under the CPS proposal"
        definition_period = YEAR

        def formula(person, period):
            eligible = person("meets_ma_neutral_tax_conditions", period)
            if not eligible.any():
                return eligible
            if any(
                supplied_input(person, name, period) is not None
                for name in ("adjusted_net_income", "net_income")
            ):
                return False

            def joint_tax(name, elects):
                simulation = person.simulation
                while name in simulation.branches or name == simulation.branch_name:
                    name += "_"
                branch = simulation.get_branch(name)
                try:
                    branch.set_input("cps_elects_to_split_income", period, elects)
                    return person.benunit.sum(
                        eligible * branch.calculate("income_tax", period)
                    )
                finally:
                    simulation.branches.pop(name, None)

            original_tax = joint_tax("cps_separate_income", np.zeros_like(eligible))
            split_tax = joint_tax("cps_split_income", eligible)
            return eligible & (split_tax <= original_tax)

    def pool(person, period, name):
        income = person(name, period)
        elects = person("cps_elects_to_split_income", period)
        return where(elects, person.benunit.sum(elects * income) / 2, income)

    class net_income(Variable):
        label = "Net income after the CPS income-splitting election"
        documentation = (
            "Income after trade loss relief and before allowances, split equally "
            "between spouses who elect to pool their income for tax."
        )
        reference = CPS_PROPOSAL

        def formula(person, period):
            return pool(person, period, "unadjusted_net_income")

    def pooled_tax_base(source):
        class pooled_base(Variable):
            label = "Pooled tax base under the CPS income-splitting election"
            value_type = float
            entity = Person
            definition_period = YEAR
            unit = GBP

            def formula(person, period):
                return pool(person, period, source)

        pooled_base.__name__ = f"cps_pooled_{source}"
        return pooled_base

    class reform(Reform):
        def apply(self):
            self.add_variable(meets_ma_neutral_tax_conditions)
            self.add_variable(cps_elects_to_split_income)
            self.add_variable(unadjusted_net_income)
            self.update_variable(net_income)
            for source in (
                "taxable_savings_interest_income",
                "taxable_dividend_income",
                "taxable_property_income",
                "trade_loss_relief_against_general_income",
                "net_income_before_trade_loss_relief",
            ):
                self.add_variable(pooled_tax_base(source))

    return reform


def create_marriage_tax_reform(parameters, period):
    cps = parameters(period).gov.contrib.cps.marriage_tax_reforms
    remove_income_condition = cps.expanded_ma.remove_income_condition
    rate = cps.expanded_ma.ma_rate
    # The expanded Marriage Allowance switches on from its own parameters
    # only: its switch, or a rate other than its own unreformed value.
    # Comparing the rate with the statutory rate instead would switch it on
    # whenever the statutory rate changed, replacing that rate with the
    # reform's and opening the allowance to higher-rate taxpayers (#2551).
    unreformed = parameters.baseline.gov.contrib.cps.marriage_tax_reforms
    default_rate = unreformed.expanded_ma.ma_rate(period)
    ma_max_child_age = cps.expanded_ma.max_child_age
    neutralise_income_tax = cps.marriage_neutral_it.neutralise_income_tax
    it_max_child_age = cps.marriage_neutral_it.max_child_age

    if remove_income_condition or rate != default_rate:
        ma_reform = create_expanded_ma_reform(
            max_child_age=ma_max_child_age if ma_max_child_age > 0 else None,
        )
    else:
        ma_reform = None
    if neutralise_income_tax:
        it_reform = create_marriage_neutral_income_tax_reform(
            max_child_age=it_max_child_age if it_max_child_age > 0 else None,
        )
    else:
        it_reform = None

    if ma_reform is not None:
        if it_reform is not None:
            return ma_reform, it_reform
        else:
            return ma_reform
    else:
        if it_reform is not None:
            return it_reform
        else:
            return None


# Module-level reform instances for use in YAML tests (reference by dotted import path).
# These build the reform classes with no child-age / education conditions, so the reform
# applies to every married couple regardless of child presence.
expanded_ma_reform = create_expanded_ma_reform()
marriage_neutral_it_reform = create_marriage_neutral_income_tax_reform()
