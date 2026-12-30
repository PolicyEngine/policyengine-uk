import sys

from policyengine_uk.model_api import *
from policyengine_uk.utils.reform_roles import entered, reform_roles
from policyengine_uk.utils.income_tax import (
    ALLOWANCES,
    CPS_RESTORED_STATUTORY_DEBIT,
    add_with_statutory_marriage_allowance,
    cps_debit_for_comparison,
    cps_income_split_choice,
    effective_income_tax_allowances,
    employee_pension_relief,
    has_supplied_income_base,
    non_pension_reliefs_at_step_3,
    personal_allowance_amount,
    personal_allowance_before_election,
    reliefs_before_personal_allowance,
    step_3_income,
    supplied_tax_input,
    validated_cps_baseline_marriage_allowance_debit,
)
from policyengine_uk.utils.supplied_inputs import (
    set_model_value,
    supplied_input,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.marriage_allowance_reduction_at_stake import (
    reduction_at_stake,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.meets_marriage_allowance_income_conditions import (
    liable_only_at_marriage_allowance_rates,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.allowances import (
    allowances as baseline_allowances,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.marriage_allowance_tax_reduction import (
    marriage_allowance_tax_reduction as baseline_marriage_allowance_tax_reduction,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.marriage_allowance_transferable_amount import (
    rounded_up,
)
from policyengine_uk.variables.gov.hmrc.income_tax.net_income import (
    net_income as baseline_net_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.adjusted_net_income import (
    adjusted_net_income as baseline_adjusted_net_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.makes_marriage_allowance_election import (
    release,
)
from typing import Optional

CPS_PROPOSAL = (
    "https://cps.org.uk/wp-content/uploads/2023/07/CPS_FAMILY-FRIENDLY_TAXATION.pdf"
)


def eligible_cps_spouses(
    person, period, max_child_age, child_education_levels, *, splitting=False
):
    benunit = person.benunit
    couple_member = person("is_claimant_or_partner", period)
    eligible = benunit("is_married", period) & person(
        "is_marriage_allowance_spouse", period
    )
    if splitting and not entered(person, "is_marriage_allowance_spouse", period):
        roles, supplied = reform_roles(person, period)
        # In the absence of role inputs, two married adults can identify
        # themselves as spouses even across the presumed parent/child age gap.
        married = benunit("is_married", period)
        units = person.simulation.populations["benunit"]
        if not entered(units, "is_married", period) and not entered(
            units, "relation_type", period
        ):
            married = benunit.sum(roles) == 2
        if entered(person, "marital_status", period):
            status = person("marital_status", period)
            spouses = (status == status.possible_values.MARRIED) & person(
                "is_hbai_adult", period
            )
            roles = where(married & (benunit.sum(spouses) == 2), spouses, roles)
            married = married & spouses
        couple_member = where(supplied, couple_member, roles)
        pair = married & couple_member
        eligible = where(supplied, eligible, pair & (benunit.sum(pair) == 2))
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
    remove_income_condition: bool = True,
    _parameter_driven: bool = False,
) -> Reform:
    def removes_income_condition(parameters, period):
        if _parameter_driven:
            return parameters(
                period
            ).gov.contrib.cps.marriage_tax_reforms.expanded_ma.remove_income_condition
        return remove_income_condition

    class meets_expanded_ma_conditions(Variable):
        label = "Qualifies for an expanded Marriage Allowance"
        entity = Person
        definition_period = YEAR
        value_type = bool

        def formula(person, period):
            child_age_limit = max_child_age
            if _parameter_driven:
                root = person.simulation.tax_benefit_system.parameters
                expanded_ma = root(
                    period
                ).gov.contrib.cps.marriage_tax_reforms.expanded_ma
                baseline = root.baseline(
                    period
                ).gov.contrib.cps.marriage_tax_reforms.expanded_ma
                if not (
                    expanded_ma.remove_income_condition
                    or expanded_ma.ma_rate != baseline.ma_rate
                ):
                    return False
                cap = expanded_ma.max_child_age
                child_age_limit = cap if cap > 0 else None
            return eligible_cps_spouses(
                person, period, child_age_limit, child_education_levels
            )

    class meets_marriage_allowance_income_conditions(Variable):
        label = "Meets Marriage Allowance income conditions"
        documentation = (
            "Whether this person pays income tax only at the rates that allow "
            "a Marriage Allowance election, or meets the reform's expansion "
            "conditions, which lift that restriction."
        )
        entity = Person
        definition_period = YEAR
        value_type = bool
        reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/55B"

        def formula(person, period, parameters):
            conditions = liable_only_at_marriage_allowance_rates(
                person, period, parameters
            )
            if not removes_income_condition(parameters, period):
                return conditions
            return conditions | person("meets_expanded_ma_conditions", period)

    class cps_uses_full_personal_allowance_transfer(Variable):
        value_type = bool
        entity = Person
        label = "Subject to the CPS fully transferable Personal Allowance"
        definition_period = YEAR
        reference = CPS_PROPOSAL

        def formula(person, period, parameters):
            expanded_ma = parameters(
                period
            ).gov.contrib.cps.marriage_tax_reforms.expanded_ma
            if (
                not removes_income_condition(parameters, period)
                or expanded_ma.ma_rate != 1
            ):
                return False
            return person("meets_expanded_ma_conditions", period)

    class cps_full_marriage_allowance(Variable):
        value_type = float
        entity = Person
        label = "Unused Personal Allowance received under the CPS proposal"
        definition_period = YEAR
        unit = GBP
        reference = CPS_PROPOSAL

        def formula(person, period, parameters):
            eligible = person("cps_uses_full_personal_allowance_transfer", period)
            if not eligible.any():
                return 0
            # Work out how much of the tapered own allowance each spouse
            # needs at Step 3, without invoking the statutory election.
            own_allowance = supplied_input(person, "personal_allowance", period)
            if own_allowance is None:
                # A supplied total of allowances takes precedence over the
                # pensioner setting, so the transfer out of it does too.
                supplied = supplied_tax_input(person, ALLOWANCES, period)
                gov = parameters(period).gov
                own_allowance = personal_allowance_before_election(
                    person,
                    period,
                    parameters,
                    amount=None
                    if supplied is None
                    else gov.hmrc.income_tax.allowances.personal_allowance.amount,
                )
            income = step_3_income(person, period, parameters)
            unused = where(eligible, max_(0, own_allowance - income), 0)
            partner_unused = person.benunit.sum(unused) - unused
            recipient = (
                eligible
                & person("would_claim_marriage_allowance", period)
                & (income > own_allowance)
            )
            # No rounding, rate test or taper on the transferred part
            # (Family-Friendly Taxation, pp. 24-27).
            return where(recipient, partner_unused, 0)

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
            return where(
                person("cps_uses_full_personal_allowance_transfer", period),
                received - given,
                0,
            )

    class allowances(Variable):
        adds = [*baseline_allowances.adds, "cps_personal_allowance_transfer"]

    class cps_restored_statutory_debit(Variable):
        label = "Statutory Marriage Allowance debit restored by the CPS full transfer"
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = GBP

        def formula(person, period):
            return validated_cps_baseline_marriage_allowance_debit(person, period)

    class cps_effective_allowances(Variable):
        label = "Income tax allowances with the CPS full transfer"
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = GBP

        def formula(person, period):
            return effective_income_tax_allowances(person, period)

    class marriage_allowance_tax_reduction(Variable):
        def formula(person, period, parameters):
            reduction = baseline_marriage_allowance_tax_reduction.formula(
                person, period, parameters
            )
            # The CPS allowance replaces, rather than supplements, a Step 6
            # reduction, including when a statutory receipt was supplied.
            return where(
                person("cps_uses_full_personal_allowance_transfer", period),
                0,
                reduction,
            )

    class marriage_allowance_transferable_amount(Variable):
        value_type = float
        entity = Person
        label = "Marriage Allowance transferable amount"
        documentation = (
            "The share of the personal allowance a Marriage Allowance election "
            "transfers, at the reform's rate for couples meeting its expansion "
            "conditions, rounded up to the rounding increment. Nil for couples "
            "covered by the CPS full Personal Allowance transfer instead."
        )
        definition_period = YEAR
        reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/55B"
        unit = GBP

        def formula(person, period, parameters):
            p = parameters(period)
            allowances = p.gov.hmrc.income_tax.allowances
            share = where(
                person("meets_expanded_ma_conditions", period),
                p.gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate,
                allowances.marriage_allowance.max,
            )
            amount = personal_allowance_amount(person, period, p.gov) * share
            increment = allowances.marriage_allowance.rounding_increment
            rounded = rounded_up(amount, increment)
            # 2015-16 is a fixed amount (ITA 2007 s. 55B(4)(a)) unless the
            # reform's expansion applies.
            fixed = allowances.marriage_allowance.fixed_amount
            if fixed != 0:
                rounded = where(
                    person("meets_expanded_ma_conditions", period), rounded, fixed
                )
            # For the full-transfer option no statutory amount can be given
            # up or received, in either the real or hypothetical election.
            return where(
                person("cps_uses_full_personal_allowance_transfer", period),
                0,
                rounded,
            )

    class marriage_allowance_reduction_at_stake(Variable):
        value_type = float
        entity = Person
        label = "Marriage Allowance tax reduction at stake in the share of deductions"
        documentation = (
            "Nil in a year when the reform removes the income condition, for a "
            "person who meets its expansion conditions: they receive the "
            "allowance at any share of reliefs and allowances. A reform that "
            "changes only the rate keeps the income condition, so an amount "
            "can still be at stake."
        )
        definition_period = YEAR
        unit = GBP

        def formula(person, period, parameters):
            return where(
                removes_income_condition(parameters, period)
                & person("meets_expanded_ma_conditions", period),
                0,
                reduction_at_stake(person, period, parameters),
            )

    class income_tax_pre_charges(Variable):
        def formula(person, period, parameters):
            names = parameters(period).gov.hmrc.income_tax.step_5_tax_components
            return add_with_statutory_marriage_allowance(
                person, period, names, "step_5_tax_components"
            )

    class income_tax_charges(Variable):
        def formula(person, period, parameters):
            names = parameters(period).gov.hmrc.income_tax.step_7_additional_tax
            return add_with_statutory_marriage_allowance(
                person, period, names, "step_7_additional_tax"
            )

    class pension_contributions(Variable):
        def formula(person, period, parameters):
            names = parameters(period).gov.hmrc.pensions.pensions_programs
            return add_with_statutory_marriage_allowance(
                person, period, names, "pensions_programs"
            )

    class reform(Reform):
        def apply(self):
            # An explicit class can follow its dated reform in the same scenario.
            self.replace_variable(meets_expanded_ma_conditions)
            self.replace_variable(cps_uses_full_personal_allowance_transfer)
            self.replace_variable(cps_full_marriage_allowance)
            self.replace_variable(cps_personal_allowance_transfer)
            self.update_variable(allowances)
            self.replace_variable(cps_restored_statutory_debit)
            self.replace_variable(cps_effective_allowances)
            self.update_variable(marriage_allowance_tax_reduction)
            self.update_variable(meets_marriage_allowance_income_conditions)
            self.update_variable(marriage_allowance_transferable_amount)

            self.update_variable(marriage_allowance_reduction_at_stake)
            self.update_variable(income_tax_pre_charges)
            self.update_variable(income_tax_charges)
            self.update_variable(pension_contributions)

    return reform


def create_marriage_neutral_income_tax_reform(
    max_child_age: Optional[int] = None,
    child_education_levels: Optional[List[str]] = None,
    _parameter_driven: bool = False,
) -> Reform:
    class meets_ma_neutral_tax_conditions(Variable):
        label = "Qualifies to split income under the CPS proposal"
        entity = Person
        definition_period = YEAR
        value_type = bool

        def formula(person, period):
            child_age_limit = max_child_age
            if _parameter_driven:
                neutral = person.simulation.tax_benefit_system.parameters(
                    period
                ).gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it
                if not neutral.neutralise_income_tax:
                    return False
                cap = neutral.max_child_age
                child_age_limit = cap if cap > 0 else None
            return eligible_cps_spouses(
                person, period, child_age_limit, child_education_levels, splitting=True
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
            if has_supplied_income_base(person, period):
                # The supplied final income takes precedence over the split.
                # Its source and pre-loss breakdown may be unavailable.
                return np.zeros_like(eligible)

            simulation = person.simulation
            restored_debit = cps_debit_for_comparison(person, period)

            def joint_tax(name, elects):
                while name in simulation.branches or name == simulation.branch_name:
                    name += "_"
                branch = simulation.get_branch(name)
                try:
                    set_model_value(
                        branch, "cps_elects_to_split_income", period, elects
                    )
                    if restored_debit is not None:
                        set_model_value(
                            branch, CPS_RESTORED_STATUTORY_DEBIT, period, restored_debit
                        )
                    return person.benunit.sum(
                        eligible * branch.calculate("income_tax", period)
                    )
                finally:
                    simulation.branches.pop(name, None)
                    release(branch)

            # The 2017 winter fuel calculation can already be close to the
            # default depth when it reaches these two nested tax calculations.
            limit = sys.getrecursionlimit()
            try:
                if limit < 1_100:
                    sys.setrecursionlimit(1_100)
                original_tax = joint_tax("cps_separate_income", np.zeros_like(eligible))
                split_tax = joint_tax("cps_split_income", eligible)
            finally:
                if limit < 1_100:
                    sys.setrecursionlimit(limit)
            return eligible & (split_tax <= original_tax)

    def pool(person, period, parameters, name):
        income = person(name, period)
        elects = cps_income_split_choice(person, period)
        if not elects.any():
            return income
        base = income
        add_back = 0
        if name in ("unadjusted_net_income", "net_income_before_trade_loss_relief"):
            deductions = reliefs_before_personal_allowance(person, period, parameters)
            base = where(deductions != 0, max_(0, income - deductions), income)
            # Keep only the reliefs that final tax deducts in allowances
            # in the stored net-income bases.
            add_back = deductions
        elif name == "trade_loss_relief_against_general_income":
            # Losses can only absorb the income the other reliefs leave.
            # Match the difference between the two pooled net-income bases.
            deductions = reliefs_before_personal_allowance(person, period, parameters)
            before_loss = person("net_income_before_trade_loss_relief", period)
            available = max_(0, before_loss - deductions)
            base = where(deductions != 0, min_(income, available), income)
        return where(elects, person.benunit.sum(elects * base) / 2 + add_back, income)

    class net_income(Variable):
        label = "Net income after the CPS income-splitting election"
        documentation = (
            "Income after trade loss relief and before allowances. Spouses who "
            "elect to split share the income left after the reliefs accounted "
            "for at Steps 1 and 2. Each spouse's own reliefs deducted through "
            "allowances are restored here so they come off once."
        )
        reference = CPS_PROPOSAL

        def formula(person, period, parameters):
            return pool(person, period, parameters, "unadjusted_net_income")

    class adjusted_net_income(Variable):
        def formula(person, period, parameters):
            income = baseline_adjusted_net_income.formula(person, period, parameters)
            elects = cps_income_split_choice(person, period)
            if not elects.any():
                return income
            # The standard formula already removes the pension add-back.
            return where(
                elects, income - non_pension_reliefs_at_step_3(person, period), income
            )

    class cps_split_allowance_adjustment(Variable):
        label = "Adjustment for allocation of deductions on split income"
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = GBP

        def formula(person, period, parameters):
            elects = cps_income_split_choice(person, period)
            if not elects.any():
                return 0
            employee = employee_pension_relief(person, period, parameters)
            other = non_pension_reliefs_at_step_3(person, period)
            step_1 = np.clip(person("net_pay_pension_relief", period), 0, employee)
            income = person("net_income_before_trade_loss_relief", period)
            usable_step_2 = min_(employee - step_1 + other, max_(0, income - step_1))
            shared = person.benunit.sum(elects * usable_step_2) / 2
            # Replace the individual add-back with each spouse's share of the
            # usable Step 2 deductions, in both the base and the allowances.
            # Neither spouse starts with less than their full share of the
            # individual income categories. Net pay at Step 1 came off wages.
            return where(elects, shared - employee - other, 0)

    class cps_pooled_pension_contributions_relief(Variable):
        label = "Relief-at-source adjustment for allocating deductions on split income"
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = GBP

        def formula(person, period, parameters):
            pension = person("pension_contributions_relief", period)
            elects = cps_income_split_choice(person, period)
            if not elects.any():
                return pension
            # Employee relief is already deducted at Step 1 or in the shared
            # Step 2 deductions. Only relief at source still works like a
            # band extension in the allocation search.
            return where(
                elects,
                pension - employee_pension_relief(person, period, parameters),
                pension,
            )

    def pooled_tax_base(source):
        class pooled_base(Variable):
            label = "Pooled tax base under the CPS income-splitting election"
            value_type = float
            entity = Person
            definition_period = YEAR
            unit = GBP

            def formula(person, period, parameters):
                if source == "allowances":
                    return effective_income_tax_allowances(person, period, split=True)
                if source == "net_income":
                    base = person(source, period)
                    return base + person("cps_split_allowance_adjustment", period)
                if source == "net_income_before_trade_loss_relief":
                    base = pool(person, period, parameters, source)
                    return base + person("cps_split_allowance_adjustment", period)
                return pool(person, period, parameters, source)

        pooled_base.__name__ = f"cps_pooled_{source}"
        return pooled_base

    class reform(Reform):
        def apply(self):
            # An explicit class can follow its dated reform in the same scenario.
            self.replace_variable(meets_ma_neutral_tax_conditions)
            self.replace_variable(cps_elects_to_split_income)
            self.replace_variable(unadjusted_net_income)
            self.replace_variable(cps_split_allowance_adjustment)
            self.replace_variable(cps_pooled_pension_contributions_relief)
            self.update_variable(net_income)
            self.update_variable(adjusted_net_income)
            for source in (
                "net_income",
                "allowances",
                "taxable_savings_interest_income",
                "taxable_dividend_income",
                "taxable_property_income",
                "trade_loss_relief_against_general_income",
                "net_income_before_trade_loss_relief",
            ):
                self.replace_variable(pooled_tax_base(source))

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
            remove_income_condition=bool(remove_income_condition),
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
expanded_ma_reform_rate_only = create_expanded_ma_reform(remove_income_condition=False)
marriage_neutral_it_reform = create_marriage_neutral_income_tax_reform()


def create_period_aware_expanded_ma_reform(parameters, period):
    """The expanded Marriage Allowance, applied only in the years its switch is
    on or its rate differs from the unreformed one."""
    from policyengine_uk.reforms.reforms import (
        finite_parameter_activation,
        apply_period_aware_reform,
    )

    prefix = "gov.contrib.cps.marriage_tax_reforms.expanded_ma."
    leaves = [
        parameters.get_child(prefix + "remove_income_condition"),
        parameters.get_child(prefix + "ma_rate"),
        parameters.baseline.get_child(prefix + "ma_rate"),
    ]
    if not finite_parameter_activation(
        leaves, lambda values: bool(values[0]) or values[1] != values[2]
    ):
        return None

    def active(root, year):
        p = root(year).gov.contrib.cps.marriage_tax_reforms.expanded_ma
        return (
            p.remove_income_condition
            or p.ma_rate
            != root.baseline(
                year
            ).gov.contrib.cps.marriage_tax_reforms.expanded_ma.ma_rate
        )

    class reform(Reform):
        def apply(self):
            apply_period_aware_reform(
                self,
                create_expanded_ma_reform(_parameter_driven=True),
                (
                    "allowances",
                    "marriage_allowance_tax_reduction",
                    "meets_marriage_allowance_income_conditions",
                    "marriage_allowance_transferable_amount",
                    "marriage_allowance_reduction_at_stake",
                    "income_tax_pre_charges",
                    "income_tax_charges",
                    "pension_contributions",
                ),
                active,
            )

    return reform


def create_period_aware_marriage_neutral_reform(parameters, period):
    """The marriage-neutral income tax, applied only in the years its switch
    is on."""
    from policyengine_uk.reforms.reforms import (
        parameter_ever_true,
        apply_period_aware_reform,
    )

    path = (
        "gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax"
    )
    if not parameter_ever_true(parameters, path):
        return None

    def active(root, year):
        return root(
            year
        ).gov.contrib.cps.marriage_tax_reforms.marriage_neutral_it.neutralise_income_tax

    class reform(Reform):
        def apply(self):
            apply_period_aware_reform(
                self,
                create_marriage_neutral_income_tax_reform(_parameter_driven=True),
                ("net_income", "adjusted_net_income"),
                active,
            )

    return reform


def create_period_aware_marriage_tax_reform(parameters, period):
    """The CPS reforms whose parameters switch them on in any year, each
    applied only in the years they do. ``create_marriage_tax_reform`` reads
    the parameters for ``period`` alone and applies the reforms in every year.
    """
    reforms = [
        reform
        for reform in (
            create_period_aware_expanded_ma_reform(parameters, period),
            create_period_aware_marriage_neutral_reform(parameters, period),
        )
        if reform is not None
    ]
    if not reforms:
        return None

    class reform(Reform):
        def apply(self):
            for part in reforms:
                part.apply(self)

    return reform
