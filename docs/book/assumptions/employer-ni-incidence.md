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

Employer cost includes cash pay, statutory pay, employer pension contributions,
secondary Class 1 and Class 1A. It excludes the tax valuation of the benefits
themselves. Class 1A does not depend on cash pay, so the solver subtracts the
reform Class 1A liability from the baseline total cost, then solves the existing
piecewise Class 1 cost equation. The cash-pay floor prevents negative pay.
The simulation's own reform changes no pay without a baseline, at employee
incidence zero, when the person's own Class 1 liability and schedule and their
Class 1A are unchanged, or when prior cash pay is zero. A positive earner below a
Class 1 threshold can still bear a Class 1A change, including an earner within the
under-21 zero-rate band and one under 16, on whom an employer pays no secondary
Class 1.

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
what the baseline's employer National Insurance and salary sacrifice cap would
make those earnings cost. That is the baseline simulation's own employer cost
where the reform changes none of the three. With a labour supply response, it
differs from it by the response and the employer National Insurance on it.

Where the baseline is itself a reform of employer National Insurance, its pay has
already responded. The simulation's pay starts from there: the formula adds the
baseline's own response to the simulation's, and the solver holds the baseline's
cost after that response. A reform that leaves a person's charges as the baseline
has them leaves their pay where the baseline has it, too. The same goes for a
baseline whose pay responded because it was given other inputs after it was built,
such as a company car added with `set_input`.

The baseline's response to employer National Insurance is carried as an amount in
pounds, worked out at the baseline's own pay. This has three consequences:

- Where the two simulations are given different earnings, the amount is not worked
  out again at the simulation's. A fall takes no more than all of the simulation's
  pay, and a person with no pay in the simulation gets no response. The baseline
  cost also takes the baseline's salary sacrifice haircut at the baseline's
  earnings, whether or not the baseline is a reform. So give both simulations the
  same earnings where you can.
- A labour supply response of the baseline's own is not carried into the
  simulation's pay or cost, but it changes the pay at which the amount is worked
  out. If it cuts pay by £2,000, all above the threshold, and the baseline raises
  the employer rate from 15% to 16%, the amount changes by £17.24.
- The solver holds the baseline's cost even where the baseline's pay reached zero
  before it had absorbed the whole charge. Take £500 of pay, a baseline that adds
  £750 of Class 1A and a reform that removes it. Pay goes from £500 to £0 in the
  baseline, which costs the employer £250 more than current law. The reform then
  gives £750 of pay, not £500.

Where final `employment_income` is supplied to the baseline simulation,
`baseline_employer_cost` is that simulation's own `employer_cost`. The wage
formula still works from pay before responses. It has no effect on the pay of a
simulation whose final pay is supplied.

`employment_income` adds this adjustment to `employment_income_before_lsr` and
other earnings components. An input actually stored in the final
`employment_income` holder overrides its formula. The UK `Simulation` constructor
moves situation inputs named `employment_income` to `employment_income_before_lsr`.
Consequently, putting that field in a constructor situation can still allow the
wage response. The example below demonstrates an override with `set_input` after
construction and before calculation. Dataset and other input routes should be
checked for which earnings holder they populate.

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

Each compares the simulation with its baseline only. Where the baseline is itself a
reform of employer National Insurance with employee incidence below one, its own
price and capital responses are left out of the simulation
([#3266](https://github.com/PolicyEngine/policyengine-uk/issues/3266)).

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
RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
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
