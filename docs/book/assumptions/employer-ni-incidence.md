# Employer National Insurance incidence

Changes in employer National Insurance can change wages, tax receipts and household
income through the model's incidence assumptions. Secondary Class 1 and Class 1A
on benefits in kind use the same channels. The parameters under
`gov.contrib.policyengine.employer_ni` default to:

| Parameter | Default | Implemented role |
|---|---:|---|
| `employee_incidence` | 1 | Scales the computed fixed-employer-cost pay adjustment |
| `consumer_incidence` | 0.5 | Allocates remaining employer-cost changes by consumption shares |
| `capital_incidence` | 0.5 | Allocates remaining employer-cost changes by corporate wealth shares |

These values are adjustable model assumptions. No empirical estimate is claimed
for the defaults, and this page does not select a preferred incidence assumption.

## Wage adjustment and supplied income

For each person, the wage channel compares these between the baseline and the
reform: the secondary Class 1 rate, threshold and employer-pension exemption;
whether an employer pays secondary Class 1 on the person at all; and the person's
Class 1A liability. Where one of them changes, it solves for pay holding modeled
employer cost fixed, then multiplies the pay change by `employee_incidence`. At `1`,
the full computed adjustment applies in the same model year. A change in the taxable
value of a benefit can change Class 1A and trigger this response even when every
Class 1 parameter stays the same.

The comparison is of two sets of rules for one household. Both sides use the reform
simulation's own inputs for the period, such as age, apprenticeship, company car,
pay and salary sacrifice, whether they were given at the start or set, changed or
deleted later. An input is never a reform, so without a reform the response is
zero. That includes inputs that a scenario sets, and inputs projected from an
earlier year with a growth rate that the reform changes. Everything worked out from
the inputs, such as who is liable, whose threshold is higher and what a benefit is
worth, is read under current law for the baseline side and under the reform for the
other. So a reform of who counts as an apprentice changes the pay of the people it
moves into or out of the relief.

Three things limit this. A simulation rebuilt with another number of people after
construction (`build_from_situation`) has no current-law copy of them, so its own
values stand on both sides: a change in the rate or a threshold still gives a
response, and a change in Class 1A, in who is liable or in who is an apprentice
gives none. A value set for a variable after a reform has neutralized it is not
stored (Core warns), so the baseline side keeps the last value entered before
that. And the labour supply response, where a reform sets its elasticities, compares
with the baseline's own inputs, so an input set later changes that response.

Employer cost includes cash pay, statutory pay, employer pension contributions,
secondary Class 1 and Class 1A. It excludes the tax valuation of the benefits
themselves. The solver subtracts the reform's Class 1A liability from the baseline
total cost, then solves the existing piecewise Class 1 cost equation. The cash-pay
floor prevents negative pay.

A reform written in Python can also redefine what the charges are worked out from:

- **It removes secondary Class 1, Class 1A or their total** (`ni_class_1_employer`,
  `ni_class_1a`, `ni_employer`), by neutralizing the variable or abolishing it
  (`gov.abolitions`). The charge is then nil on the reform's side, and the saving goes
  through the channels like any other.
- **It gives secondary Class 1, its earnings (`ni_class_1_income`) or the total a
  new formula.** Where that gives a person another charge than the rate on earnings
  above the threshold, the solver subtracts that charge from the baseline cost, at
  its value before this pay response. If the new charge moves with pay, the
  employer's cost then ends off the baseline's.
- **It makes a benefit in kind, liability, an apprenticeship, employer pension
  contributions or statutory pay depend on this year's or last year's pay.** The
  solver takes each at its value before this pay response, because otherwise the
  response would depend on itself. Say a benefit is worth a tenth of pay, and pay is
  £40,000 in 2026. The solver subtracts Class 1A of 15% × £4,000 = £600, and pay falls
  to £39,478.26. The benefit and its Class 1A then follow the new pay, so the
  employer's cost ends £7.83 below the baseline's £45,250. A pension that follows pay
  moves the cost in the same way. `baseline_employer_cost` holds the pension and
  statutory pay at their values after the response.

Some new formulas stop with an error, where the model without this response gave no pay
change. They include:

