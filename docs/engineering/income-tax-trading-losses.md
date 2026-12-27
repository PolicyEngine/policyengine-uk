# Income Tax trading losses

Supply `trading_loss` as the positive loss made in each tax year. Income Tax
recognises only a value explicitly supplied for that year as a current loss;
an earlier value inherited or uprated by the engine is not a new loss.
A negative current loss counts as zero for Income Tax. Supply opening
balances as non-negative amounts too. A negative opening balance can
incorrectly increase taxable profits.

The existing general-income formula assumes a commercial trade and a claim
against the loss-making year's income under ITA 2007 section 64. It retains
the trading-allowance election, available-income limit and section 24A cap.
It does not choose a previous-year claim or optimise claim ordering.
The available-income limit subtracts the existing ordinary net-pay pension
relief, which is already deducted at Step 1 and cannot also consume a loss
at Step 2. Unused Personal Allowance is measured after employee pension
relief, including where the model restores pension relief to supplied adjusted
net income. Relief at source does not reduce the income that uses the allowance.
This does not establish the ordering of claimed excess employee
contributions or other pension reliefs.

`loss_relief` is the opening unrelieved Income Tax loss stock. The model assumes
an eligible carry-forward claim under sections 83 and 84 for the same
continuing trade, or a trade pool whose eligibility the caller has assessed.
It does not reconstruct unrelated trades or establish their eligibility from
the person's aggregate profit and loss inputs.

The opening stock for a year follows the actual supplied loss history. Each
earlier year consumes only the stock absorbed by that year's trading profits,
after capital allowances and the trading allowance. Only the year's eligible
new loss left after actual general-income relief enters the next balance.
Relief consumption is the amount deducted from income, rather than the tax
saving. An allowance year can leave an older loss unused. A stock may appear
in several zero-profit years without being deducted in any of them.

An explicit `loss_relief` input, including zero, overrides that year's opening
stock and starts a new accounting segment. Use it to reconcile earlier
history or relief obtained outside the model, including other Income Tax or
capital-gains claims. Give it for every person in the simulation or for
none: the engine reads a person left out as zero. A household description
that leaves out someone with an earlier loss is refused with an error, rather
than dropping their loss, whether the balance and the loss are given as inputs
or through an axis. Mixed spellings are refused when a later entry would
overwrite earlier amounts. For example, giving `2025` then `year:2025`
for different people is refused. The reverse order keeps both amounts.
The check also rejects a month, a day or several
years: give both inputs for one whole year at a time. The check reads household
descriptions only: `Simulation.set_input` and datasets hold a value for everyone.

An axis over either variable must give the person's place in the list, from 0,
and can't share a group whose first axis is over a household's or a family's
variable, unless there are as many of those as people. The engine would otherwise set one copy of the person only, another
person's amount, or nothing, without an error.

The model's parameters for the years before 2015 are incomplete. A loss from a
year that it cannot work out is not carried forward, and a warning says so;
supply its balance for 2015 to include it. Profits of such a year still use up
an older balance. For 2005 and earlier the model cannot work out the deductions
from profits either, so it sets the balance against profits before deductions,
with a warning: the balance may then be too low, but no loss is relieved twice.

Do not enter a loss again merely because it remains unused. The stock can
exceed the current deduction: taxable trading profits remain floored at zero,
and brought-forward losses do not reduce other income.

Each year's balance is worked out from the balance of the year before. Only
when that is not yet known does the formula look for the start of the history:
the latest supplied opening balance, or otherwise the first supplied loss. It
then works out each later year once, in order, so the work grows in line with
the number of years. It uses ordinary engine calculation caching and the
existing supplied-input API, without writing inputs or private caches. The pension annual-allowance net-pay
recomputation also recognises only the exact supplied current loss; its other
pension rules are unchanged.

Class 4 National Insurance keeps its independent balance. A loss used against
pay for Income Tax can still remain available against later Class 4 profits.
Both calculations use the same trading allowance election. An opening Income
Tax loss can cover profits in full, so the allowance saves nothing and the
model chooses ordinary expenses. This can change the Class 4 loss carried
forward and later contributions. For example, a £10,000 loss from trade A
followed by £10,000 of A receipts and profit and a £500 loss from B leaves
£500 for Class 4. With £30,000 profit on £33,000 receipts from B next year,
Class 4 profits are £29,500. An allowance election would instead leave
£1,000 in the aggregate Class 4 balance.

Other programmes retain their own loss rules; callers should still supply
later zeros where those programmes read an inherited `trading_loss` value.

These conventions do not implement every historical, early-year, terminal,
foreign-trade, partnership or external-relief election. They do not establish
national impacts, input coverage or population accuracy.

References: [ITA 2007 sections 63–65](https://www.legislation.gov.uk/ukpga/2007/3/part/4/chapter/2),
[sections 83–84](https://www.legislation.gov.uk/ukpga/2007/3/part/4/chapter/2/crossheading/carryforward-trade-loss-relief),
and [section 24A](https://www.legislation.gov.uk/ukpga/2007/3/section/24A).

## A new loss alongside profits

The automatic carry-forward uses aggregate person inputs and does not identify trades. In every year, the caller must establish that each brought-forward loss used by the calculation is deductible from the supplied profits of that same trade, including the required ordering. The aggregate deduction must equal the sum of the permitted same-trade deductions. Supplying a pool does not establish that unrelated losses and profits are compatible.

For example, an old £10,000 loss from trade A in 2025, followed by £8,000 profit from A and a new £4,000 loss from B in 2026, uses £8,000 of A's old stock first. With no other income, ordinary expenses rather than the trading allowance, no pensions, capital allowances or external relief, and eligible current-year claims, current general-income relief is £0. The 2027 opening inventory is £2,000 from A plus £4,000 from B, or £6,000. This balance does not authorise relief against arbitrary later profits: compatibility must be assessed again each year.

If instead both the old and new losses belong to A while the £8,000 profit belongs to B, section 83 cannot deduct A's old stock from B's profit. Under the retained current-year section 64 convention, £4,000 of the current loss can be used, leaving £4,000 net income before personal allowances and £10,000 old stock unrelieved. If A never earns enough future profits, the part of its old loss exceeding those profits remains unrelieved under sections 83–84, while the automatic aggregate calculation has already used part of A's old stock against B's profit. These identical aggregate inputs do not identify that association, so this case is outside automatic reconstruction. Keep per-trade records externally and supply reconciled annual inputs and balances, or exclude the situation from the automatic calculation. An explicit `loss_relief: 0` resets the accounting segment; it does not suspend an old loss in a hidden ledger. Excluded stock must be explicitly reseeded when appropriate later, accounting for relief already obtained.

## Projected dataset inputs

`extend_single_year_dataset` turns one observed year into every year to 2032. A projected year stands for the observed one: the same people have losses, grown with `self_employment_income`, and each projected loss is relieved against that year's general income. Those copies are not further losses of one trade, so the projection stores `loss_relief` for every projected year too, at the opening balance observed, or zero where the data hold none. The unused part of a projected loss is therefore not carried forward. Projected data had no carry-forward before this rule either. The limit on relief against general income applies to projected people as to any others: with £2,000 of pay, a £1,000 net pay pension contribution and a £10,000 loss, the relief for the observed year is £1,000.

A dataset that holds several years of its own is different: each year's `trading_loss` is that year's loss, and what general income cannot use is carried to the next year. Don't forward-fill a one-off loss in such data. Copying `loss_relief` likewise supplies a new opening balance each year.

After 2032 the engine only inherits the last stored `trading_loss`, so Income Tax counts no new loss. The balance for 2033 holds what was left unused in 2032.
