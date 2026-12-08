from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import step_3_income
from policyengine_uk.utils.supplied_inputs import set_model_value, supplied_input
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
from policyengine_uk.variables.gov.hmrc.income_tax.net_income import (
    net_income as baseline_net_income,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.makes_marriage_allowance_election import (
    release,
)
from policyengine_uk.variables.gov.hmrc.income_tax.allowances.personal_allowance import (
    personal_allowance_before_election,
)
from typing import Optional

CPS_PROPOSAL = (
    "https://cps.org.uk/wp-content/uploads/2023/07/CPS_FAMILY-FRIENDLY_TAXATION.pdf"
)


def eligible_cps_spouses(person, period, max_child_age, child_education_levels):
    benunit = person.benunit
    couple_member = person("is_claimant_or_partner", period)
    eligible = benunit("is_married", period) & person(
        "is_marriage_allowance_spouse", period
    )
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
            if not remove_income_condition:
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
            if not remove_income_condition or expanded_ma.ma_rate != 1:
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
            own_allowance = personal_allowance_before_election(
                person, period, parameters
            )
            income = step_3_income(person, period)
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
            amount = allowances.personal_allowance.amount * share
            increment = allowances.marriage_allowance.rounding_increment
            rounded = np.ceil(amount / increment) * increment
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
            "Nil for a person who meets the reform's expansion conditions, "
            "who receives the allowance at any share of reliefs and allowances."
        )
        definition_period = YEAR
        unit = GBP

        def formula(person, period, parameters):
            return where(
                remove_income_condition
                & person("meets_expanded_ma_conditions", period),
                0,
                reduction_at_stake(person, period, parameters),
            )

    class reform(Reform):
        def apply(self):
            self.add_variable(meets_expanded_ma_conditions)
            self.add_variable(cps_uses_full_personal_allowance_transfer)
            self.add_variable(cps_full_marriage_allowance)
            self.add_variable(cps_personal_allowance_transfer)
            self.update_variable(allowances)
            self.update_variable(marriage_allowance_tax_reduction)
            self.update_variable(meets_marriage_allowance_income_conditions)
            self.update_variable(marriage_allowance_transferable_amount)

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
                    set_model_value(
                        branch, "cps_elects_to_split_income", period, elects
                    )
                    return person.benunit.sum(
                        eligible * branch.calculate("income_tax", period)
                    )
                finally:
                    simulation.branches.pop(name, None)
                    release(branch)

            original_tax = joint_tax("cps_separate_income", np.zeros_like(eligible))
            split_tax = joint_tax("cps_split_income", eligible)
            return eligible & (split_tax <= original_tax)

    def pool(person, period, name):
        income = person(name, period)
        elects = person("cps_elects_to_split_income", period)
        if not elects.any():
            return income
        base = income
        add_back = 0
        if name in ("unadjusted_net_income", "net_income_before_trade_loss_relief"):
            net_pay = person("net_pay_pension_relief", period)
            base = where(net_pay > 0, max_(0, income - net_pay), income)
            # Store the split in the model's pre-pension-relief convention:
            # the actual net pay added back here is deducted in allowances.
            add_back = net_pay
        elif name == "trade_loss_relief_against_general_income":
            # Losses at Step 2 can only absorb the income left after net pay.
            # Match the difference between the two pooled net-income bases.
            net_pay = person("net_pay_pension_relief", period)
            before_loss = person("net_income_before_trade_loss_relief", period)
            after_net_pay = max_(0, before_loss - net_pay)
            base = where(net_pay > 0, min_(income, after_net_pay), income)
        return where(elects, person.benunit.sum(elects * base) / 2 + add_back, income)

    class net_income(Variable):
        label = "Net income after the CPS income-splitting election"
        documentation = (
            "Income after trade loss relief and before allowances. Spouses who "
            "elect to split share the income left after net-pay pension relief. "
            "Each spouse's own net-pay relief is added back here because it "
            "comes off through allowances."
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