- a benefit in kind, liability or an apprenticeship that depends on pay two or more
  years back, or on last year's pay in 2015 or 2016, when the model's parameters start;
- secondary Class 1 or its earnings, where they depend on pay two or more years back;
- a benefit in kind worked out from the employer's cost, or from a later year's pay;
- a salary sacrifice excess (`salary_sacrifice_pension_ni_excess`) that depends on
  pay, when an employer charge changes too;
- a baseline assigned to the simulation that already has the same pay-dependent
  benefit as the reform, so the reform defines nothing anew.

Under current law, and under any reform that changes parameters without abolishing
one of these variables, none of them depends on pay in this way, and the solver
handles secondary Class 1 itself exactly.

The formula returns zero without a baseline, at employee incidence zero, when the
person's own Class 1 liability and schedule and their Class 1A are unchanged, or
when prior cash pay is zero. A positive earner below a Class 1 threshold can still
bear a Class 1A change, including an earner within the under-21 zero-rate band and
one under 16, on whom an employer pays no secondary Class 1.

A change in the salary sacrifice cap alone gives no response here. The model has
a separate assumption for it: employers spread the cost over everyone's pay
(`salary_sacrifice_broad_base_haircut`), so a response by the people who
sacrifice would count the cost twice. The haircut is one rate whenever there is a
cap, so moving the cap from one amount to another changes no pay. The rate is an
estimate for the whole economy, so the pay it takes need not equal the cost of
the cap in a given simulation. Where a person's liability, rate, threshold, pension
exemption or Class 1A changes as well, the solver holds their whole employer cost
fixed, the cap's effect included.

The comparison holds the rest of the reform simulation's earnings the same on both
sides: the labour supply response (`employment_income_behavioral_response`),
statutory pay and employer pension contributions. The baseline cost is therefore
what current law's employer National Insurance and salary sacrifice cap would
make those earnings cost. That is the current-law simulation's own employer cost
where the reform changes none of the three and both were given the same inputs.
With a labour supply response, it differs from it by the response and the employer
National Insurance on it. Where the baseline is itself a reform of employer
National Insurance, its pay response is left out
([#3252](https://github.com/PolicyEngine/policyengine-uk/issues/3252)).

`employment_income` adds this adjustment to `employment_income_before_lsr` and
other earnings components. An input actually stored in the final
`employment_income` holder overrides its formula. The UK `Simulation` constructor
moves situation inputs named `employment_income` to `employment_income_before_lsr`.
Consequently, putting that field in a constructor situation can still allow the
wage response. The example below demonstrates an override with `set_input` after
construction and before calculation. Dataset and other input routes should be
checked for which earnings holder they populate. The baseline cost is worked out
from `employment_income_before_lsr`, so pay set as the final `employment_income`
after construction enters the reform's employer cost and not the baseline's. To
change pay after construction, set `employment_income_before_lsr`.

The wage formula is in
`policyengine_uk/variables/contrib/policyengine/employer_ni/employer_ni_fixed_employer_cost_change.py`.
The [earnings components](https://github.com/PolicyEngine/policyengine-uk/blob/1a67b37d4848afeaf3eb396255dacf2af6780dc2/policyengine_uk/variables/input/employment_income.py)
and [constructor remapping](https://github.com/PolicyEngine/policyengine-uk/blob/1a67b37d4848afeaf3eb396255dacf2af6780dc2/policyengine_uk/simulation.py#L573)
provide the other implementation details.

## Consumer and capital channels

Consumer and capital incidence apply to the remaining change in modeled employer
cost after the wage response. Each is zero when its own parameter is zero or
employee incidence is one. Otherwise, the formulas use person weights and allocate
that change using household consumption or corporate wealth per person. Their
weighted aggregate exposure must be nonzero. A simulation built from a household
situation gets zero from both, because it cannot know the change in employer cost
across the UK.

Full fixed-cost conservation requires enough cash pay to absorb the computed
adjustment and an earnings formula that can respond. A zero-pay or binding-floor
case, or a supplied final-pay override, can leave employer cost above its
baseline. At employee incidence `1`, the residual channels remain zero even in
those cases. Other incidence shares allocate their stated fraction of the actual
remaining cost; the model does not renormalize shares or allocate a channel with
zero aggregate exposure. The cost is the simulation's own total, while a dataset
can carry UK totals of consumption and corporate wealth to share it by. If those
totals are larger than the simulation's own, the channels allocate less than
their fraction ([#2896](https://github.com/PolicyEngine/policyengine-uk/issues/2896)).

The example below is a household situation, so both residual channels are zero.
It cannot show their population effects.

Setting `employee_incidence` to zero alone leaves the consumer and capital
parameters at `0.5`. Set **all three parameters to zero** to disable these three
employer-NI incidence channels. This does not disable unrelated labor-supply or
other behavioral responses.

The response amounts enter `household_tax`; those same variables are not added to
`gov_tax`. See the [consumer](https://github.com/PolicyEngine/policyengine-uk/blob/1a67b37d4848afeaf3eb396255dacf2af6780dc2/policyengine_uk/variables/contrib/policyengine/employer_ni/employer_ni_response_consumer_incidence.py)
and [capital](https://github.com/PolicyEngine/policyengine-uk/blob/1a67b37d4848afeaf3eb396255dacf2af6780dc2/policyengine_uk/variables/contrib/policyengine/employer_ni/employer_ni_response_capital_incidence.py)
allocation formulas.

## Secondary Class 1 and Class 1A

All three channels include Class 1A contributions on benefits in kind
(`ni_class_1a`) alongside secondary Class 1. `employer_cost` reads their
`ni_employer` total; `baseline_employer_cost` and `adjusted_employer_cost` include
the actual Class 1A liability from their respective simulations. Statutory
Class 1A rates and benefit definitions stay separate from these incidence
assumptions.

This applies to changes in the employer rate and to benefit valuations, including
the `company_car_tax_rise_2030` scenario. Its default result now includes Class 1A
incidence through wages and any supported residual channels. This extends the
model's adjustable incidence assumption; it does not establish an empirical
pass-through estimate for company car benefits.

For a static comparison, set all three parameters below to zero for the target
years in **both the baseline and the reform**. Apply the tax reform itself only
to the reform simulation.

| Parameter | Static comparison value |
|---|---:|
| `gov.contrib.policyengine.employer_ni.employee_incidence` | 0 |
| `gov.contrib.policyengine.employer_ni.consumer_incidence` | 0 |
| `gov.contrib.policyengine.employer_ni.capital_incidence` | 0 |

This disables these three channels, including their Class 1A response. Other
labor-supply assumptions have separate controls. The all-zero row in the worked
example below applies this recipe.

## Measures and aggregation

Report these quantities separately:

- Gross employer-NI liability or its reform change: `ni_employer`, a person amount.
- Net government balance: `gov_balance = gov_tax - gov_spending`, a household amount.
  A positive reform change improves the modeled balance. Wage changes can affect
  income tax, employee NI and benefits, so this is not a gross employer-NI yield.
- Household incidence here: the change in nominal `household_net_income`, defined
  as `household_market_income + household_benefits - household_tax - pension_contributions`.
  A negative change is a household loss under this measure.

The example sums each output over one person or one household, as appropriate.
Population results require the matching person or household weights. Do not sum
household values repeated on person records as if they were distinct households.
These measures do not by themselves establish a representative budget costing.

## Worked household example

For model year 2026, consider one 40-year-old London employee with £40,000 of
pre-response earnings, no pension contributions and no other supplied income.
Raise the employer rate from 15% to 16%, holding the other parameters fixed. Current
main includes the annual secondary-threshold correction: £5,000 rather than the
old rounded-weekly equivalent of £4,992. Each comparison below applies the same
incidence assumptions to its baseline and reform.

Annual changes in pounds, rounded to two decimal places:

| Input and incidence assumptions | Employer NI | Income tax | Employee NI | Gross pay | Government balance | Household net income |
|---|---:|---:|---:|---:|---:|---:|
| Components; employee 1, consumer/capital 0.5 | +301.72 | −60.34 | −24.14 | −301.72 | +217.24 | −217.24 |
| Components; employee 0, consumer/capital 0.5 | +350.00 | 0.00 | 0.00 | 0.00 | +350.00 | 0.00 |
| Components; all three zero | +350.00 | 0.00 | 0.00 | 0.00 | +350.00 | 0.00 |
| Pay set after construction; employee 1 | +350.00 | 0.00 | 0.00 | 0.00 | +350.00 | 0.00 |

At fixed pay, the extra liability is `0.01 × (40,000 − 5,000) = £350`.
With full wage incidence, the baseline employer cost is £45,250. Solving
`pay + 0.16 × (pay − 5,000) = 45,250` gives pay of approximately £39,698.28.
The income-tax and employee-NI changes partly offset the wage fall. The last three
rows coincide in this example; they do not imply identical population incidence.

Run this snippet from a checkout's supported Python environment:

```python
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

YEAR = 2026
SPAN = "2026-01-01.2026-12-31"
INCIDENCE = "gov.contrib.policyengine.employer_ni."
RATE = "gov.hmrc.national_insurance.class_1.rates.employer"
VARIABLES = [
    "ni_employer",
    "income_tax",
    "ni_employee",
    "employment_income",
    "gov_balance",
    "household_net_income",
]


def result(employee, consumer, capital, direct_pay=False):
    pay_input = "employment_income" if direct_pay else "employment_income_before_lsr"
    situation = {
        "people": {"worker": {"age": {YEAR: 40}, pay_input: {YEAR: 40_000}}},
        "benunits": {"family": {"members": ["worker"]}},
        "households": {"home": {"members": ["worker"], "region": {YEAR: "LONDON"}}},
    }
    assumptions = {
        INCIDENCE + "employee_incidence": {SPAN: employee},
        INCIDENCE + "consumer_incidence": {SPAN: consumer},
        INCIDENCE + "capital_incidence": {SPAN: capital},
    }
    baseline = Simulation(
        situation=situation,
        reform=Reform.from_dict(assumptions, country_id="uk"),
    )
    reform = Simulation(
        situation=situation,
        reform=Reform.from_dict({**assumptions, RATE: {SPAN: 0.16}}, country_id="uk"),
    )
    if direct_pay:
        # UK construction moves situation earnings to the pre-response input.
        # Explicitly supply the final earnings holder after construction.
        baseline.set_input("employment_income", YEAR, [40_000])
        reform.set_input("employment_income", YEAR, [40_000])
    before = {v: float(baseline.calculate(v, YEAR).sum()) for v in VARIABLES}
    after = {v: float(reform.calculate(v, YEAR).sum()) for v in VARIABLES}
    return {
        "baseline": before,
        "reform": after,
        "delta": {v: after[v] - before[v] for v in VARIABLES},
        "residual_channels": {
            v: float(reform.calculate(v, YEAR).sum())
            for v in (
                "employer_ni_response_consumer_incidence",
                "employer_ni_response_capital_incidence",
            )
        },
    }


rows = {
    "Employee 1; consumer/capital 0.5": result(1, 0.5, 0.5),
    "Employee 0; consumer/capital 0.5": result(0, 0.5, 0.5),
    "All three zero": result(0, 0, 0),
    "Pay set after construction; employee 1": result(1, 0.5, 0.5, direct_pay=True),
}
for label, row in rows.items():
    print(label, {v: round(value, 2) for v, value in row["delta"].items()})
```

The residual-channel outputs are retained in `rows` for inspection. No private
microdata, representative population estimate or empirical calibration is used.

## Comparing an official costing

Match the definition and horizon of the specific official figure before comparing
it with a model result. For example, the
[OBR's October 2024 Economic and fiscal outlook](https://obr.uk/efo/economic-and-fiscal-outlook-october-2024/)
reported £25.7 billion of employer-NICs revenue in 2029–30 before indirect economic
effects (overview paragraph 1.7). Its paragraph 2.14 assumed about 60% of the cost
would pass to employees in the short term, with more adjustment later through
prices and nominal wages. These are dated forecast assumptions, not evidence for
the model's defaults. Other official headlines can use different definitions.
