## [3.35.35] - 2027-01-01

### Fixed

- In Northern Ireland, a lone parent whose youngest child was five or six can now qualify for Income Support through 2016–17. From 2017–18 the youngest child must be under five to qualify on this ground.


## [3.35.34] - 2027-01-01

### Fixed

- Working-age couples who qualify for the severe disability premium through benefits suspended during a hospital stay can now receive the one-bedroom Housing Benefit rent limit when sharing accommodation. Claims under the pension-age regulations keep the rate they had.
- Scottish council tax calculations now use published Band D charges from 2022-23. Stored bills and reported reductions follow the charges in each year's council when both are available, including after a move or a change of band.


## [3.35.33] - 2027-01-01

### Fixed

- README setup no longer tells readers to run a `policyengine-uk` command, which the package does not have.
- Universal Credit estimates from the amount of a disability award how much of the year each disabled child addition covers, and can count both rates in one year.
- The model places assessed contribution-based Jobseeker’s Allowance in whole weeks only where the entries allow it. Otherwise it keeps the present carer benefit amount. Jobseeker’s Allowance cannot share weeks with Maternity Allowance.

  An entered number of payable weeks within the award can change Carer Support Payment as well as its weekly supplements. The model keeps the annual comparison if no start fits that count.

  Scottish carers who enter Carer Support Payment in 2023–24 or 2024–25 no longer receive calculated Carer’s Allowance for the same weeks. Where they also enter earlier Carer’s Allowance entitlement, only weeks beyond a combined 52 weeks are deducted.

  Carer’s Allowance Supplement now counts both parts of a 2023–24 transfer. The model estimates one qualifying payment for an unbroken award of exactly 26 full weeks. Beside assessed Jobseeker’s Allowance it uses the number of weeks that the two share.
- Share each non-dependant deduction between joint occupiers and between Pension Credit housing costs and Support for Mortgage Interest for each interest-rate period. Explain how to enter an employer-provided college course.
- Pension-age Housing Benefit now limits the earnings disregard using pay after reported payroll tax in Northern Ireland and when the worker also has self-employment income across the UK.


## [3.35.32] - 2027-01-01

### Fixed

- PIP and Adult Disability Payment now use a person's own points or earlier award when someone else in the home supplies an award category. Vehicle duty no longer counts older points after an entered end of the Scottish award.
- Housing Benefit now applies the social-sector spare-room reduction to assessed work-related ESA awards at age 25 and over and when main phase is confirmed, unless the family has a child, or the other partner has an award without such weeks or limited capability for work-related activity.
- Gave Gift Aid donors the 2015-16 dividend credit on dividends that lose the personal allowance because of the gift, so they pay less tax.
  Accounted for the dividend credit when assessing Housing Benefit for pensioners with reported payroll tax.
  Read income tax parameters at the start of years that begin outside January.
- Apply the Income Support pensioner premium to mixed-age couples without stacking ordinary or enhanced disability premiums. Count eligible couples’ Working Tax Credit alongside the pensioner premium. In Great Britain, count relevant payments even when the Incapacity Benefit term is unknown and use only the younger adult’s disability for the couple’s disability earnings disregard. Retain the previous Northern Ireland calculation for couples with uncounted payments.


## [3.35.31] - 2027-01-01

### Fixed

- With `placement_public_funding_status` entered, Child Benefit counts a foster child for whom the authority pays nothing and leaves out a child placed for adoption whom the authority pays for as a looked-after child.
- Universal Credit now matches a child's claim history to a responsible adult who isn't in hospital for more than 52 weeks when the parents count in different claims.
- Scottish non-exempt homes where every adult explicitly reports no council tax liability lose the 2022 and 2026 band payments. In a qualifying band they keep the 2022 Cost of Living Award if any family reports specified or temporary accommodation, including a refuge, for 2022-23 or the year before, or if the entries for the year before show a liable resident, an owner in bands A to D, a council tax bill, Council Tax Reduction or an exempt home.
- Count couple, marriage and claimant entries in every full year they cover so that couples with a large age gap receive the joint Universal Credit allowance, and the Marriage Allowance follows the entry. Check multi-year single entries for conflicting partners one year at a time.


## [3.35.30] - 2027-01-01

### Fixed

- Universal Credit now counts eligible directly owned land after deducting sale costs and secured borrowing.
- Universal Credit now respects an established carer nomination or a reform's pregnancy formula when deciding whether an earlier pregnancy still exempts a claimant from the minimum income floor.
- Corrected Scottish Young Carer Grant application dates, including birthdays and anniversaries before 16 November 2025. Partners caring for different people can gain a second grant when both apply before another carer. Partners sharing a recipient can reapply on their own anniversary but must wait until the day after the other partner’s anniversary.
- When a couple's carer award stops in hospital, Housing Benefit and Council Tax Reduction match resident carers once across the home, excluding everyone whose award stopped and putting a partner with a stated carer before a child. Unless it is entered who has a carer, Housing Benefit then also excludes stated UC carer element recipients before that element counts.


## [3.35.29] - 2027-01-01

### Fixed

- An award of Child Tax Credit or Working Tax Credit in a qualifying young person's own right now excludes them from the parent's tax credit award.
  In the year they turn 16, the model keeps the parent's annual award if an entered birth date or age and months since the last birthday place the birthday after 6 April. Age alone is measured on 6 October.
  Working Tax Credit that a pupil or trainee of 16 to 19 reports in their own right no longer creates an award for the parents. It counts for the Cost of Living Payments.
- Universal Credit debt deductions now reflect household edits made before labour supply responses. Editing one household preserves the current-law pay and health element of other households in the scenario.
- Means-tested benefits now keep the Carer's Allowance and Carer Support Payment people actually receive when calculating how much income tax their earnings cause.
- Working-age Housing Benefit in Great Britain now disregards qualifying permitted-work earnings for people receiving incapacity or limited capability for work credits, contributory ESA, Incapacity Benefit or Severe Disablement Allowance.
  The spare-bedroom reduction now applies to couples as well as single claimants when a larger permitted-work disregard resolves the earnings shortfall and the applicable amount is complete. From 2017–18, the model treats claims shown by credits alone, or by contributory ESA within its main rate, as new claims, unless a support component may be missing or the claimant is under 25. The award never exceeds the reduced rent where a permitted-work disregard was calculated.
- Universal Credit now counts childcare up to the assessment period before 1 September following a child's 16th birthday. Younger siblings still count towards the childcare maximum under the two-child limit. The model reassesses child amounts, work allowances, student eligibility and the benefit cap, including Northern Ireland's cap payment. It uses the relevant months for student income and the 2021 income floor. Changes to Universal Credit can also affect Council Tax Reduction in Scotland, Wales, Merton, Kingston, Newham, Westminster and Oxford.

  The model applies the June 2023 childcare increase before flooring each month's award. A family whose award September leaves alone keeps the April student calendar. In Northern Ireland in 2021–22, a parent earning £27,000 with a 16-year-old pupil and £20,000 in childcare costs loses the £200 Energy Payment because Universal Credit ends in August, before the December qualifying week.

  From 2022–23, Scotland's working-age Council Tax Reduction reassesses the child premium even for families without Universal Credit. Families receiving Child Tax Credit or Working Tax Credit keep the annual calculation because the model lacks monthly tax credit amounts.

  These September adjustments apply to households entered as situations. Simulations built from data retain the whole-year calculation because survey birthdays are generally unknown.


## [3.35.28] - 2027-01-01

### Fixed

- From 2015–16, an optional grant date selects the SDLT rent bands in force when the lease was granted. Purchases keep the bands of the year.
- Scottish carer additions now use entered Maternity Allowance weeks where the payment amounts identify payable weeks. Carer awards account for unavoidable overlap with a part-year war widow’s pension, and Northern Ireland Income Support counts Maternity Allowance in its paid weeks.
- Universal Credit in all four nations now deducts reported payroll tax as entered, and no longer replaces it with an estimate where somebody also has casual work. Tax on trade profits remains separate.
- Welsh working-age Council Tax Reduction assumes that tax restored by a Gift Aid shortfall on counted miscellaneous non-earnings was paid. For an adult with £12,000 in royalties, £400 in Gift Aid and £2,400 in council tax in 2026–27, the reduction rises from £1,059.24 to £1,079.24.
- Fixed Working Tax Credit childcare continuing for an extra year when a child has Adult Disability Payment, or scores for both PIP components, and a general disability flag but no qualifying award or blindness certificate.
- Correct the 2015–16 Class 4 maximum when a contracted-out employee's or director's contribution after rebate rounds to zero in the earnings period, if the employee contribution and Class 2 are both entered as nil.


## [3.35.27] - 2027-01-01

### Fixed

- Household calculations no longer repeat property purchases in later years. Enter each main home, additional home or non-residential purchase for every year in which the household buys. Survey projections continue to include buyers in later years.
- Keep the Universal Credit health element at an underlying rate of zero when a change without a new formula and a second call of the rebalancing reform follow the first.
- Count Child Benefit towards the Universal Credit and Housing Benefit caps when a claimant elects to stop payments.


## [3.35.26] - 2027-01-01

### Fixed

- Working-age couples in Scotland and Wales can keep the single severe disability premium in Council Tax Reduction when a hospital stay of more than 28 days prevents payment of a qualifying disability benefit.
- Count qualifying UK furnished holiday let profits towards student loan repayments on tax returns through 2024-25 before testing other unearned income against the £2,000 limit.


## [3.35.25] - 2027-01-01

### Fixed

- Apply the proposed pensioner personal allowance to notional tax on self-employed earnings for Carer's Allowance.
- In the ESA permitted-work and Carer's Allowance earnings tests, a fraction of a penny a week is disregarded. Use the prescribed monthly limits for employees and annual thresholds for directors in the ESA test, count entered contracted-out bands and calculate the contribution on statutory pay consistently for mixed-age couples.
- Keep reported Working Tax Credit in 2023–24 and 2024–25 without evidence of a Universal Credit claim, for families that work the hours it needs or also report Child Tax Credit, unless an earlier claim ended the award. An affirmative `would_claim_uc` entry represents a claim made, which can end Working Tax Credit even if Universal Credit pays nothing unless all claimants have reached Pension Credit qualifying age. Count closure claims, recorded migration claims and household reports of payments to the claimant or partner. Prevent old Working or Child Tax Credit reports from reviving awards ended by earlier claims, including qualifying claims before 2022. A claim before 2022 by a full-time student who did not meet the education condition of Universal Credit leaves the award alone.
  Capital above the Universal Credit limit does not keep either tax credit award alive after a qualifying claim.
  In every year, a positive Universal Credit payment reported for a claimant or partner in a household simulation counts as a claim for that year. Enter continuing claims each year. Apply the pension-age exception to payments too, and use later age evidence to identify claimants and their ages when the earlier claim lacks it. A choice set after entering the household replaces an omitted choice.
- Assess student parents separately when their child's award depends on parental income. Otherwise, qualifying partners each pay half their own capped contribution even when their assessments differ, as the Student Loans Company's guidance does (Student Support Regulations 2011, Schedule 4 paragraphs 9 and 10; Assessing financial entitlement 2025/26, section 5.5.3). Exclude eligible students from dependent children for Parents' Learning Allowance and apply the contribution once across grants for dependants and Travel Grant in England.


## [3.35.24] - 2027-01-01

### Fixed

- Student grants in England now exclude looked-after children by default. In a grandparents’ family, the model measures the 15-year gap from the eldest student parent. An explicit yes for a child closer in age counts for eligibility but still excludes the child’s income. Enter dependency for everyone, as omitted answers read as no. From 2019, Childcare Grant requires an actual Universal Credit award with childcare costs to trigger exclusion, and the model estimates dependants’ income when neither an assessment nor `childcare_grant_household_income` is supplied.
- Housing Benefit now charges the adult meal rate to the claimant at any age (the member named as claimant, or else the entered head, or else the elder), recognises fractional ages as known birthdays and uses the 6 April midpoint for other undated members aged 16 or 17 when exactly one claimant is named or the ranked claimant is under 16.


## [3.35.23] - 2027-01-01

### Fixed

- One amount entered for a year as a single twelve-month period now gives the same Marriage Allowance, income tax and critical-worker childcare support as the same amount entered for the year; twelve separate monthly entries are unchanged. The Marriage Allowance rate test for savers now accounts for recorded fractions of a penny in income and deductions. Editing pay updates childcare pennies only for people whose pay changed. A comparison that covers only some of the households reads each person's own pennies.
- Count Child Tax Credit and parent-dependent Working Tax Credit from birth where the birthday is entered, which can end linked support such as a Cost of Living Payment. Keep the 6 April start for every family in a home where somebody enters a credit element, maximum or calculated child-limit result. Retain the previous childcare charge and limit for weekly increases below £10.


## [3.35.22] - 2027-01-01

### Fixed

- Household income now includes basic-rate personal pension relief missed by the income-tax deduction, with entered allowances respected. For 2015–16 dividends covered by the dividend tax credit, it still gives only half the relief.


## [3.35.21] - 2027-01-01

### Fixed

- In Northern Ireland, a tenant who doesn't claim Universal Credit no longer uses up the shared social rent when the model checks the claims against the bill. Where a family enters a share of that rent without naming a tenant, the model works out the number of tenants from the shares and the entered liabilities if only one number fits, and otherwise calculates as before. Clarified how Universal Credit take-up applies to reported legacy awards.
- From 2026–27, tax qualifying carried interest as trading income even when unrelated capital losses reduce total gains.


## [3.35.20] - 2027-01-01

### Fixed

- Fixed shared calculations so reusing a replacement input array before the tax is worked out no longer changes it.
- Corrected UK spending and corporate wealth totals for datasets that store household weights only in the first year. The earlier fix in #2693 missed these datasets when annual population growth differed from the index Core uses to carry weights forward.


## [3.35.19] - 2026-12-31

### Fixed

- Correct Cold Weather Payment for Universal Credit claimants waiting for a health element in Great Britain in 2015–16 and 2016–17.


## [3.35.18] - 2026-12-31

### Changed

- Pull requests now fail a test when a 2026 current-law run of thirteen described households makes any kind of temporary recalculation branch more often than its recorded limit.


## [3.35.17] - 2026-12-31

### Changed

- Build each simulation once in the slowest test, which compares the itemised capital lists with those before them, and cover the projected year with its reform too.


## [3.35.16] - 2026-12-31

### Changed

- Marriage Allowance elections now weigh their three cases in one income tax calculation instead of three, which makes simulations faster. A branch holding some households takes their values when it first reads them, which lowers simulations' peak memory. Results under current law and under the package's own reforms don't change.


## [3.35.15] - 2026-12-31

### Changed

- Reduced the work needed to compare Gift Aid charges when households choose between allowances.

### Fixed

- Capital gains tax now gives each person their own rate when a reform enters a rate as a number of its own type that holds a rate for each person and claims to be an ordinary number. Such a reform could give a person someone else's rate before.


## [3.35.14] - 2026-12-31

### Fixed

- Publish the package to PyPI again. Versions 3.35.7 to 3.35.13 were numbered but not published, because two tests need files that the installed package does not contain. This version holds all their changes.


## [3.35.13] - 2026-12-31

### Fixed

- Publish the package to PyPI again. Versions 3.35.7 to 3.35.11 were numbered but not published, because a test looked for a documentation page that the installed package does not contain. This version holds all their changes.


## [3.35.12] - 2026-12-31

### Fixed

- Preserve source pennies and fractional gross Gift Aid when testing whether a low earner's pension payment includes higher-rate relief.
- Count the State Pension deferral increase in the pension that reduces Carer's Allowance (without the part that belongs to an additional State Pension) and Carer Support Payment.
- Use the £8.97 student contribution step in 2015/16 and 2016/17, cap the Travel Grant reduction at £6,210 before division and share the contribution only between partners who both qualify for support on shared household income.


## [3.35.11] - 2026-12-31

### Fixed

- Households can identify qualifying meals, accommodation and admissions for temporary VAT rates and confirm domestic heating oil, bottled gas or solid fuel bills. The model removes these purchases from estimated spending and charges VAT directly, accounting for the household's standard-rated share.

  Include heating bills in housing spending. With the default share and other unnamed spending, a standalone bill gets no separate charge and the model can retain the original estimate. With an entered share other than 0.5, date reforms use the same remaining standard-rated spending as the baseline.
- Housing Benefit, Pension Credit housing costs and applicable Council Tax Reduction schemes can now exempt another adult from deductions for the weeks after their linked hospital stays exceed 52 inpatient weeks. Gaps of up to 28 days link stays but do not count as inpatient days. The model applies one answer to the whole year. Enter the exemption only when the deductions due for the other weeks come to less than half of what the model would take for the year; with the same deduction every week, that means more than half the benefit weeks are exempt.

  This covers national Council Tax Reduction schemes and the working-age schemes in Kingston upon Thames, Merton, Newham and Oxford. Oxford requires substantial stays on both sides of each gap. The linked-stay entry leaves ordinary bedrooms and Universal Credit unchanged. Pension Credit also recognises a single unbroken hospital stay of more than 52 weeks.
- When a reform puts the upper limit of the 2022–23 or 2023–24 full-year category A director schedule below its primary threshold, National Insurance now charges each rate on its own band.
- When one family in a shared home enters its savings with a Lifetime ISA in them, at the amount it would pay out, the ISA no longer lowers the savings that Universal Credit counts for the other families. That family's own cash ISAs and stocks and shares ISAs no longer count for the others, either. In Housing Benefit, a total that is entered from a month after January no longer counts as that year's.
- Apply reforms of UK basic, higher and additional income tax rates to taxable savings in 2015–16 and 2016–17 across all four nations. A reform that adds a fourth UK band below £10 million leaves the savings rates alone. A reform that sets a savings rate itself keeps that rate, unless it sets the enacted 20%, 40% or 45%, which looks like an unchanged rate.
- Fixed pension-age Housing Benefit across Great Britain and Northern Ireland so estimated tax on retained income preserves full-income allowances when disregarding part of a private pension, including for working couples with Marriage Allowance.
- In 2015–16 the Class 4 maximum counts calculated primary NI even when a contracted-out rebate absorbs it all. A negative calculated contribution no longer creates employer credit outside a scheme.
- Scotland's ordinary working-age Council Tax Reduction and separate reduction for bands E to H now exclude households where every liable applicant is a full-time student, unless an exception applies. Excluded students can still receive a second adult rebate.

  Before April 2022, a qualifying child placement can protect a student couple's claim. A disregarded student lodger no longer bars the rebate. The full rebate requires that everybody who lives there, apart from the second adults on a qualifying benefit, is a student within the exclusion. Partial rebates use council tax before discount and cannot exceed the discounted bill.
- Apply the 2021–22 Universal Credit increase to the same six periods for entered and calculated allowances. For families with student income, vary percentage deductions and caps with each period's allowance while keeping agreed cash instalments fixed.


## [3.35.10] - 2026-12-30

### Fixed

- Count each independent income-related ESA support group award for Scotland’s Winter Heating Payment. Respect the payee’s entered award status and distinguish a current family award from a partner’s ended award by the amount.
- Scottish Best Start Grants now count only children the family is responsible for, including looked-after children with qualifying arrangements. For saved Scottish claims in 2018–19, the model counts whole £500 grants before applying reforms, caps them at one per baby born or expected and excludes the covered delivery from Best Start, including marked multiples born up to 140 days apart. Council Tax Reduction now disregards Sure Start in its general income calculation.


## [3.35.9] - 2026-12-30

### Fixed

- An entry of `is_couple` or `relation_type` for several years at once no longer stops the calculation, as it did since 3.35.2.


## [3.35.8] - 2026-12-30

### Fixed

- A council tax bill that the model works out for a year after 2026-27 now grows with the forecast, as stored bills do to 2032-33. It stayed at the 2026-27 amount.
  A Northern Ireland home without a district now shows a Band D charge of £0 instead of Maidstone's charge.
- A late RPI change can extend private pension uprating without adding another year's growth to unrelated earnings.
- Vehicle excise duty now checks the driver's own mobility history, including an entered end to an award, and uses ordinary rates for qualifying used imports.
- When people enter the overseas part of their property income, a loss in either property business no longer reduces the taxable profit of the other.
- People can enter the weeks of Attendance Allowance payable this year so that another award in different weeks does not cancel the whole year's allowance.
  Annual receipt tests count an entered award only when it covers more than 26 weeks.


## [3.35.7] - 2026-12-30

### Changed

- The Aggregate impact workflow now measures each of its two parts in shares on parallel jobs, six for the counted-once check and five for the standard reforms, joins the shares with the measurement tool's `join` command, and starts no run for a pull request that changes only tests.

### Fixed

- Stop maternity pay, paternity pay, Maternity Allowance or a Sure Start Maternity Grant entered for one year of a household from being paid again in every later year. The weeks entered for the pay and the allowance stop with them.
- Assessed contribution-based Jobseeker's Allowance now pays for each year covered by an entry for payable weeks. Projecting a single year no longer repeats those weeks in later years.
- Homes in Scotland and Wales with the disabled band reduction now get the £150 council tax rebate of 2022-23 and the £100 energy payment of 2026-27 if the band they pay is A to D, and in Wales in 2026-27 whatever their band.
- Children on Disability Living Allowance or Personal Independence Payment can qualify for Universal Credit's lower disabled child addition and the disabled child terms of Tax-Free Childcare, and adults on a qualifying disability benefit can qualify for the legacy disability premium, the higher English maintenance loan schedule for students entitled to benefits and, subject to hours and earnings conditions, Housing Benefit's additional earnings disregard.
  Council Tax Reduction respects reforms that replace the disability premium formula.
  A couple keeps a qualifying worker's additional earnings disregard whichever partner claims. Housing Benefit also recognises confirmed main-phase ESA without support for the work-related activity component before April 2017.
- Under the proposed Scottish council tax bands for high-value homes, a home worth exactly £1 million or £2 million now stays in its band in every projected year.
  The High Value Council Tax Surcharge no longer falls to nil for a home because another household in the same calculation enters a home value for a later year.
- An empty benefit unit has a weight of zero and no longer makes benefit awards and deductions undefined.
- Where rent includes meals, Housing Benefit now takes off the lower amount for a child until the first Monday in September after their sixteenth birthday, if the birthday is entered. The amounts for 2018-19 are in, too.
- England's maintenance loan now recognises parents beside an older sibling, a young step-parent in another family and students entered by loan eligibility alone. Where the ages leave open who the parents are, a parental income entered as zero now counts if the student is also entered as living with their parents. A parental income entered for one student no longer removes the parents' income of another student in the same home.
- A 2015–16 calculation of many households with different kinds of income no longer works out Income Tax again for each set of entries. 150 such households took about 25 minutes.


## [3.35.6] - 2026-12-30

### Fixed

- Council Tax Reduction and Housing Benefit for a couple with one partner in hospital no longer depend on which partner is entered first. A carer who lives with them counts for the partner whose carer's benefit didn't stop, if the scheme lists the carer's own benefit for that year.
- In England, and in Wales before April 2026, a home where every adult is severely mentally impaired and entered as not liable for the council tax is no longer exempt. The owner owes the bill with the 50% discount.
- Housing Benefit now shares out only the savings in a home that no other family has entered as its own, and adds property to a savings entry instead of setting it aside.
- In Oxford's working-age scheme, no deduction is made from Council Tax Reduction for another adult who is disregarded for the council tax discount. In Merton, Adult Disability Payment ends the deductions from 2023-24, no longer from 2022-23.


## [3.35.5] - 2026-12-30

### Fixed

- Income Support now counts Maternity Allowance and statutory maternity and paternity pay by the weeks in which they are paid, and part of the mortgage interest loan stays above the income limit.


## [3.35.4] - 2026-12-30

### Changed

- In ordinary cases, capital gains tax works its rate bands and annual exemption out for people with gains and one person without, instead of everybody. Calculations on survey data get faster. No amount changes.
- Measure the aggregate impact report on two machines, so that it finishes within its time limit, and skip it on draft pull requests until they are marked ready.

### Fixed

- A formula that takes another route once an input is supplied now decides household by household, so one household's disability benefit category, adjusted net income, income subtotal, bus trips, Marriage Allowance, ESA decision or childcare entry no longer changes another's results.
- An input that a situation gives to one household no longer replaces other households' calculated or carried-forward values with the default.
- Tax credits now count a young person who has left education up to 31 August after the 16th birthday (30 August if the birthday is on the 31st), and childcare costs up to the first week of September after the 15th, or the 16th for a disabled child.
- Two inputs now say from which term a family qualifies for a two-year-old childcare place, and that a child already had the place. A place once taken up goes on until the free hours for three-year-olds begin, unless an annual childcare share or amount is entered too.
- Under the reform that raises the personal allowance of pensioners, a supplied total of allowances now counts for the Pension Tax Allowance too. Other reliefs that are entered by name come out of the total first, and it counts if what is left is at least the ordinary personal allowance.
- The High Value Council Tax Surcharge now compares a home with its limits rightly where a reform sets a house price index of zero, and where a value lies within a fraction of a penny of a limit.
- Somebody whom a situation lists in no home or family no longer gets the amounts of a home or family that it lists without people.


## [3.35.3] - 2026-12-30

### Fixed

- Council Tax Reduction for 2025-26 in Merton and Kingston upon Thames now takes that year's deductions and income bands for another adult in the home, no longer those of 2026-27.
- The documentation now says how Pension Credit treats another adult in the home where the Housing Benefit deductions leave no Housing Benefit.
- The employer's National Insurance for a company director who turns 21, or an apprentice director who turns 25, during 2022-23 now adds up the pay before and after the birthday, as HMRC's booklet does.


## [3.35.2] - 2026-12-30

### Fixed

- Tax 2015-16 dividends under that year's rules: a one-ninth tax credit, rates of 10%, 32.5% and 37.5%, an upper rate that starts at £31,785 and no dividend allowance.
  In 2015-16, apply the higher personal allowance for people born before 6 April 1938 and taper it using income including the dividend credit.
  Use 2015-16 adjusted income including the dividend credit for the High Income Child Benefit Charge and payment after an opt-out.
- Scottish taxpayers' pay, property income and pension annual allowance charge now use the UK income tax bands in 2015-16 and 2016-17, before Scotland set its own.
  Without an annual allowance charge in the family, no taxpayer's tax can rise, and it falls by at most £57 in 2015-16 or £100 in 2016-17 for each. With a charge, the UK limits can change whether relief at source extends the basic rate band. In 2016-17, with £20,000 of personal and £40,000 of employer contributions, £43,000 of pay loses the extension and tax rises by £3,900. On £40,000 of pay plus £15,000 of interest, higher-rate interest qualifies for the extension and tax falls by £1,600. A couple's Marriage Allowance election follows the lower total. Where it changes, one spouse gains or loses the reduction (£212 in 2015-16, £220 in 2016-17) on top of the other changes.
- Before April 2018, a two-year-old in England whose family gets Universal Credit now qualifies for free childcare whatever the family earns. The model gave them no place on that ground.
- A household can now say that it lives in specified accommodation, such as a hostel with care (`in_specified_accommodation`, together with `in_specified_or_temporary_accommodation`). Its Housing Benefit then no longer counts towards the benefit cap.
- Housing Benefit now includes the ESA support component for either partner, adds the claimant's enhanced disability premium once, and excludes the ordinary disability premium when the claimant has limited capability for work.
- From 2023-24, a foster parent with a child in placement needs no minimum earnings for the working-parent hours of their own children.
- Universal Credit now leaves the minimum income floor out for five months of 2021-22, keeps earnings that are entered, and rounds each month to whole pence.
- The Young Carer Grant now uses an entered birthday to check eligibility throughout the tax year and accepts the date of the last successful application.
- A protected claimant keeps the higher Universal Credit health element in years after 2032-33, too. It fell to the new claimants amount there. A new claimant status entered for one year holds for later years, and the warning about a reform of the old amount names the years after 2032-33.
- People can now enter the yearly increase for a late State Pension claim that is already in their pension, so that it is not counted twice.
- Oxford council tax support for people on Universal Credit now counts Scottish Carer Supplement and Carer Additional Person Payment in the weeks they cover, and no longer over the whole year.
- Carer's Allowance Supplement now counts equal amounts together where a pension covers 17 weeks, uses the qualifying weeks of each year to 2026-27, and recognises a part-year award of up to 26p a week.
- The model now warns when a benefit unit is entered as single but still has a claimant and a partner, and says that two single adults each need a benefit unit of their own.
- In hand-entered Northern Ireland households for 2015–17, families claiming all entitlements can receive tax credits without reporting an award if they have no Universal Credit claim.
- Council Tax Reduction in Kingston upon Thames now keeps the family premium on a claim from before May 2016, if `council_tax_reduction_family_premium_protected` is set. In 2016-17 the premium is £17.45 a week, not £17.60.
- In Newham the shares of a council tax bill now follow who is liable for it. A full-time student beside somebody who is not one is not liable and gets no reduction. Outside Westminster, a disregarded apprentice who is entered as one no longer brings a non-dependant deduction.
- The High Income Child Benefit Charge now counts a recipient aged 16 or over who reports an award and can recognise a partner in a grandparent's home. Only roles entered for that family and year override these entries.
- The grants for students with dependants now follow the rules of the years before August 2019, and an entered couple keeps a partner who is at least 15 years older beside a grown-up child. Childcare Grant has the weekly maximum of each year from 2015-16 to 2024-25.
  Removed the unused Adult Dependants' Grant taper parameters. Care leavers use the same reduction and contribution rules as other students.
- Universal Credit has an input for renters under 35 who may have the one-bedroom rate for another reason than disability or fostering, such as care leavers under 25 or former hostel residents.
- Scottish Council Tax Reduction now limits the child element separately in months with and without the benefit cap, and an entered welfare total beside student income is capped in each month.


## [3.35.1] - 2026-12-30

### Fixed

- An ordinary withdrawal from a Lifetime ISA in 2017-18, its first year, now removes that year's bonus and carries no charge. The model paid the bonus and took a 25% charge.
- Student loan deductions now add pay and statutory pay in whole pence. The tax return test respects restrictions on who receives income under a reform.
- A lease that continues after its term can now be entered with the value already charged under it, so that the tax of the added year follows. The £175,000 band for home leases in 2008 and 2009 is in the parameters.


## [3.35.0] - 2026-12-30

### Added

- Pull request checks refuse a new replacement of a policyengine-core method or function, and the 8 variables that replaced core's constructor to keep fifteen digits declare `dtype` instead. The package requires policyengine-core 3.63.0 or later, the first release that reads that declaration.

### Fixed

- Travel Grant now falls by whole pounds, £1 for each complete step of income above the limit, and no longer by part of a pound.


## [3.34.1] - 2026-12-29

### Changed

- `Microsimulation` now takes its survey weights from policyengine-core's `Microsimulation`. Results for a whole year keep their values and weights, except where a person or family had a weight of its own. These change:
  - A result for one month carries the household's weight for the whole year, and `get_weights` for a month gives that weight. Both were a twelfth of it, so a month's weighted total was a twelfth of what it should be, and is now 12 times larger. Remove any factor of 12 that made up for this. Only `calculate_divide` for a month already carried the whole weight.
  - `calculate_add` gives weighted results again. Over several years, such as `"year:2025:2"`, it raises an error unless it is given `use_weights=False`, because the weights differ between the years. A run of months that goes into a new year, such as `"month:2025-04:12"`, raises no error: every month has the weight of the year that the first month is in.
  - People and families have their household's weight. A `person_weight` or `benunit_weight` that a dataset, a situation or a reform supplies no longer weights results, and a family whose members live in two households has its first member's household's weight.
  - A formula that calls `calculate`, `calculate_divide` or `calculate_output` on a branch, on `simulation.baseline` or on another `Microsimulation` gets a plain array, as it does when it reads its own simulation. Such a result carried weights, so a reform formula that adds one up now gets a total without weights, unless it passes `use_weights=True` to `calculate` or `calculate_divide`.
  - `calculate_dataframe` on a formula's own simulation gives the names of a text variable such as `region`, not its codes, as it does everywhere else.
  - `calculate`, `calculate_add` and `calculate_divide` accept `use_weights=False`, which gives a plain array. `calculate_add` and `calculate_divide` also accept `map_to`, which is now their third argument by position, in place of `decode_enums`.
  - `get_weights` needs a period, and gives weights only for a month or a year.
  - `to_input_dataframe` and `to_input_dict` with `include_computed_variables=True` no longer hold `benunit_weight`, nor `person_weight` unless a formula read it.
  - `unweighted=True` is deprecated. It still gives a plain array, with a `DeprecationWarning`; pass `use_weights=False` instead.
  - A subclass that replaces `calculate` has to accept `use_weights`, or `**kwargs`, and pass it on. Without it, building the subclass from a situation, or asking it for a weighted result, raises a `TypeError`.

### Fixed

- Charged carried interest to Income Tax and Class 4 National Insurance from 2026-27, on 72.5% of it, instead of 32% Capital Gains Tax.
- Applying a reform or scenario after building a simulation now activates the household Child Benefit charge, Scottish Child Payment baby bonus, expanded Marriage Allowance and marriage-neutral Income Tax in the selected years. Formulas supplied in the same call keep precedence.
- Applied Northern Ireland’s June 2016 start date to PIP assessments, limited PIP and Adult Disability Payment mobility increases after pension age using earlier awards, and kept historic cars exempt from vehicle excise duty.


## [3.34.0] - 2026-12-29

### Added

- Add an input for a non-dependant who has been away in hospital for one unbroken stay of more than 52 weeks, for whom Housing Benefit, Universal Credit and Council Tax Reduction make no non-dependant deduction and the size criteria count no bedroom. Nor do they stop a severe disability premium in Housing Benefit, Council Tax Reduction or income-related Employment and Support Allowance, or the severe disability addition of Pension Credit.

### Changed

- Rewrote the National Insurance page against the model, with thresholds and rates read from the current parameters, and returned it to the documentation site.

### Fixed

- Income-related ESA with a support component exempts Housing Benefit from the benefit cap only while the award lasts.
- Housing Benefit now applies the single person's benefit cap to a lone carer whose only 16-year-old is placed with them for fostering or adoption.


## [3.33.2] - 2026-12-29

### Fixed

- The release checks no longer stop at a lease rent test that reads a documentation page, which the installed package doesn't have.


## [3.33.1] - 2026-12-29

### Fixed

- The report on certified data frees each year's results while it costs reforms, so it needs less memory.


## [3.33.0] - 2026-12-29

### Added

- Add `additional_home_value` and `additional_home_country`, so that the High Value Council Tax Surcharge can be charged on one second home or let home in England as well as on the main home.

### Fixed

- Universal Credit now counts overseas pensions, trust income and royalties within miscellaneous income as unearned income, through three new inputs that are nil by default.
- The Scottish Carer Supplement now stops for the weeks in which another benefit cancels Carer Support Payment, where that payment or its weeks are entered.


## [3.32.0] - 2026-12-29

### Added

- Full-year company directors can have their own National Insurance rates for employees in 2023–24 (11.5%) and for employers in 2022–23 (14.53%), and income-related ESA takes a director’s own contributions off their pay.

### Fixed

- A company director who turns 16 or reaches State Pension age during 2022–23 or 2023–24 now pays employee National Insurance only on earnings paid while liable. Both employee components are zero in months outside liability. The Carer’s Allowance earnings test takes off the lower contribution of a member of a contracted-out pension scheme in 2015–16.
- Amounts that add up to exactly a limit no longer count as a fraction of a penny over or under it in the £100,000 childcare limit, the minimum earnings tests for childcare support, the benefit cap's earnings exemption, the High Income Child Benefit Charge, the Winter Fuel Payment charge, the Personal Savings Allowance and the tapered pension annual allowance.
- Council Tax Reduction in England and Wales now follows the working-age scheme where a couple's partner under pension age is named as the applicant.
- The benefit cap is now lifted only for the share of the year in which somebody is entitled to Guardian's Allowance.
  Northern Ireland supplementary payments reflect the cap loss shown by entered awards.


## [3.31.1] - 2026-12-29

### Fixed

- Read a family entered as married or as a couple as a couple whatever the age gap, where a partner 20 or more years younger was taken for the claimant's child, and give joint Universal Credit claimants the joint benefit cap unless their own family is entered as single.


## [3.31.0] - 2026-12-29

### Added

- Cold Weather Payment in England, Wales and Northern Ireland is now modelled, at £25 for each cold period with regional counts of past winters, and it counts in household income.
- Count student loans and grants, entered through new inputs that are nil by default, as income for Universal Credit in the assessment periods in which the student has them, and use the model’s Universal Credit income calculation as an approximation for Council Tax Reduction in Scotland, Wales, Kingston upon Thames, Merton, Newham and Westminster.

### Fixed

- Council Tax Reduction follows a new claimant status of Universal Credit's health element entered after a simulation is built, also where a reform changes the share of new claimants. Before, it kept the status the model had drawn, while Universal Credit followed the one entered.
- Stop a young person's terminal date or extension period, entered for the year they left education, from paying Child Benefit in later years.
- Stop travel costs entered for one year from being repaid by the Travel Grant in every later year.
- Charged Stamp Duty Land Tax, Land and Buildings Transaction Tax and Land Transaction Tax on lease rent once, in the year a lease is granted, on the net present value of the rent over its term: enter the term in `new_residential_lease_term` or `new_non_residential_lease_term`, which replace `cumulative_residential_rent` and `cumulative_non_residential_rent`, or a known value in the matching input that ends in `_reported`.
- Council Tax Reduction now charges a commercial lodger’s or boarder’s deduction to the joint owners they live with and do not pay. If a non-dependant lives only with an occupier who cannot claim or is not liable for the council tax, such as a student or a tenant under 18, no other occupier bears the deduction.
- You can now set `council_tax_liable_only_as_spouse` when a person is liable for council tax solely through marriage or civil partnership, and property interests entered for a couple show it too. They still share the bill. Schemes that exclude this kind of liability leave them out when dividing a non-dependant deduction.
- Council Tax Reduction now counts a school leaver as a non-dependant of the other families who share the council tax, and never of their own family, where the applicant’s scheme allows it. A commercial lodger can count for another tenant even if the lodger claims benefits in the household head’s benefit unit.
  Oxford’s working-age scheme now counts a jointly liable couple once only in their own claim when dividing a non-dependant deduction. Other applicants count both partners separately whether or not the couple applies.
- In Northern Ireland, Universal Credit now counts everyone on the claim when it splits the rent of a shared social tenancy unless the combined claims would exceed the bill, in which case it splits the rent between liable tenants.
- Test a two-year-old's place on earned income in the latest one, two or three Universal Credit assessment periods, where those amounts are supplied.


## [3.30.0] - 2026-12-29

### Added

- Add Guardian's Allowance cash from supplied entitlement and payable weeks, count it in household income, HBAI income, government spending and the income tests that do not disregard it, and exempt its legal holders from the benefit cap.
- Add inputs for the part of a year that the benefit cap's grace period covers after work ends, for Universal Credit and Housing Benefit.
- Add who can defer the High Value Council Tax Surcharge and how much they defer, with an off-by-default option to take deferred amounts out of tax in the year.
- Scottish households in council tax bands E to H now get the larger of ordinary Council Tax Reduction and Scotland's separate reduction for those bands, from 2017-18.

### Changed

- Work out income tax without earnings, or without the income a means test leaves out, once for each set of replaced inputs, and share it between Pension Credit, the legacy benefits and Council Tax Reduction, so that a run takes less time with the same results.
- Register Guardian's Allowance in household benefit totals and both benefit-uprating groups.

### Fixed

- Folder labels in the parameter tree keep the capitals of abbreviations and proper names, such as "HM Treasury" and "Scottish Government", and start with a capital.
- When both partners report a qualifying benefit and both or neither reached 80 by the end of the qualifying week, winter payments prefer the elder, then the head. Marriage Allowance uses headship after saving, income and age tie. Childcare Grant still pays one eligible parent. For equally old eligible parents, the stated family head, then the household head, breaks ties when assessments match or both are missing. Entry order still decides when assessments differ or only one is supplied.
- Parents' Learning Allowance and Adult Dependants' Grant now fall by 50p for each pound of the partner's, adult dependants' and children's income above the threshold, are still paid at exactly the income limit, and are reduced by the student's contribution where household income passes £39,796. The student's own pay no longer counts.
- Universal Credit now counts each shared non-dependant in one renter's claim for housing costs, bedrooms, overnight care and the shared accommodation rate.
- Working-age Council Tax Reduction in Merton, Newham and Kingston upon Thames now takes childcare charges off earnings, with council_tax_reduction_eligible_childcare_expenses for eligible spending on each child, and Merton and Newham keep the family premium on protected claims. In Newham, set council_tax_reduction_claim_before_april_2017 for continuous claims predating 6 April 2017 to apply the later birth threshold. Families with a trading loss keep their previous assessment.
- Carer’s Allowance now spreads net trading profit over the days in the tax year when testing weekly earnings, after deducting eligible care charges from pay first and then profit, and uses entered or reformed Class 1 contributions when calculating net pay.
- Council Tax Reduction now treats national awards below half a penny a year as nil, except where a reported claim shares the bill.
- Store ONS calendar-year CPI and RPI growth for 2009 to 2021 and start private pension growth in 2015, correcting historical real incomes before housing costs and amounts carried forward from earlier years.
- Stop taking voluntary Class 3 National Insurance contributions off income in the means tests for Pension Credit, Housing Benefit and Income Support and in the general Council Tax Reduction deduction.
  Preserve reported family financial capital when this ends Pension Credit and triggers separate Housing Benefit and Council Tax Reduction assessments.
- Scotland’s Winter Heating Payment now checks the support component of the person receiving income-related Employment and Support Allowance when benefits are simulated.
- Employees in contracted-out salary-related pension schemes, and their employers, can now have the lower National Insurance rates of 2015-16.
- The High Income Child Benefit Charge now falls on the parent who claims Child Benefit or their partner, and the income of a child under 20 no longer triggers it or the payment opt-out. The household income reform uses the same members for the charge and for the opt-out.
- Severe Disablement Allowance is now reduced by State Pension, the other contributory benefits and, outside Northern Ireland, a war widow's or widower's pension. Enter `sda_overlapping_benefit_weeks` where those were paid for part of the year.
- Allow UK critical workers with adjusted net income over £100,000 and up to £150,000 in 2020-21 to receive Tax-Free Childcare if they would have had at most £100,000 without extra coronavirus work. In England, allow 30 hours if that work accounted for more than half the excess.
- The reform setting for a higher personal allowance for pensioners now changes their income tax.
- Charged Gift Aid donors the tax treated as deducted from donations that their own income tax and capital gains tax do not cover. Included the charge in Marriage Allowance and property allowance decisions and counted the 2015-16 credits on taxable UK dividends. Deducted the tax that a withdrawn allowance brings back on counted income in the legacy means tests and pension-age council tax reduction, and on trading profits in Universal Credit.


## [3.29.3] - 2026-12-28

### Fixed

- Count a start-up period, an adopter's first year, fostering a child under one, and leave from work only in the year they are entered for, in Universal Credit, Tax-Free Childcare and England's working parent hours: enter them again for each further year in which they apply. The adopter or foster parent stays the couple's nominated carer, and an adopted child keeps the free place of a child who left care.


## [3.29.2] - 2026-12-28

### Fixed

- Give a looked-after 16- or 17-year-old whom the Leaving Care Act excludes from benefits their own Housing Benefit bedroom.


## [3.29.1] - 2026-12-28

### Fixed

- Reuse net income when two steps of the gain to work have the same earnings, instead of calculating it again.
- Carers in Scotland who look after more than one disabled person can now get the Carer Additional Person Payment, £540.80 a year for each additional person in 2026-27. It has been paid since 15 March 2026, and the model includes it from 2026-27. If the weeks aren't entered, a carer who qualifies for only part of the year can get up to £540.80 too much for each person: enter `carer_additional_person_weeks`.
- Added an optional calculation of contributory Employment and Support Allowance for complete years from entered facts. The calculation keeps reported awards for incomplete years, missing conditions, certain hospital stays, unresolved pensions, overlapping allowances and, on Universal Credit, years with assessment weeks. The tax credit income test counts the calculated award where last year's income is entered, and otherwise keeps the reported one. Council Tax Reduction in Scotland and Wales adds the component of the calculated award's group.


## [3.29.0] - 2026-12-28

### Added

- Added an input for each of the twelve Personal Independence Payment activities, which takes the descriptor that applies to the person and works out the daily living and mobility points for Personal Independence Payment and Adult Disability Payment.

### Fixed

- The model can now work out how much a State Pension goes up when somebody puts off claiming it.
- Say what 3.23.1 left out: calculating `attendance_allowance` alone now stops with a message, as household net income already did, when a person's entered age and date of birth disagree.
- From 2026-27, Scotland's Carer's Allowance Supplement on an entered Carer's Allowance award is paid only to people born on or before 27 October 1937, the youngest whose award was saved in 2002. The test of a whole year's award compares whole pence, and takes war widow's pension off only in the weeks it is paid for.


## [3.28.0] - 2026-12-28

### Added

- Blind Person's Allowance and Married Couple's Allowance are now worked out for people who are entered as claiming them for the year, with the amounts for each year from 2015-16 and later years projected as the Income Tax Act raises them.

### Fixed

- `calculate_dependency_contributions` and its charts now work for monthly variables and keep the values that the caller's simulation holds. They raise an error where a formula puts another value in place of the zero.
- Pension Credit now adds eligible housing costs that Housing Benefit doesn't cover, such as service charges on a leasehold flat, when they are entered, less the deductions for other adults in the home.


## [3.27.6] - 2026-12-28

### Fixed

- Check entered birthdays against the Young Carer Grant upper age limit on the 21 October 2019 and 16 November 2025 opening dates.
- Setting gov.dwp.universal_credit.elements.disabled.amount to £0 no longer removes the Universal Credit health element in active rebalancing years (2026-27 to 2032-33), where the Universal Credit Act 2025 rebalancing rates replace that single amount.


## [3.27.5] - 2026-12-28

### Fixed

- The household-based High Income Child Benefit Charge, expanded Marriage Allowance, marriage-neutral income tax and Scottish Child Payment baby bonus reforms now apply only in the years for which the reform given to a new simulation switches them on, and a baby keeps the ordinary Scottish Child Payment in a year with no bonus amount.
  The joint charge counts the claimant and partner, or, where a family has not entered who they are, everyone in the benefit unit who is not a dependent child; a child or young person the family can claim Child Benefit for, such as a pupil of 18, does not count unless entered as the claimant or partner.


## [3.27.4] - 2026-12-28

### Fixed

- Added the low earner's pension payment from 2024-25 (`low_earners_pension_payment`): the model compares net pay relief with relief at source, including changes to the annual allowance charge. It assumes full take-up in the contribution year. It counts in household net income and government spending, not in means tests or taxable income.
- In England the maintenance loan and the Travel Grant no longer count the student's own pay from employment. Where the model can tell who the parents or the partner are, their income is now taken before trading losses and deficiency relief and after pension contributions that get tax relief, with £1,130 off for each other dependent child and for a parent or partner who is entered as a student, and a lone parent's income counts once. For a student under 25, a partner's income counts only if the couple are married, as every couple is unless is_married is entered.
- In England the maintenance loan now counts the income of parents who live with a dependent student in a family of their own, if they are 15 to 50 years older than the student, also where they rent their home. A lone parent who rents privately still counts only where the student is entered as living with their parents. An amount entered as maintenance_loan_sponsor_income now counts for any dependent student.
- In England the maintenance loan now uses the at-home rate where the ages and families in the home show that a student lives with their parents, also when the student is listed in the parents' family or is 25 or over, and when a student under 25 has a partner or a child. Parents' Learning Allowance and Childcare Grant no longer count the grandparents' income for a student who lives with their child in the grandparents' family, unless the child's other parent lives there too, somebody young enough to be the student's child has income or, for Childcare Grant, more than one person there is that young. A new input, maintenance_loan_self_supported, marks a student who supported themselves for three years before the course.


## [3.27.3] - 2026-12-28

### Fixed

- Tax Credit income now includes other investment income, deducts the claimants' own pension contributions and gross Gift Aid, and is no longer lowered by a negative entry of statutory sick pay.
- A war widow's or widower's pension now reduces Carer's Allowance and Carer Support Payment. Enter `war_widows_pension_weeks` for a part-year pension, otherwise it covers all year. The pension reduces only known award weeks. Where both periods cover part of the year, dates are unknown and the pension is left out. Northern Ireland retains its existing pension treatment. A benefit entered as a negative amount no longer raises either payment, whether or not there is such a pension.
- Tax credits can take the previous year's income (`tax_credits_previous_year_income`) and ignore a rise or fall of up to £2,500, or a rise of up to £5,000 in 2015-16. Enter last year's income after grossed-up Gift Aid and gross member pension contributions, as this year's is.
- Working Tax Credit now counts a worker’s PIP, DLA, Attendance Allowance, Armed Forces Independence Payment or qualifying Scottish disability assistance for the disability element and 16-hour route, with an option to rule out the Schedule 1 condition.
- Added the benefit unit input `cost_of_living_payment_february_2023_award`, which says whether the unit had an award in the month to 25 February 2023. It decides the first £301 of the 2023-24 means-tested Cost of Living Payment, so a unit whose award began later gets £599 and one whose award had ended gets £301. Results stay the same where it isn't entered.


## [3.27.2] - 2026-12-28

### Fixed

- Charged vehicle excise duty on cars from 2015-16, with each year's rates, the first-licence tables, the April 2017 change, the diesel bands from April 2018 and the rate for expensive electric cars from 2017 to 2020.
  Added `car_has_no_emissions_certificate` to charge the general rate by engine size when a car never received an official CO2 figure. From April 2025 the missing figure of a zero-emission car counts as zero.
  Added `car_is_motor_caravan` to charge the general rate on motor caravans first registered on or after 12 March 2020.
  Added `car_ved_reduction` for the 50% disability reduction. An unanswered car keeps the previous charge if the entries for the household show that someone has, or may have, standard mobility. Some entries from an earlier year or for part of a year don't show it, so answer for every car.
- In working-age families in Great Britain, Income Support now counts Industrial Injuries Disablement Benefit, Maternity Allowance, Severe Disablement Allowance and war pensions, with a shared £20 weekly limit on disregards for war pensions, Armed Forces guaranteed income payments and Widowed Parent’s Allowance. Income Support recognises SDA for the disability premium and exempts separately entered supplementary war widow’s pensions. Enter separate amounts for independently qualifying Armed Forces payments and exempt mobility supplements, and paid weeks for part-year Maternity Allowance. DLA and mobility supplements can qualify an adult for the disability premium. Affected disabled families can disregard up to £20 of weekly earnings.

  Income Support also recognises PIP, Armed Forces Independence Payment, Attendance Allowance, certified blindness and identified long-term Incapacity Benefit for the disability premium in these families. Carers can disregard up to £20 of weekly earnings. Missing Maternity Allowance weeks are estimated at the flat weekly rate.
- The reform setting that raises rents by a percentage now raises them: housing costs, income after housing costs, the rent that Universal Credit and Housing Benefit help with, and what boarders and lodgers pay the householder.


## [3.27.1] - 2026-12-28

### Changed

- Release each simulation in the State Pension reform test before the next one is built, so that the test stays clear of the test machine's memory limit.

### Fixed

- Universal Credit no longer counts self-employed people as earning more than they did in 2020-21 and from April to July 2021, when the minimum income floor was suspended, and Council Tax Reduction in Wales, Merton, Newham, Westminster and Kingston upon Thames counts the same earnings.
- Corrected the savings starting rate for pension contributions with relief at source, including contributions that reach the Scottish starter rate, except in some cases involving dividends.


## [3.27.0] - 2026-12-28

### Added

- The model now shows eligibility for a Support for Mortgage Interest loan and its yearly amount, when qualifying debt is entered in `support_for_mortgage_interest_loan_capital`. The broader `mortgage_debt` input does not populate it.

### Fixed

- Statutory Maternity Pay and Statutory Paternity Pay can now be worked out from average weekly earnings, continuous employment and the weeks of leave in the year. Enter the qualifying tax year for each year of payment or calculated pay is zero. A positive Maternity Allowance prevents calculated maternity pay for that year. A nonzero amount entered in `statutory_maternity_pay` or `statutory_paternity_pay` still wins for that person, and results now read `statutory_maternity_pay_received` and `statutory_paternity_pay_received`.
- Count a hospital patient's stopped disability benefit, and their carer's stopped benefit, in the severe disability premium for pensioner couples on Council Tax Reduction in England, Wales and Scotland, where their scheme lists that benefit.
- Housing Benefit now splits the deduction for a shared non-dependant by the rent that each joint tenant pays when the rents are entered for each family.
- Stop a pregnancy or a Lifetime ISA withdrawal entered for one year from paying benefits or being charged again in later years. Keep earlier Universal Credit pregnancy entries for 2020–21 and 2021–22. Match entries separately for each person or family, and reject ambiguous Core row orders. A year left blank now counts as none: a second £20,000 Lifetime ISA withdrawal that isn't entered is charged £0, not £5,000.
- Employer National Insurance now tests on each month's payday whether someone is under 16, under 21, or an apprentice under 25, instead of applying their age on 6 October to the whole year. Where relief for a veteran or a special tax site is claimed, the age on 6 October still counts for the whole year. Pay is taken as twelve equal months. If someone earns £4,000 a month until they turn 21 and £400 a month for the last five months of 2025-26, the law charges the employer £0, as the model did before; it now charges £1,562.50, because there is no entry for pay by payday yet.
- People in Northern Ireland who got less when Personal Independence Payment replaced their Disability Living Allowance can now get the supplementary payment for the drop.
- Universal Credit nominates a first-year adopter or the responsible foster parent of a child under one as the couple's one responsible carer, so their self-employed partner no longer gets a responsible carer's lower minimum income floor as well. In England, children whom an English or Welsh local authority looks after, who left its care through an adoption, special guardianship or child arrangements order, who get Disability Living Allowance or who have an education, health and care plan can receive targeted childcare regardless of family income.
- Foster children in England can qualify for working-parent hours under their individual care plans, with targeted two-year-old hours counted first. From 2023–24 the earnings waiver also covers a working foster parent's own children. The model still requires the ordinary minimum earnings from a parent who only fosters outside a qualifying start-up period. With £0 or £1,000 of taxable fostering profit, their own three-year-old in London receives £0 for 2026–27 although the legal waiver would give £3,767.70.

  From 2023–24, a parent who only fosters can answer no to outside work and enter the taxable profit left after qualifying care relief as self-employment income without losing ordinary eligibility for their own children. This includes start-up periods without a profit and partners who qualify through limited capability for work or a specified benefit. A foster parent whose outside job ended can also answer no without their own children losing hours, as long as every adult is within the £100,000 limit and a partner who does not foster still qualifies.

  The partner exception resumes in April 2023. Projected pay reductions no longer bring foster families under the £100,000 limit. Enter `foster_parent_work_agreed_for_free_hours: false` on an adult whose job had ended, or who only fosters and has a taxable profit. Hours without pay, profit or a trading loss do not count as paid work.
- The Pensioner Cost of Living Payment now goes to each person with a Winter Fuel Payment, £300 on a full payment and £150 on a shared one. A household with only one positive award entered keeps the full £300. A benefit paid in the year counts as paid for the qualifying week in September. If it wasn't, enter each person's `winter_fuel_payment`, or two unrelated people on Pension Credit who share a home get £600 instead of £300.
- Carers in Scotland now get the taxable Carer's Allowance Supplement, paid twice a year since 2018. Income-related benefits disregard both this and the weekly Scottish Carer Supplement. Tax attributed to wages can still affect awards.
- Added Scotland's Young Carer Grant, paid once a year to carers aged 16 to 18 since October 2019, and to 19-year-olds from November 2025: £405.10 in 2026-27. Care in fewer than 10 of the 13 weeks before the application, or an outstanding claim for a carer benefit that covers the day of the application, stops the grant only where it is entered.
- Universal Credit now excludes charges recorded for foster children outside the claimant's responsibility and for dependants after the tax year containing the first 1 September after their 16th birthday. That whole year counts. Removing these charges doesn't open Childcare Grant for foster care unless student-support dependency is entered. Costs recorded for a claimant or partner count only if the family has an eligible child.
  Without Universal Credit, the working-age Council Tax Reduction childcare deduction in Scotland and Wales now excludes costs for children outside the applicant’s family or past the scheme’s age limit.
- Universal Credit can now leave out housing costs for single 18 to 21 year olds under the rule that applied from April 2017 to December 2018.
- A reform's basic income counts once as other income in the ordinary Housing Benefit and Council Tax Reduction assessments when included. When excluded, it no longer reduces the earnings disregard or distorts the estimated tax deduction.
- Welsh Land Transaction Tax and its purchase and rent components now return zero for years before 2018.
- A couple's income-related Employment and Support Allowance or income-based Jobseeker's Allowance now goes to the member whose work lets them claim it. An entered ESA award keeps its inferred support component with the payee, preserving £20,000 of Housing Benefit for a couple aged 68 and 55 in the North East in 2025–26. For a couple aged 69 and 54 with £4,800 of ESA entered for the couple and £19,000 of Housing Benefit before the cap, Housing Benefit rises from £17,220 to £19,000 a year; enter esa_includes_support_component as false if the award has no support component.
- Employee and Class 4 National Insurance no longer charge a negative main contribution when a reform puts the upper limit below the lower threshold, and ordinary employees then pay the additional rate only for months above the applicable primary threshold.
- Housing Benefit and Universal Credit now reduce eligible council and housing association rent in Great Britain by 14% for one spare bedroom or 25% for two or more. Shared ownership and qualifying sanctuary schemes are exempt. Housing Benefit also exempts pension-age claims, mobile home pitches, moorings and specified or temporary housing. The model leaves rent unreduced in Northern Ireland, for separately billed families without joint liability, and for families whose award the model already sets too low or may do. In Housing Benefit those are families above the applicable amount who have a child, ESA whose component or full allowance may be missing, a disability award without the disability indicator, or pay whose £20 or permitted-work disregard isn't entered. In Universal Credit they are families with a child's DLA or PIP, or a claimant's ESA, that brings no addition, element or work allowance. It honours supplied Housing Benefit rent protection for the year it is entered and omits Scottish Discretionary Housing Payments.


## [3.26.5] - 2026-12-28

### Fixed

- Working Tax Credit: a couple whose hours add up to exactly 24 or 30 a week no longer miss the award or the 30 hour element because of 32-bit rounding.


## [3.26.4] - 2026-12-27

### Changed

- Split Python CI across 20 ordinary runners and three single-worker dataset runners, keeping each dataset file together and reporting peak sampled memory per runner.


## [3.26.3] - 2026-12-27

### Fixed

- Benefits no longer count an ISA or shares that a reform switches off through gov.abolitions. The switch sets the holding to nil. To model closing ISAs, move the balances into savings.


## [3.26.2] - 2026-12-27

### Fixed

- Council Tax Reduction reads each scheme's own list of the benefits that end the deduction for other adults in the home. This affects only payments entered as amounts. An amount of Child Disability Payment care ends the deduction only in Scotland, from 2021-22. An amount of Adult Disability Payment daily living ends it in Scotland from 2022-23, under England's pension-age rules from 2023-24 and in the working-age schemes of Merton, Oxford and Westminster from 2022-23, but not in Wales, Kingston upon Thames or Newham. Council Tax Reduction also makes no deduction for another adult who is entered as disregarded for the council tax discount because of severe mental impairment or in a category such as resident carer, except in Westminster's working-age scheme.


## [3.26.1] - 2026-12-27

### Fixed

- Childcare Offer for Wales: the income tests now recover pennies lost when adding split income, including PIP, DLA, Child Benefit and salary and bonus sacrifice at the £100,000 cap. Large inputs of £131,072 or more in absolute value can still lose precision.


## [3.26.0] - 2026-12-27

### Added

- Added `has_ever_worked`, a person-level flag that is true when the person has a SOC 2020 major group for their main or last job, or is in work in the year.
- Added `has_mains_gas`, a household variable that is true where the home spends on mains gas and that an input can override. Bottled gas does not count.

### Changed

- Calculate Universal Credit's health element for 2026 to 2032 when a year is read, instead of calculating all seven years whenever a simulation is built. An input, or a reform of the element's amounts, applied after a simulation is built now changes the element, a reform class that replaces the element's formula now applies from 2026 too, and a dataset exported from a simulation no longer holds the model's own element as an input.
- Documented that Northern Ireland households' energy spending follows the UK energy price indices, with the reasons and the limits of that choice.

### Fixed

- Housing Benefit now uses the reported spare bedroom count before granting foster carers or adopters an extra bedroom, a shared-rate exemption or an overnight care room for a placed child. It assumes a spare bedroom if the count is omitted, even after a count was supplied for an earlier year. A count of zero changes nothing where income above the applicable amount or a non-dependant deduction reduces the award, in specified or temporary accommodation, or for a placed 16- or 17-year-old who is entered as excluded from benefits under the Leaving Care Act. You can report other shared-rate exemptions.
- Qualifying working-age applicants in Merton, Newham and Kingston upon Thames can now receive one ESA component under their council’s Council Tax Reduction scheme.
- A care leaver's maintenance loan in England no longer falls with income from 2026/27, including gains of up to £8,376 in London on special support. Enter maintenance_loan_care_leaver to exclude a separate sponsor family. Removing positive income can restore £3,545 of Adult Dependants’ Grant. Removing a loss can cut a 2025 loan by £5,629 and travel grant by £2,297.
- Work out tax credits by the day, the week and the penny, so that awards at or just above the £26 minimum are paid.
- Housing Benefit now counts the savings entered for a family (`benunit_reported_capital`) when the home has no land or property to share. A family can enter its whole countable capital, including land and property, in `housing_benefit_reported_capital`. Other families keep their ordinary shares.


## [3.25.0] - 2026-12-27

### Added

- Added `rules/registry.toml`, which lists the source checks that pull requests must pass, and a check in the Lint job that fails when one of policyengine-core's shared formula rules has more findings than on the base branch.

### Changed

- policyengine-uk now requires policyengine-core 3.54.0 or later, in place of 3.49.44. It is the first release with both commands that the Lint job runs, `policyengine-core rules` and `policyengine-core check-formulas`.


## [3.24.2] - 2026-12-27

### Fixed

- Student loan repayments count only pay that bears Class 1 National Insurance, in whole pounds a month, unless the borrower files a tax return; then the year's repayment is the larger of that and the same rate on total income less pension contributions that get tax relief. The model takes people to file for the reasons that HMRC publishes and the model can see, such as a trade, or rent, tips, savings, dividends or job expenses over HMRC's amounts, or the pension annual allowance charge, and the new input `files_tax_return` adds anyone else. The new input `student_loan_payroll_deductions` takes what the P60s show, for people with two jobs, pay by the week or uneven pay. Each counts for its own tax year only. No repayment is charged on a Plan 2 loan before 2016-17 or on a postgraduate loan before 2019-20, when none was due. Scottish (Plan 4) loans use the Plan 1 threshold before April 2021, as they did.
- When a borrower answers no to in_plan_2_course_period, set the higher income threshold for Plan 2 student loan interest from each 6 April with its figure for every tax year since 2016-17 and charge RPI alone before 6 April 2016 from the tax year after the one in which a borrower completed or left the course. A yes applies RPI plus 3 points before caps at any income. An unanswered question keeps the previous rate.


## [3.24.1] - 2026-12-26

### Fixed

- A removed parameter stays empty when walked at a date and gives replacement directions when used in a calculation, indexed or inverted.


## [3.24.0] - 2026-12-26

### Added

- Added the Universal Credit work-related group of each claimant after the earnings thresholds, including the light touch group for employed earnings at or above the administrative earnings threshold.

### Changed

- Known limit of tax credits: until last year's income can be entered, they are worked out on this year's income only, so a rise or fall of up to £2,500 can change an award that the law leaves as it is.

### Fixed

- Twenty-six parameter files for Jobseeker's Allowance, Employment and Support Allowance, Income Support, Housing Benefit and tax credits cite legislation, DWP or HMRC instead of the UKMOD country report. Five descriptions name the right ages or say that a disregard is for earnings. No rate changes.
- Working-age Council Tax Reduction in Wales from April 2014 and Scotland from April 2022 now disregards up to £17.10 a week of qualifying Working Tax Credit when the extra earnings disregard does not apply. Scottish awards for 2013–14 through 2021–22 still count the full credit.
- Under a structural reform that charges one spouse when the other makes a Marriage Allowance election, or that works tax out again with inputs such as earnings changed, the model now weighs the elections a couple could make, and the property allowance choice of a landlord with finance costs, on the income tax the couple would then pay, with the exceptions that the documentation of `makes_marriage_allowance_election` and `uses_property_allowance` gives.
- Employers now pay no secondary Class 1 National Insurance up to the upper limit on the pay of a veteran in their first civilian year, or of a new employee at a freeport or investment zone site, when the relief is claimed.
- Universal Credit's work allowances of 2015-16 apply in Great Britain only. Northern Ireland, where Universal Credit began in September 2017, is back at the amounts it had before 3.23.0.
- An age entered with a fraction, such as 20.5, now counts as completed years in the minimum wage category and the two working-age flags, as it does when the months are entered separately.
- Private pensions carried past 2034 now keep following the year before's RPI, up to 5 percent.
- Corrected the legal references of Pension Credit's carer addition, the eldest child's Child Benefit rate, the Best Start Grant pregnancy condition and the dividend allowance from 2018-19; no amount changes.
- Student loan repayments and Plan 2 interest rates now leave out unearned income of £2,000 or less a year (interest, dividends, rent, miscellaneous income and contribution-based Jobseeker's Allowance), and Employment and Support Allowance and Incapacity Benefit of any amount.
- Income Tax no longer comes out as not-a-number when a reform sets the basic rate to 100%, and a Gift Aid donation then has no grossed up amount and brings no relief.
- The description of the household-based Child Benefit charge option now says that it goes by the combined income of the benefit unit, and that other families in the home do not count.
- A reform can now set the Marriage Allowance rounding increment to zero, which means no rounding, without stopping the calculation of Income Tax.
- A reform that sets the step for income assumed from capital to zero no longer takes away Universal Credit, Pension Credit, Housing Benefit, the older income-related benefits or Council Tax Reduction from people whose capital is within the threshold.
- Keep the part of a Scottish family's reported Healthy Start or Best Start Foods amount that is above the Best Start Foods the model pays them in 2019-20 to 2023-24, instead of dropping it or adding a fixed share of it.


## [3.23.4] - 2026-12-26

### Changed

- The council tax reduction formula, the standard reforms and the guides name National Insurance rates and thresholds by their scale paths.


## [3.23.3] - 2026-12-26

### Fixed

- Universal Credit's work allowances of 2015-16 apply in Great Britain only. Northern Ireland, where Universal Credit began in September 2017, is back at the amounts it had before 3.23.0.


## [3.23.2] - 2026-12-26

### Changed

- policyengine-uk now requires policyengine-core 3.49.44 or later, in place of 3.49.22. With it, a reform that closes a tax band applies the next band's rate from the shared threshold, where cores before 3.49.26 added the two rates; a default period, an input or a stored result for a month or a year must start on the first of a month; a parameter file that dates two values on one day is refused; one person's or group's monthly input no longer changes another's yearly amount or flag, and where people give a State Pension split input for different periods, each person's own value is used, also where they write the same period in different ways, which was refused before; and ADD and annual totals can differ from before in float32's last place.
- policyengine-uk no longer approves one exact policyengine-core version: its requirement states the versions it accepts, and the package lists the tests that show a core version works with it, in `policyengine_uk/tests/core_approval_tests.txt`, for policyengine.py to run before it pins one.

### Fixed

- Fixed the error on a reform that sets the personal allowance to zero beyond 2030-31 with policyengine-core 3.49.26 to 3.49.42. Where a reform starts two National Insurance bands at the same threshold, the upper band's rate now applies alone; the salary sacrifice National Insurance charge used to add the two rates.


## [3.23.1] - 2026-12-25

### Fixed

- In Great Britain, other taxable income or a tax charge such as the High Income Child Benefit Charge no longer stops Housing Benefit and Income Support from deducting a person's reported payroll tax where the report otherwise qualifies, and the other income that each benefit counts bears the rest of the tax due on it and the pay, within limits.
- Housing Benefit now includes the disability premium for a working-age claimant or partner whose daily living payment, or care payment at the middle or highest rate, stopped because they are in hospital, unless the claimant has limited capability for work.
- Scotland's and Wales's working-age Council Tax Reduction now includes the disability premium for an applicant or partner whose daily living payment, or care payment at the middle or highest rate, stopped because of a hospital stay; in Wales, Personal Independence Payment that stopped counts only where the patient is the applicant. The £17.10 earnings disregard in both nations now counts earnings equal to the amount they must cover, and in Scotland a Universal Credit award that includes a limited capability for work element, held by one person, brings the £20 disregard, with or without a hospital stay.
- Housing Benefit now leaves a 16- or 17-year-old whom section 6 of the Children (Leaving Care) Act 2000 excludes from benefits out of the claimant’s family, as Council Tax Reduction does. The input is off by default.
- Removed eight benefit disregard parameters that no benefit formula used and that held figures the law does not give; a reform dictionary or a scenario made from one that names a removed parameter now stops with directions to the one to change instead.
- Child Benefit is no longer paid for a foster child, whom Schedule 9 to the Social Security Contributions and Benefits Act 1992 excludes. The carer's own eldest child then gets the higher rate.
- Attendance Allowance is now paid only from pension age, and not to anyone on Personal Independence Payment, Adult Disability Payment or the care component of Disability Living Allowance. In Northern Ireland, Personal Independence Payment rules it out from 2017-18 and Adult Disability Payment from 2025-26.
- Best Start Grant now pays from its start in December 2018, at each year's rates, instead of from 2024-25.
- Kept the pence in the price of non-residential property, so that Stamp Duty Land Tax in 2015-16 finds the right band just above a limit.
- Universal Credit now pays 70% of childcare costs in 2015-16, uses that year's lower limits, raises the limits on 28 June 2023 instead of in April, and adds £372.30 a month for a severely disabled child in 2017-18.
- Universal Credit now pays the limited capability for work element, £126.11 a month, in 2015-16 and 2016-17.
- Counted State Pension that a person has not claimed as income for Pension Credit, through the new input `unclaimed_state_pension`.
- Gave Pension Credit's severe disability amount for a child to a blind child in Great Britain, with or without a disability benefit.
- Paid the Winter Fuel Payment and Scotland's Pension Age Winter Heating Payment by age in the September qualifying week, not on 6 October.
- Corrected Pension Credit's carer addition to £34.60 a week in 2015-16 and 2016-17 and £34.95 in 2017-18; the model used the 2018-19 rate of £36.00 for all three years.
- Raised the income at which the additional rate starts, and both limits in dividend tax, with the personal allowance and basic rate limit from 2031-32.
- Set a loss on rental property against rent from a lodger above the rent-a-room limit, as one property business.
- Charged first-time buyers in Scotland no more Land and Buildings Transaction Tax than other buyers when a reform cuts the main rates, as they need not claim the relief.


## [3.23.0] - 2026-12-25

### Added

- Add optional 2026 weekly amounts for the Child Maintenance Service nil, flat and reduced rates, and for shared care, worked out from assessed facts.

### Fixed

- Decided five Marriage Allowance cases at the edge of the income limit from the amounts entered: a company car benefit of a penny, a Personal Allowance taper at a whole pound, pay in fractions of a penny, a Scottish limit raised by a small Gift Aid gift, and incomes that add up to exactly the limit.
- Keep a family's current-law Council Tax Reduction when a reform moves it between a scheme the model simulates and one it does not, instead of swapping a simulated amount for a reported one.
- Merton, Kingston upon Thames, Newham and Westminster now add each council's amounts for children, disability premiums for disabled children and any family premium to the working-age Council Tax Reduction applicable amount. Only families without Universal Credit are assessed for more, but where several families share a Newham bill, the model's limit on their total can leave another working-age family with less.
- Northern Ireland families with children now get the payment that makes up a benefit cap reduction: from 2022-23 on Housing Benefit and from 2025-26 on Universal Credit, until 2027-28.
- Class 2 National Insurance now counts weeks from the one in which a person turns 16 to the one in which they reach State Pension age, instead of the whole year or none of it.
- Families on Working Tax Credit with income of £16,190 or less now get the free childcare hours for 2-year-olds from 2018 until tax credits ended in April 2025.
- Calculating Stamp Duty Land Tax for 2003 now returns zero, as the tax began on 1 December 2003, instead of stopping with an error.
- From 2016–17, couples where only one partner reached State Pension age before 6 April 2016 qualify for Savings Credit only if the user confirms continuous entitlement from an award effective before that date.
- Universal Credit now uses the 2015-16 work allowances of £111 to £734 a month, instead of those that began in April 2016.
- Took what a carer pays for care while at work off their earnings for the Carer's Allowance and Carer Support Payment earnings limits, up to half, through the new input `carers_allowance_care_charges`.


## [3.22.0] - 2026-12-25

### Added

- Added a test that households exactly on an income, capital or hours limit fall on the law's side of it, with the limits that go wrong today listed by name.

### Changed

- Rewrote the Universal Credit page against the model, with tables, a chart and examples read from the current parameters, and returned it to the documentation site.

### Fixed

- For twelve growth series, such as rail journeys and GDP per person, an input dated before the first listed year now grows by that year's rate, so 2020 rail use grows 2.5433 times into 2021 instead of staying flat, and a dataset's UK totals now grow in step with its household amounts, and with its household weights where it has them, from any year and under any reform of the growth rates.
- Between partners of the same age and hours, the default Universal Credit responsible carer is now the one with less or no self-employment, not the one entered first.
- Alcohol duty from 1 February 2027 now uses the nine rates announced at Budget 2026, up 4.55%, and later rates rise with RPI each February instead of staying at the February 2026 rates.
- Cite official sources for the start of the Carer's Allowance earnings taper in 2030-31, the inflation element of the triple lock, the additional amounts in Pension Credit and Northern Ireland's 2022-23 domestic rate poundages, and say in 16 other parameter descriptions that no law sets the value.
- The maintenance loan in England now uses the maximums, income steps and smallest loans of each academic year from 2016/17 to 2024/25, instead of the 2025/26 ones, and falls by £1 for each complete step of income to a smallest loan in pounds. The parameter gov.dfe.maintenance_loans.full_time.minimum replaces minimum_rate, which was a share of the maximum.
- Added the later months of the Universal Credit transitional element, from inputs the caller supplies: how it falls as other elements rise, and when it ends. Also added the £16,000 capital disregard for former tax credit claimants, and Northern Ireland. Annual Universal Credit is unchanged.
- Corrected the notes on Universal Credit deductions above the cap: they stand for last resort deductions for rent, service charge and fuel arrears, and keeping them at the same share of the standard allowance is an assumption of the model. Tests now cover a benefit-capped family.
- Carer Support Payment now refuses carers under 20 whom full-time education that is not advanced, or approved training, bars, through a new input that is false by default.
  When education transfers the couple's award for the same person, only the new recipient can have the Universal Credit carer element for that person.
- Set student loan interest rates from the rise in RPI to the previous March, by academic year and with the caps on the rates, as an average over the tax year.
- From April 2030 the State Pension rises by the adjusted triple lock announced at Budget 2026: the highest of 2.5%, inflation and the amount needed to keep its April 2029 value relative to earnings.
- Tax credit income now includes statutory sick pay, and statutory maternity and paternity pay above £100 for each week it is paid. The weeks can be entered, and are otherwise estimated from the flat weekly rate.
- Homes that the law exempts because of who lives there, such as only under-18s, severely mentally impaired people or students, are no longer charged in `simulated_council_tax_less_discounts`.
- Cut the Business Asset Disposal Relief lifetime limit to £500,000 for disposals from 6 April 2027, as announced at Budget 2026.
- Added the money purchase annual allowance from 2016-17: people marked as having flexibly accessed a pension (`has_flexibly_accessed_pension`, off by default) pay the annual allowance charge on money purchase pension input above £10,000 (£4,000 from 2017-18 to 2022-23).
- Charged alcohol duty from 2015-16, under the Alcoholic Liquor Duties Act 1979 up to 31 July 2023 and on strength from 1 August 2023, with inputs for the share of wine that is sparkling.
- Charged VAT on the spring term of 2025's private school fees, so 2024-25 bears VAT on one term of three, and gave general VAT's school share its 2024-25 value.
- Carer's Allowance no longer lifts the benefit cap in Great Britain before 2017-18, and counts towards it, as the regulations then said.
- Working parents' free childcare hours in England now follow the law term by term: they start in September 2017, reach children from nine months in September 2024 and rise to 30 hours for under-threes in September 2025.
- Universal Credit's £20-a-week uplift now ends on 5 October 2021 in the 2021-22 standard allowance, instead of lasting all year.
- Scottish Child Payment now covers the seven weeks to 5 April 2021, and from 14 November 2022 pays £25 a week for children under 16.
- Child Tax Credit and Working Tax Credit now count as qualifying benefits for Scottish Child Payment in 2024-25.
- Best Start Foods now pays from its start in August 2019, with the income limits that applied until February 2024, instead of from 2024-25.
- Scotland's Additional Dwelling Supplement is no longer charged in 2015-16. It began on 1 April 2016.
- First-time buyers in Scotland now pay the ordinary Land and Buildings Transaction Tax rates, from £145,000, until first-time buyer relief began on 30 June 2018, so the model applies the relief from 2019-20.
- A couple with children now gets Working Tax Credit when one partner works 16 hours and the other is on Carer's Allowance, a disability benefit, Incapacity Benefit or Severe Disablement Allowance.
- Childcare for a disabled child of 16 now counts for Working Tax Credit where the child is on Disability Living Allowance, Personal Independence Payment, Armed Forces Independence Payment or Child Disability Payment, without the separate disability input.
- Added the 2-point Stamp Duty Land Tax surcharge on residential purchases by buyers not resident in the UK, from 1 April 2021.
- Charged first-time buyers no more Stamp Duty Land Tax than other buyers when a reform cuts the main rates, as they need not claim the relief.


## [3.21.0] - 2026-12-25

### Added

- Added `gov.contrib.abolish_domestic_rates`, a reform switch, off by default, that removes Northern Ireland's domestic rates from household and government tax totals, and from the deductions in HBAI net income before negative incomes are reset to zero.
- Make no non-dependant deduction in Housing Benefit, Universal Credit, or England's pension-age and Scotland's Council Tax Reduction for a son or daughter marked as away on armed forces operations.

### Fixed

- Between partners with equal incomes, the High Income Child Benefit Charge now falls on the one who reports Child Benefit, or on the elder where nobody does, not on whoever is entered first.
- Alcohol duty from 1 February 2027 now uses the nine rates announced at Budget 2026, up 4.55%, and later rates rise with RPI each February instead of staying at the February 2026 rates.
- Contributory Jobseeker's Allowance and the Housing Benefit deductions for meals now rise with September CPI after 2026-27, rounded to 5p, which gives the amounts DWP proposes for April 2027, instead of stopping.
- The postgraduate loan repayment threshold now stays at £21,000, as the regulations fix it, instead of rising with RPI from 2027-28, and the Plan 1, 4 and 5 thresholds for 2027-28 are £28,005, £35,185 and £26,025, with later rises following the regulations' RPI rule and £5 rounding.
- The TV licence fee now rises with CPI in April 2027, to a forecast £185.50, instead of staying at £180.
- Extend the first Universal Credit reclaim after surplus earnings to claims from April 2021 to March 2027 in Great Britain, except November and December 2021, and refuse to calculate a reclaim for anything but one calendar month.
- Correct notes that said the model had no Adult or Child Disability Payment, name both among the benefits that bring the Disability Cost of Living Payment, say how to enter the two Scottish payments it has no variables for, and test that Scottish awards count for separate bedrooms and non-dependant exemptions.
- Scotland's pension-age Council Tax Reduction now counts Carer Support Payment after an overlapping benefit, such as State Pension, reduces it.
- Student loan balances given for 2021-22 or later now grow with GDP per head in the years after, like mortgage and consumer debt.
- Newham's working-age Council Tax Reduction now ignores the capital of applicants on Income Support, income-based JSA or income-related ESA to March 2026 and of Universal Credit claimants from April 2019 (an inferred start) to March 2026, and takes the council's lower deductions for other adults in the home before April 2025.
- Employee National Insurance now starts from the month a person turns 16 and stops when they reach State Pension age, instead of being charged for the whole year or not at all.
- Added a test that shuffles the people, families and households in made-up homes and holds every variable that does not depend on the order, with the known failures listed by name.
- Gave Investors' Relief its own lifetime limit (£10 million, then £1 million from 30 October 2024) through a new input, `capital_gains_investors_relief`, instead of holding it to Business Asset Disposal Relief's.
- Northern Ireland's £200 Energy Payment of March 2022 is now paid in 2021-22 to families on a means-tested benefit.
- Tax-Free Childcare now starts on the 2017 and 2018 dates set for each child's date of birth, and ends in the week of 1 September after the child's 11th birthday, or 16th if disabled.
- Working parents' free childcare hours in England no longer require a minimum income from a parent on parental, sick or carer's leave, or from a self-employed parent in a start-up period. Leave for a new baby counts for the family's other children only.
- Took net pay pension contributions off the income that limits a landlord's tax reduction for residential finance costs.


## [3.20.1] - 2026-12-25

### Changed

- The release notes for maintainers say when automatic releases run and what happens when two runs overlap.
- Corrected the documentation pages on growth factors, take-up, carer benefits and nowcasting where they disagreed with the model.
- Corrected the documentation pages on tax credits, Pension Credit, Housing Benefit, disability benefits and Cold Weather Payment where they disagreed with the model.
- Corrected the documentation pages on Tax-Free Childcare, stamp duty and pension tax relief where they disagreed with the model.
- Corrected the documentation pages on childcare, Care to Learn, Warm Home Discount, child maintenance and cost of living payments where they disagreed with the model.
- Corrected the documentation pages on policy baselines, Universal Credit rebalancing and future announcements where they disagreed with the model.
- Corrected the documentation's home and usage pages, whose examples used parameters, variables and arguments the model does not have.
- Corrected the documentation pages on household income definitions, student loan repayments and the reform dashboard where they disagreed with the model.
- Rewrote the Energy Price Guarantee page against the model, with a made-up household example in place of the survey-data chart, and returned it to the documentation site.
- Rewrote the Income Tax page against the model, with rates, allowances and worked examples read from the current parameters, and returned it to the documentation site.

### Fixed

- Employment and Support Allowance: pay and profit that add up to exactly a permitted work limit are no longer treated as over it because of 32-bit rounding.
- The maintenance loan for students aged 60 or over now falls by £1 for each complete step of household income and stops where it would be under £50, as regulation 80C says, instead of at £43,835. The parameter gov.dfe.maintenance_loans.over_60.maximum_income is removed.
- Free early education for two-year-olds: a couple on Universal Credit whose earnings add up to exactly £15,400 no longer miss it because of 32-bit rounding.
- Vehicle excise duty on cars from 1 April 2027 now uses the 2027-28 rates announced at Budget 2026 instead of the 2026-27 rates.
- Descriptions nested inside parameter files, such as tax brackets and Universal Credit standard allowance rows, all end with a full stop.
- Changed the household wealth decile to order households of equal wealth by a fixed hash of `household_id`, which removes a bias from the order of ids, and to give every household with non-negative wealth a decile from 1 to 10.
- Apply Oxford's 2025-26 Council Tax Reduction bands, non-dependant deductions and Universal Credit income rule in 2025, carry those bands and deductions back to earlier years in place of the 2026-27 ones, and in every year read Oxford's income bands to the penny and keep the tax an employer took for a family whose earnings leave no Universal Credit or who take Tax-Free Childcare instead.
- Pension-age Housing Benefit in Northern Ireland now counts income from Part 2 capital when that capital is worth more than £10,000, as in Great Britain.
- `UKSingleYearDataset.from_simulation` now includes inputs set for the exported year after a simulation is built, and warns when it leaves out later inputs that were set only for an earlier year or by month.
- Residents disregarded by law, such as verified students, severely mentally impaired people and 18-year-olds for whom Child Benefit is payable, no longer count against the council tax discount.
- Added the council tax disabled band reduction for England, Wales and Scotland, off unless `has_council_tax_disabled_band_reduction` is supplied; England's 2022 and 2026 council tax band payments read it.
- The benefit cap now starts in Northern Ireland on 31 May 2016, and its limits before 7 November 2016 are £350 a week for single claimants and £500 for others across the UK.
- Set the default council tax discount for Scottish homes with no resident to 50% from 2005-06 to 2025-26, as SSI 2005/51 and SSI 2013/45 provide, instead of zero.
- Class 4 National Insurance is no longer charged for a tax year that a person began under the age of 16.
- Split the pension annual allowance for 2015-16 as the law does: £80,000 to 8 July 2015, then up to £40,000 of what was left. A new input, `pension_input_share_before_9_july_2015`, says how much was paid in the first part and defaults to an even spread.
- Charged tobacco duty from 2015-16, with each Budget's rates, the minimum duty on cigarettes from May 2017 and the rate for heated tobacco from July 2019.
- Limited Rural Fuel Duty Relief to the duty charged, so a reform that cuts fuel duty below 5p a litre no longer gives negative duty.


## [3.20.0] - 2026-12-24

### Added

- Tests cover how Scotland's working-age council tax reduction counts Universal Credit that the benefit cap has reduced.
- Add the £7.50 residential care TV licence, free for residents aged 75 or over without Pension Credit, for households marked as living in a qualifying care home or sheltered housing scheme.

### Fixed

- The descriptions of three income-based Jobseeker's Allowance parameters no longer call the benefit contributory.
- For Council Tax Reduction claims without Universal Credit, Westminster deducts notional tax and contributions from self-employed profit, and voluntary Class 3 contributions no longer come off income in Westminster or Oxford, in Newham from 2023-24, or in Merton and Kingston upon Thames from 2025-26.
- Council Tax Reduction in England, Wales and Scotland's pension-age scheme, and in Scotland's working-age scheme before April 2022, now leaves out of the family a 16- or 17-year-old entered as excluded from benefits by the Children (Leaving Care) Act 2000. In England and Wales the applicant can still be a lone parent; in those Scottish schemes they cannot be one because of that young person.
- The Minimum Income Standard error and guide now say that a case selected for 2026 stays selected in later years, and how to avoid the error in a run that covers them.
- Real household income after housing costs now uses ONS's after housing costs price index for every year from 2009, which removes a step between 2021-22 and 2022-23 and corrects the index's growth for 2022 to 2025.


## [3.19.2] - 2026-12-24

### Fixed

- The `baseline` of a `Microsimulation` built with a reform is now a `Microsimulation` too, so its results are weighted and sum to population totals. It was a plain `Simulation`, whose results added up the sample. Code that weights those results itself must stop, or it counts the weights twice.
- The weekly `uv.lock` refresh keeps policyengine-core at the version the tests qualify and upgrades every other dependency. It used to move core to its newest release, so its pull request failed whenever core had released since.


## [3.19.1] - 2026-12-24

### Fixed

- Charge ordinary residential SDLT before 4 December 2014 on the whole price at the rates then in force, charge SDLT rather than LBTT on Scottish purchases before 1 April 2015, return zero for each LBTT component when the household is not liable for LBTT, and give first-time buyers' relief only from its start on 22 November 2017 when a reform raises its price limit.


## [3.19.0] - 2026-12-24

### Added

- Added a documentation view of the existing public reform receipts, with static charts, complete tables, explicit provenance gaps and a model-free refresh command integrated with fixture updates.

### Fixed

- Included reported Armed Forces Independence Payment cash in household income, HBAI income and fiscal totals, and raised it by CPI in later years as for other reported benefits.
- Count miscellaneous income before the trading allowance in working-age Council Tax Reduction in Wales, and in Scotland before April 2022, for applicants without Universal Credit, and stop counting the untaxed part as earnings for Scottish applicants with Universal Credit.
- Apply verified English council tax property interests and statutory disregard facts before Council Tax Reduction liability.
- Give working-age couples who get Housing Benefit's severe disability premium through a hospital stay the £20 a week earnings disregard.
- Universal Credit no longer treats a carer in full-time education as having regular and substantial caring responsibilities for the carer element, the minimum age of 16 and the childcare work condition, unless they are entitled to a carer benefit such as Carer Support Payment.
- End the exemption from non-dependant deductions in Scottish Council Tax Reduction when a hospital stay stops the disability benefit.


## [3.18.0] - 2026-12-24

### Added

- Add a VAT rate for domestic gas (gov.hmrc.vat.domestic_gas_rate, by nation), so a change to VAT on gas no longer moves the rate on every other reduced-rate good.
- Add per-fuel growth parameters for household electricity and gas prices (gov.economic_assumptions.energy_prices.fuel_growth), empty by default, so a reform can move one fuel's price apart from the other after the ONS outturn.
- Added fixed 2025 National Travel Survey regional surface-rail reference means, with availability and reference-year outputs.
- Add a monthly eligibility flag for England's free school lunches in reception, year 1 and year 2, from September 2014.
- Added annualised Minimum Income Standard before- and after-housing-cost research budgets for four explicitly selected April 2026 household examples.
- Add Education Maintenance Allowance for the 2026-27 academic year in Wales, Northern Ireland and Highland schools, worked out from supplied assessment facts; the existing reported inputs don't change.
- Added an opt-in Category D pension financial assessment for people aged 80 or over in Great Britain and Northern Ireland from 2026–27.
- Pay Scotland's £100 Household Energy Payment in 2026-27 to households in Council Tax bands A to D and to Council Tax Reduction recipients in any band.

### Changed

- Uprate Scottish council tax bills by the published Band D increases in 2025–26 and 2026–27.
- Estimate the potential wages of non-workers in the participation response functions from workers of the same region, sex and five-year age group, and use wider groups where a group has too few workers.
- Pinned the Newham mixed-scheme and pensioner-student Council Tax Reduction examples in the claimant property test.

### Fixed

- Keep an exported input frame's data year when it is reloaded with inputs for earlier years, so the State Pension still reads the reported amount, and warn when a frame's data year is ambiguous or has no inputs.
- Give the Child Tax Credit family element values for 2003-04 to 2014-15 (£545 a year, or £1,090 while a child is under one until 5 April 2011, averaged over the year from the first qualifying birth), with 2015-16 onwards unchanged; the other Child Tax Credit elements and the income thresholds still have no values before 2015-16, so the model cannot yet calculate a whole award for those years.
- Fixed Marriage Allowance and income tax calculations for allowance aggregates containing scalar parameters, including parameter-backed component lists.
- Restore the PIP, fuel duty, Welsh Land Transaction Tax, Child Benefit, TV licence and Scottish Land and Buildings Transaction Tax documentation pages with refreshed outputs and repair the evidence check trigger.
- Added employment Payroll Giving donations and their Income Tax, Universal Credit and related income-test treatment.
- Updated Scottish water charge projections to WICS's 2027-33 Final Determination central forecast, including its West Central Bioresources assumption and excluding the uncertain-cost allowance.
- Keep rest-of-UK taxpayers at an income tax band limit in the lower band, including limits extended by Gift Aid.
- Use the after housing costs price index to rebase real household income after housing costs, falling back to CPI on both dates when either year precedes modeled coverage or lacks an AHC index value.
- End Working Tax Credit on an ordinary Universal Credit claim, retaining the pension-age exception, and apply the same claim screen to the qualifying-young-person test.
- Capital Gains Tax now uses the 18% and 28% main rates of 2015-16, with 10% and 20% from 2016-17, and annual exempt amounts of £11,100 for 2015-16 and 2016-17 and £11,300 for 2017-18.
- Clarified maintenance income limits, historical Widowed Parent's Allowance treatment and Bereavement Support Payment claim windows in the documentation.
- Reduced repeated Pension Credit counterfactual calculations after simulation resets and input updates, preserving retained input values.
- Keep annual State Pension components together in computed DataFrame exports so reloading a supplied split preserves the pension total.
- Leave Child Benefit out of working-age Council Tax Reduction income in Great Britain where the applicant has no Universal Credit, which raises awards in Merton, Kingston upon Thames, Newham and Westminster.
- Merton's working-age Council Tax Reduction now counts tariff income of £1 a week for each £250, or part of £250, of capital above £6,000 for applicants without Universal Credit.
- Newham's working-age Council Tax Reduction now uses the council's rules for 2015-16 to 2024-25: up to 80% of the bill to March 2019 and 90% to March 2025, a £16,000 capital limit, a 20% taper and tariff income from capital above £6,000.
- Leave the calculated first-month Bereavement Support Payment out of income for Oxford's Council Tax Reduction and the Childcare Offer for Wales income limit.
- Automatic releases now usually wait while the merge queue is testing pull requests, until about six to eight hours after the last version commit, so they restart those tests less often.


## [3.17.0] - 2026-12-23

### Added

- Added a sourced comparison of LSE's 2020 carbon-tax methods with PolicyEngine's formulation, with numerical validation still open.
- Added a historical HMRC Child Benefit benchmark with financial-year costs and source assumptions.

### Fixed

- Applied the Carer's Allowance full-time education exclusion using an explicit programme-specific status input.


## [3.16.2] - 2026-12-23

### Changed

- Clarify that the Universal Credit take-up rate parameter is informational and does not affect award calculations.

### Fixed

- Exempt Universal Credit claimants receiving War Widow's, War Widower's or surviving civil partner pensions from the benefit cap.
- Applied the Tax-Free Childcare income conditions to the applicant and any partner, including households without parent flags. Use explicitly qualified regulation 12 temporary absence for both work and minimum-income exceptions while retaining the adjusted net income limit. Legacy leave or statutory-pay facts and regulation 14 childcare-connection status alone do not satisfy those eligibility conditions.
- Correct 2015–16 ordinary wage tax parameters and the Personal Savings Allowance start date, while retaining existing dividend parameters pending the coupled historical tax-credit rules.
- Included LCW-only parents in extended childcare eligibility using the existing Universal Credit capability flags, including their documented disability-benefit proxy.


## [3.16.1] - 2026-12-23

### Changed

- Add Housing Benefit bedroom regression cases for carers aged 70, adoption placements and raw Disability Living Allowance inputs around Northern Ireland commencement.

### Fixed

- Exempted Housing Benefit claims from the benefit cap when the claimant or partner receives War Widow's or Widower's Pension.
- Count Widowed Parent's Allowance after its income disregard in the Housing Benefit cap while retaining its gross amount for Universal Credit.
- Apply the couple-only hospital receipt, carer and resident rules to covered working-age Housing Benefit in Great Britain and Northern Ireland, retaining the single-rate cap, existing GB pension-age route and separate shared benefit rules. Hospital facts remain caller supplied; dataset mapping and pensioner Council Tax Reduction are separate.
- Preserved the legacy Housing Benefit foster-gap default with a migration warning, while allowing explicit Housing Benefit assessments to apply its 52-week condition independently of Universal Credit's 12-month condition.


## [3.16.0] - 2026-12-23

### Added

- Add per-benefit-unit Council Tax Reduction source diagnostics and explicit baseline/reform source-switch comparisons.

### Fixed

- Corrected pensioner Council Tax Reduction savings assessments in England, Wales and Scotland when the applicant family's recorded financial capital is zero.
- Corrected Scottish working-age Council Tax Reduction child tests for specified looked-after placements under the 2022 and 2024 rules.
- Deducted remaining Welsh working-age Council Tax Reduction childcare charges from counted tax-credit income for historical claims through 2024–25. Supplied tax-credit inputs can still affect later-year calculations after tax credits ended on 5 April 2025.
- Fixed Oxford Council Tax Reduction to apply its £15 weekly spousal maintenance disregard to working-age applicants without Universal Credit who have no child or young person.


## [3.15.1] - 2026-12-23

### Changed

- Clarified that the over_16 label includes people aged exactly 16.
- Updated historical sources and interpretation notes for Scottish working-age Council Tax Reduction childcare deductions and added a 2022 two-child cap guard.


## [3.15.0] - 2026-12-23

### Added

- Added a single, optional warning when dataset-built microsimulations omit formula-less take-up inputs that default to true, without changing calculation results or household simulation behavior.

### Changed

- Extended shard-assignment property tests to cover up to 16 shards, including the ten used by CI.
- Removed the obsolete policyengine.py release dispatch and its GitHub App token step.

### Fixed

- Rejected trailing newlines in certified dataset pin repository ids, revisions and SHA-256 hashes.


## [3.14.0] - 2026-12-23

### Added

- Added optional 2026 War Disablement Pension basic rates from certified facts, with separate weekly and yearly units and explicit support statuses.

### Fixed

- Preserved recorded birthday months beyond projected dataset years, preventing household sampling from redrawing retained people's birthdays and changing their State Pension.
- Preserved stored employment, pension-contribution and bus-fare amounts when moving values across periods and branches.


## [3.13.0] - 2026-12-23

### Added

- Added an optional financial calculation for externally assessed ordinary New Style JSA claims with whole payable weeks, preserving reported amounts by default and carrying selected awards into tax and benefit calculations.
- Add an optional unrounded weekly Child Maintenance Service basic-rate component for assessed GB 2012-scheme facts in 2026 snapshots, with a separate availability flag and unchanged reported maintenance and budget totals.
- Added the £500 tax-credit Covid-19 support payment with explicit historical eligibility and payment-year inputs, cash and fiscal totals, and documented HBAI-style income inclusion.
- Added an opt-in Bereavement Support Payment financial calculation with source-based standard and higher rates, actual receipt timing and lifetime instalment checks, preserving all reported cash.

### Fixed

- `gov_spending` now counts what the benefit uprating reforms (`gov.contrib.benefit_uprating.all` and `gov.contrib.benefit_uprating.non_sp`) pay households, as `household_benefits` does, so `gov_balance` falls by their cost.


## [3.12.3] - 2026-12-22

### Fixed

- Remove the charge on cash interest in non-cash ISAs from current law from 2027-28, because SI 2026/1218 revokes the regulations that would have introduced it. A reform can still apply the charge.
- Abolishing council tax no longer stops the £100 Household Energy Payment for Welsh households in bands E to I that receive Council Tax Reduction.


## [3.12.2] - 2026-12-22

### Changed

- Formulas, response helpers and dynamics read current law through policyengine-core's declared calls instead of the deprecated `simulation.baseline`, with no value changed. Seven variables, such as `universal_credit_pre_benefit_cap` and `pension_credit`, declare `current_law_read`, so a reform run given a finished current-law run's values with `supply_current_law_values` uses them.


## [3.12.1] - 2026-12-22

### Changed

- Development installs no longer include Sphinx, furo, their extensions or docutils, which the documentation build doesn't use.


## [3.12.0] - 2026-12-22

### Added

- Added annualised main residence SDLT using the purchase probability and first-time buyer share.


## [3.11.1] - 2026-12-21

### Changed

- `drop_computed_arrays` on a branch that shares its parent's tax-benefit system marks it as changed from current law only where its parent is marked. A run without a reform no longer works out Universal Credit on its current-law simulation from the temporary branches its formulas make, and its own values do not change. In such a run, a Universal Credit award that exists only at the inputs set on such a branch now carries debt deductions after the branch's values are dropped.


## [3.11.0] - 2026-12-21

### Added

- Added optional household main-home land values with explicit supplied flags, regional fallback and house-price projection, without adding to wealth or means-tested capital.


## [3.10.0] - 2026-12-21

### Added

- Added `CITATION.cff` citing the PolicyEngine JOSS paper (DOI `10.21105/joss.11115`) and updated the README citation section.


## [3.9.0] - 2026-12-21

### Removed

- Removed the variables `baseline_ctc_entitlement`, `baseline_wtc_entitlement`, `housing_benefit_baseline_entitlement` and `is_uc_entitled_baseline`. No formula read them. Each returned the current-law value of `ctc_entitlement`, `wtc_entitlement`, `housing_benefit_entitlement` or `is_uc_entitled`; calculate those variables on a current-law simulation instead. With no current-law simulation to compare with, the last three returned 1 or true, not the family's own value.


## [3.8.9] - 2026-12-21

### Changed

- Reduced the number of households used to compare income tax when deciding Marriage Allowance elections.


## [3.8.8] - 2026-12-19

### Fixed

- Added swap space, a parallel-only memory watchdog that stops one side before the runner runs out of memory, and a 345-minute time limit to the Aggregate impact workflow so overlapping measurement peaks no longer cancel the job without a result.


## [3.8.7] - 2026-12-18

### Fixed

- Corrected the earnings disregard and the tax and National Insurance deducted from self-employed profit for working-age Council Tax Reduction applicants without Universal Credit in Newham from 2023–24 and in Merton and Kingston upon Thames from 2025–26.
- Fixed the income-related ESA limit for mixed-age couples by counting the claimant's and partner's student income and excluding children's income. The model treats grants and loans as ordinary maintenance support, spreads grants over their payment period and assumes the reported loan is the maximum available (zero if unreported). It spreads loans over 43 benefit weeks from 1 September in a continuing course year and assumes no postgraduate loan, assessed contribution, covenant income or other income used to assess support.


## [3.8.6] - 2026-12-18

### Fixed

- Legacy means tests now use actual tax for households without earnings and either supplied assessment for households with wages but no trade. Housing Benefit and pensioner Council Tax Reduction calculate the tax on excluded income using the same earnings assumptions throughout each comparison.


## [3.8.5] - 2026-12-18

### Changed

- Supply `state_pension_split_type` with the State Pension share and weekly add-on for the dataset’s first year. The model now checks each person’s type and report separately, warns about mismatches on positive reports and keeps matching splits for everyone else.


## [3.8.4] - 2026-12-18

### Fixed

- Universal Credit and Housing Benefit now cover the rent owed by people on the claim and exclude joint tenants from non-dependant deductions. Universal Credit divides a shared bill equally among tenants. When individual tenants report payments that cover the bill, Housing Benefit uses those amounts to split rent and shared non-dependant deductions, including the shares of tenants who do not claim. Families keep their rent and lodging bills separate, including unpaid lodging. Universal Credit also recognises a non-dependant's own reported Pension Credit. Council Tax Reduction can change when a Universal Credit award changes, when the model identifies who owes rent to the householder or when a scheme disregards a resident relative's payment.


## [3.8.3] - 2026-12-18

### Fixed

- Limit a mixed-age couple's reported income-related ESA to their income shortfall unless either member has a student loan or education grant or the paid claimant has a directly entered work exemption. The cap starts when either member reaches their own State Pension age (so a man who reached Pension Credit age earlier is outside it until then), excludes housing costs and special cases, and has no input for transitional additions preserved by SI 2010/1907 Schedule 2 paragraph 4A.


## [3.8.2] - 2026-12-18

### Changed

- Require policyengine-core 3.49.22 or later and lock it; 3.49.22 is the one core version the stored-draw tests qualify. A missing value in a true-or-false input now raises an error where policyengine-core 3.49.12 read it as true (PolicyEngine/policyengine-core#801).


## [3.8.1] - 2026-12-17

### Fixed

- Northern Ireland Housing Benefit now applies the extra bedroom rules for qualifying carers and children who cannot share because of disability from 20 February 2017. A supplied child qualification still counts in any year. Qualifying carers are exempt from the shared rate from that date. In Great Britain, the carer bedroom starts on 1 April 2013 and the exemption on 4 December 2013.


## [3.8.0] - 2026-12-17

### Added

- Added a separate calculation of the first Universal Credit transitional element for qualifying Great Britain claims with supplied migration assessments. Set `uc_migration_claim` to `QUALIFYING` for a qualifying claim in the year the first assessment period starts. It defaults to `NOT_QUALIFYING`.


## [3.7.1] - 2026-12-17

### Fixed

- Require policyengine-core below 3.49.19. Versions 3.49.19 and 3.49.20 ignore true-or-false inputs on a family or household given without members, so a family entered as not claiming Universal Credit was awarded it.


## [3.7.0] - 2026-12-17

### Added

- Added `buy_to_let_property_value`, the buy-to-let part of `other_residential_property_value`, as a household input that no formula reads. Projected years move it by the same OBR house-price ratio as its total, so it keeps its share of the total and stays within it.


## [3.6.12] - 2026-12-17

### Fixed

- Charge in-unit adult non-dependants under the working-age Council Tax Reduction schemes in Merton, Kingston upon Thames, Newham, Westminster and Oxford. Use a couple's joint income and each adult's own hours, except that Oxford uses either partner's work. Attribute Universal Credit entitlement to the people it assesses, including awards reduced to nil, and use each claimant's own earnings for the exemption. Apply Newham's 2025–26 rates, count Industrial Injuries Disablement Benefit in Merton's banding income, and use the lowest band for negative gross income. Disregard adults covered by another person's Child Benefit claim in Merton, Kingston upon Thames, Newham and Oxford. Count independent joint tenants outside the claimant and partner roles when sharing the bill and allocating deductions by residence. Leave excluded full-time students out of joint liability, including those in further education. Check each student's own pensioner status. Count students under Newham's working-age scheme and apply the national student exclusion to pensioner claims there. When the two schemes count different numbers of tenants, limit Newham's working-age awards to the tax left after pensioner awards. Ignore the rent-sharing flag on the head's own unit. Treat people in separate families who are each marked as liable for the council tax as joint claimants. Keep the exemption for benefits covered by the hospital-stay inputs and treat lower-rate DLA care with a reported zero payment as suspended. Apply the close-relative payer exception within that unit and split a commercial lodger's deduction among the other tenants they live with. In Oxford, leave the applicant's own partner out of the number the tax is divided by, and count each couple once when dividing a deduction. The eligibility change can alter the 2022 Scottish and Welsh energy-bill rebate. Cap reported reductions alongside paying simulated claims so their total stays within the bill.


## [3.6.11] - 2026-12-17

### Fixed

- The model now counts a carer whose net earnings are a penny a week over the Carer's Allowance earnings limit as over it in 2020-21 to 2024-25, and in the years projected from 2034-35. Rounding in single precision had counted them as within it.


## [3.6.10] - 2026-12-16

### Fixed

- Households with miscellaneous income now have it counted alongside its tax for Income Support, Housing Benefit, Pension Credit and Council Tax Reduction. This stops extra income from increasing awards just because its tax was deducted.


## [3.6.9] - 2026-12-16

### Fixed

- Correct Universal Credit housing cost contributions for 2015–16 to 2018–19, and prevent errors in Universal Credit and Housing Benefit bedroom calculations for years before the rules they read.


## [3.6.8] - 2026-12-16

### Fixed

- Property wealth now includes directly owned UK land, overseas property and other real estate. The last two are new inputs, `overseas_property_value` and `other_property_value`, and every means test that counts household property reads them. Pension Credit now adds land and property, other than the main residence, to a financial-only capital report. Before, the report replaced them. Household land now applies each region's land share to residential, non-residential and other real estate rather than to `property_wealth`, and adds directly owned UK land at full value. This changes household land only for a dataset that stores its own `property_wealth`: on policyengine-uk-data 1.58.1 it rises from about £5,113bn to £5,521bn ([measurement](https://github.com/PolicyEngine/policyengine-uk/pull/2688#issuecomment-6449462413)). A household whose region is unknown now gets the average land share rather than none.


## [3.6.7] - 2026-12-16

### Fixed

- Apply the June 2023 childcare limits for Scottish Council Tax Reduction applicants who receive Universal Credit. The model spreads charges uniformly from 1 April to 31 March, rounds the weekly charge to the nearest penny with halves up, and applies each limit for the days it covers. Negative charges give no childcare deduction. In a reform dictionary, a single date or month changes only that day or month for these limits, without an annual parameter warning. A bare year starts on 6 April. Use both dates to change a full Scottish year, for example 2025-04-01.2026-03-31.


## [3.6.6] - 2026-12-16

### Fixed

- Use stored carbon intensities when sector aggregates are missing and calculate only the emissions each carbon charge needs. Use carried UK sector spending when any component is nonzero, preserving zero emissions and offsetting signed spending, and correct the food and non-alcoholic beverage label. Honour neutralised footprints and any footprints, shares or weights supplied during spending calculations. Reject negative or non-finite household weights when calculating weighted emissions, corporate wealth or UK totals for household extracts.


## [3.6.5] - 2026-12-16

### Changed

- Require policyengine-core 3.49.12 or later and lock it; 3.49.12 is the one core version the stored-draw tests qualify.

### Fixed

- Preserve cached parameter values when probing reforms and round OBR wage projections to the nearest penny using exact decimal inputs.


## [3.6.4] - 2026-12-15

### Fixed

- Apply the weekly Housing Benefit payment minimum before averaging within-year awards, testing it in exact pence, and round each joint tenant's weekly non-dependant deduction share to the nearest penny.


## [3.6.3] - 2026-12-15

### Fixed

- Corrected the additional Class 1 National Insurance rate for ordinary employees, salary sacrifice, ESA exempt work earnings and Universal Credit’s optional employee deduction so that 3.25% applies only to paydays from 6 April to 5 November 2022.


## [3.6.2] - 2026-12-15

### Fixed

- Value share-like capital by asset type in the six DWP capital assessments (Universal Credit, Pension Credit, Housing Benefit, Income Support, income-based JSA and income-related ESA). Directly held shares, and any `corporate_wealth` a dataset does not itemise, take the 10% sale-expense deduction. Unit trusts count at full value (ADM H1673-H1674), as does the survey's combined unit and investment trust bucket, an approximation for its investment trusts. Stocks and shares ISAs count at their full withdrawal value, a reading that rests on ADM H1656 saying nothing about costs of sale.
- The six DWP assessments apply sale-expense deductions to their configured sources and use supplied secured debts for three property and land categories. Asset-specific debts within a category, share encumbrances and cross-collateralised charges are outside this representation. UC continues to omit standalone land from its configured sources. Adds a land secured-debt input. The five legacy assessments use it and the two existing property-debt inputs when they count those assets. Council Tax Reduction uses land debt on its household route. UC rounds half up to the nearest penny. HB permits this where appropriate, and the model applies it on its own assessment. Savings-credit-only HB uses Pension Credit’s capital assessment. The model rounds capital down for Income Support, income-based JSA and income-related ESA under baseline policy. Pension Credit compares both capital candidates under the active entitlement calculation and rounds up only when that increases the award. Missing capital stays missing without preventing the comparison for other units. The assessments deduct secured debt before rounding the net value, recover itemised holdings before valuing their share-like capital, and apply their penny rounding to Lifetime ISA surrender values, including supplied or reformed values. UC removes disregarded company holdings from the gross shares backing them before valuing the remainder. Reporting and non-reporting units share the same gross holding budget. A complete capital override deducts the change in assessed share value after removing a backed holding. UC also supports property-only sale-expense reforms.
- Add up the capital that councils test against a limit in exact pennies: a couple's trust capital, the retained Equitable Life payments that Welsh councils count with it, and the savings and trust capital of a Scottish pensioner. A total of exactly £10,000 or £16,000 no longer counts as more than the limit.


## [3.6.1] - 2026-12-15

### Fixed

- Correct the CPS marriage tax reforms so the full transfer uses supplied Personal Allowances and preserves supplied net-pay pension relief up to the total relief, while uncovered couples keep their statutory treatment. A supplied allowance total is the baseline's final total. Where a supplied relinquished amount or election shows that a covered spouse gave up allowance, and no Personal Allowance is supplied, the full transfer restores the statutory debit given in the new `cps_baseline_marriage_allowance_debit` input (0 where the baseline took none). On those rows it raises an error when the debit is missing, non-finite or above the relinquished amount by more than £0.0078125 plus float32 epsilon times that amount. On covered rows with a supplied total, a positive debit also raises when a Personal Allowance is supplied or no positive relinquished amount is established. Eligibility uses current education, and income splitting pools income after usable deductions and shares Step 2 deductions in the tax calculation. The model rejects a supplied donor total that cannot cover the transfer after restoring the original debit. Recalculate allowances or supply a consistent total and debit. For the property finance cost limit, spouses who split income share the usable amount of their covenanted payments equally, regardless of who paid.


## [3.6.0] - 2026-12-15

### Added

- Calculate a first consecutive Universal Credit reclaim before the benefit cap for single GB claimants with explicit monthly histories in 2022–23, no unearned income and no minimum income floor.


## [3.5.12] - 2026-12-15

### Fixed

- Treat each person's negative childcare expenses as zero when calculating Universal Credit, Housing Benefit, Council Tax Reduction and Tax-Free Childcare.


## [3.5.11] - 2026-12-15

### Fixed

- Apply supplied resident-householder relationship and agreement facts to HB, CTR and UC non-dependant, housing-liability and income rules while preserving unknown-fact defaults and gross rent payments.


## [3.5.10] - 2026-12-15

### Fixed

- Corrected Working Tax Credit childcare, working-hours and joint disability elements, and Child Tax Credit disability, taper and baseline entitlement calculations.
- Look up each distinct local authority's Band D amount, and each distinct council tax band ratio in each nation, once. The parameter records these two formulas leave in a traced simulation no longer grow with the number of households. Values are unchanged.


## [3.5.9] - 2026-12-15

### Changed

- Measure the Aggregate impact job's base and head at the same time, which should cut it from nearly four hours to about two.


## [3.5.8] - 2026-12-15

### Fixed

- Use reported payroll tax for eligible earnings in Universal Credit, Housing Benefit, Income Support and Council Tax Reduction. Match reports to people in each year, including large numeric IDs. Limit payroll deductions to each person's remaining earnings in Housing Benefit, Income Support and Oxford's pre-April 2026 calculation. In Oxford, keep the deduction when earnings exhaust Universal Credit or the family chooses Tax-Free Childcare, preserve unreported wages when estimating pension tax and avoid double-counting tax on benefits in kind. Keep the Income Support tax estimate for statutory sick and parental pay even if total employment benefits are overridden. Avoid adding back tax on miscellaneous income in Scotland when Universal Credit used payroll tax.


## [3.5.7] - 2026-12-15

### Fixed

- Count reported income from Part 2 capital in Pension Credit and on the general routes for Great Britain pension-age Housing Benefit and national pensioner Council Tax Reduction. Count Part 2 capital towards the Scottish pensioner Council Tax Reduction capital limit, without tariff income. Deduct the tax attributable to counted receipts. Add inputs for the receipt source and separate Housing Benefit and Council Tax Reduction disregards, with a boolean flag for each scheme to distinguish an explicit zero from the Pension Credit default.


## [3.5.6] - 2026-12-14

### Fixed

- Apply the Childcare Grant income taper to reported statutory dependants' income for full-year Student Finance England awards.


## [3.5.5] - 2026-12-14

### Fixed

- Fixed dataset uprating to preserve each year's stored unused pension annual allowance without carrying it into projected years.


## [3.5.4] - 2026-12-14

### Fixed

- Counted spousal maintenance and Widowed Parent's Allowance in Scottish and Welsh working-age Council Tax Reduction, less the schemes' £15 weekly disregards (#2931).


## [3.5.3] - 2026-12-14

### Fixed

- Fixed excise duty and bus fare calculations for reforms with no start date.


## [3.5.2] - 2026-12-14

### Changed

- Listed the means tests that count spousal maintenance, child maintenance and Widowed Parent's Allowance on the child maintenance and bereavement support planning pages, noting where the model omits spousal maintenance and Widowed Parent's Allowance from Scottish and Welsh working-age Council Tax Reduction (#2931); cited the Northern Ireland pension-age 16-hour rule for non-dependants; and corrected a test comment on the reg 74 non-dependant exemptions.


## [3.5.1] - 2026-12-14

### Fixed

- The Pension Credit severe disability addition now treats a partner who would receive a qualifying disability benefit but for a hospital stay as receiving it, for the couple test only (State Pension Credit Regulations 2002 Sch I para 1(2)(b) to (bd)). Two inputs record this: would_receive_aa_or_dla_care_but_for_hospital_stay and would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay. A couple who meet the test only through the Attendance Allowance or DLA care rule get one rate, not two (reg 6(5)(b)).


## [3.5.0] - 2026-12-13

### Added

- Add Welsh main income tax rates and annual taxpayer declarations. Apply Welsh rates to income tax, relief allocation, Marriage Allowance, property income before 2027, the pension annual allowance charge and earnings deductions for Universal Credit, Council Tax Reduction, Carer's Allowance and ESA. Keep UK rates for savings, dividends, property income from 2027 and notional basic-rate tax on Welsh trading profits.


## [3.4.11] - 2026-12-13

### Fixed

- Resetting uprating now keeps each year's own unused pension annual allowance, and a year without one uses the model's default for that year. An allowance stored for a year before 2020 no longer carries into the years after it. A reset that fails changes no year, and later simulations from the same URL no longer reuse the reset years.


## [3.4.10] - 2026-12-13

### Fixed

- Preserve the full savings nil-rate slice under custom starting-rate phase-out reforms while retaining taxable gaps above a raised starting-rate limit.


## [3.4.9] - 2026-12-12

### Fixed

- In-place uprating (`apply_uprating` with `copy=False`, and `apply_single_year_uprating`) now changes a dataset whose enum columns a Simulation has encoded, such as `Simulation.dataset`. Before, it wrote most amounts it grew in a table holding an enum column to a decoded copy, so the dataset kept its old values. The changed dataset now holds enum names in place of codes, as a copy does. In-place uprating also takes its dataset out of the in-memory cache of `hf://` and `gs://` datasets before it decodes a table or writes an amount, so a later Simulation from the same source still loads current law's projection. `apply_uprating` first aligns every year to the first year's records and index labels (`align_years`), so each row it grows has its row in the year before. A direct `apply_single_year_uprating` call aligns nothing. It now checks, before changing anything, that the year before can supply every row of each table by index label, and otherwise raises a `ValueError` naming the table and both years. Such a call used to raise `contains NaN values` or pandas' duplicate-label reindex error part way through when the refused table held a column that uprating grows by label, unless its writes went to a decoded copy as above. The check covers every table, so it also refuses a year for a table holding no such column, such as a benefit unit table of ids alone, which used to uprate without error.


## [3.4.8] - 2026-12-12

### Fixed

- Fixed a State Pension cache error when the model compares property allowance choices for a subset of households.


## [3.4.7] - 2026-12-12

### Fixed

- Let a non-dependant live with only some of a household's joint tenants in Housing Benefit and Council Tax Reduction (new input `non_dependant_normally_resides_with`; the default is every joint tenant, as before): only those joint tenants count the non-dependant in their Housing Benefit size criteria and shared accommodation test, including the severe disability premium conditions that test reads, and only they bear the non-dependant deduction in either benefit. Those Housing Benefit rules no longer treat a joint tenant with no rent of their own as a non-dependant. The LHA cannot-share conditions also recognise qualifying Child Disability Payment care and Adult Disability Payment daily living awards.


## [3.4.6] - 2026-12-12

### Fixed

- Capital gains projection metadata follows values through holder edits and moves between variables. Population replacements and calculation drops retire the records that belonged to the old values.


## [3.4.5] - 2026-12-12

### Fixed

- Model the Marriage Allowance transferor as ITA 2007 ss. 55B and 55C provide. An election cuts the electing spouse's personal allowance by the fixed transferable amount (£1,260 in 2026-27, £1,060 in 2015-16); before, the recipient got a reduction on the partner's unused allowance, capped at 10% of the personal allowance, and no one's allowance fell. The couple elects only where both meet the conditions, neither claims married couple's allowance, the gaining spouse would claim, and electing lowers their combined income tax before the winter fuel payment charge.


## [3.4.4] - 2026-12-12

### Changed

- Allow four hours for GitHub Actions to compare aggregate results for both revisions.


## [3.4.3] - 2026-12-12

### Fixed

- Preserved pence at the first-time buyer Stamp Duty Land Tax price cap and applied the minimum purchase price for Scotland's Additional Dwelling Supplement and Wales's higher residential Land Transaction Tax rates.


## [3.4.2] - 2026-12-11

### Fixed

- The Scottish working-age Council Tax Reduction capability-assessment amendment took effect on 20 June 2022. The annual model uses the rules in force on 30 April. For the £20 weekly earnings disregard, it checks the named applicant's Universal Credit award for a capability element in model year 2022 and their capability assessment from model year 2023. The assessment can also qualify a single applicant for the higher personal allowance. Wales and, from April 2022, Scotland recognise supplied Universal Credit awards after the benefit cap and before debt recovery. Wales uses DWP's assessment of capital for these awards and Scotland uses its own valuation. The English working-age rules check who owns the award, with Oxford applying that check from the modelled Appendix 3 start in April 2026. Changes to Council Tax Reduction flow through to net council tax and the annual 2022 Council Tax Rebate.


## [3.4.1] - 2026-12-11

### Fixed

- Accept traced parameter leaves in excise rate schedules.


## [3.4.0] - 2026-12-11

### Added

- Add the `state_pension_flat_share` and `state_pension_addon_weekly_base` inputs, through which Microcosm can split the data-year State Pension report into the part linked to the full rate and the part linked to September CPI. Basic, new and additional State Pension follow a split supplied for the data year itself, for a person over State Pension age in the data year whose BASIC or NEW type stays the same. Everyone else, every dataset that supplies neither input, and every year in which a basic, new or additional State Pension is stored, or redefined or abolished by a reform, keep the split at the legislated full rate. A data-year reform that redefines a State Pension type or age rule or any variable it reads, changes the age timetable's active structure, evaluated values or evaluation class, or changes the new State Pension's start turns off the split for everyone. Redefinitions of `person_id`, `person_weight` or `household_weight` count only in simulations built from data where Core reads no non-derived `months_since_last_birthday` value for the data year on the simulation's branch. Data-year redefinitions of `gender` and `months_since_last_birthday` always count. The model also turns off the split for a data-year input on one of the eight type and age variables written through `Simulation.set_input` or the holder’s `set_input` after the dataset loads. The dataset's own columns can pin those variables without triggering this check. The first detected type or age cause disables the supplied split and is named in a `StatePensionSplitIgnoredWarning` once per simulation and data year for the reform reason. A component override in the calculation period takes precedence and has its own warning once per simulation and data year. In the data year, at current law, State Pension does not move. Each component now reads a type's rate only where someone has that type, so new and additional State Pension before 2016 no longer need a new State Pension rate, and no component needs September CPI in the data year.

  Check State Pension component overrides using Core's exact branch and storage lookup, including disk-backed overrides. Detect changes in split applicability that would leave stale components, and refresh calculations after deleting an input or storing a detected data-year type or age input on a branch through the simulation API. Undetected retyping still refuses infeasible pairs and explains how to resolve the refusal. A pair that still fits can apply without a warning.


## [3.3.2] - 2026-12-11

### Fixed

- Limit counted-once guard failure messages to validated public identifiers and counts large enough to publish.


## [3.3.1] - 2026-12-11

### Fixed

- Applied both CPS marriage tax reforms when parameters switch both on, instead of failing to build the simulation.


## [3.3.0] - 2026-12-11

### Added

- Tests that evidence supplied after a calculation reaches current education and the maintenance loan proxies.

### Changed

- Allow the Aggregate impact job three hours before it times out.

### Fixed

- - Give children and couples who cannot share a bedroom because of disability their own bedrooms in the LHA size criteria (UC Regs 2013 Sch 4 para 12(6), (6A), (8), (9)(c)-(d); HB Regs 2006 and HB (SPC) Regs 2006 reg 13D(3)(za), (zb), (ba)), with the new input `cannot_reasonably_share_bedroom_due_to_disability`. A child under 16 on the DLA care component at the middle or highest rate who cannot reasonably share is left out of the children's pairing and has a room of their own, so a room is added only where the child would otherwise share. A couple one of whom cannot share (on attendance allowance, armed forces independence payment, DLA care at the middle or highest rate or PIP daily living; attendance allowance only at the higher rate before 27 January 2025) has a bedroom each: for Universal Credit the renter's couple when both members are claimants, since a member who claims as a single person (UC Regs 2013 reg 3(3)), including a claimant over pension age on the SI 2014/1230 reg 60A route, has no joint renter (Sch 4 para 1(2)); for Housing Benefit any couple of occupiers. Housing Benefit allows these bedrooms only where the dwelling has them (`num_bedrooms`; assumed where not reported). In force from 4 December 2013 (children) and 1 April 2017 (couples).


## [3.2.1] - 2026-12-11

### Changed

- Note in `fiscal_partition.yaml` that the property transaction tax heads cover their OBR row only in part: no head measures the annual tax on enveloped dwellings, and land transaction tax and land and buildings transaction tax paid by companies are not allocated to households.


## [3.2.0] - 2026-12-11

### Fixed

- Fixed `hf://` dataset URLs whose file sits in a folder or whose revision contains `/`: the owner and repository are now read from the first two parts of the URL through policyengine-core's `parse_hf_url`, instead of from the last three parts. A URL that names no file, or a Hugging Face dataset repository (`hf://datasets/...`), is now refused with an error before any download.

### Removed

- Removed `Simulation.compare` and `Microsimulation.compare`. Nothing called them, `Microsimulation.compare` failed without a variable list, and `change_only` dropped variables whose values fell; build the comparison from `calculate_dataframe` on each simulation instead.


## [3.1.0] - 2026-12-11

### Removed

- Removed `Simulation.calculate_all` and the code kept for policyengine-core releases older than the required release. To export a simulation's inputs, use `UKSingleYearDataset.from_simulation`; for calculated values, use `calculate_dataframe`. `Simulation.calculate` now requires a variable name; a call without one used to fail with a `TypeError` about a missing `year`.


## [3.0.1] - 2026-12-10

### Changed

- Require policyengine-core 3.43.0 or later and lock it; 3.43.0 is the one core version the stored-draw tests qualify.

### Fixed

- Capital gains projection metadata keeps the record of an input calculated from its default when policyengine-core leaves that default uncached. As when core stored the default, the record ends when that year's calculated value is deleted, reset or dropped, or an earlier input supersedes it, and a simulation built from a situation keeps no default record from its input snapshot.
- Stored-draw tests no longer rely on a root default cache that policyengine-core 3.34.10 stopped writing, and the stored-draw check says it supports memory storage only.
- Traced calculations that reach an excise duty no longer fail on policyengine-core's tracing view of a parameter node.


## [3.0.0] - 2026-12-10

### Breaking changes

- Building a simulation from a UK dataset or a policyengine-core dataset file now raises `UKDatasetContractError` (a `ValueError`) when an identifier column (`person_id`, `person_benunit_id`, `person_household_id`, `benunit_id` or `household_id`) holds text, bytes, booleans, missing values, NaN, infinities, fractions or numbers outside the signed 64-bit integer range (an unsigned 64-bit integer column may hold any of its values); when `person_id`, `benunit_id` or `household_id` repeats a value, or two of its values become the same 32-bit integer; when a link column has a different length from `person_id`, or a person's benefit unit or household names none of that year's; and when a later year of a multi-year dataset lacks an identifier column or holds other people, benefit units, households or memberships than its first year. `apply_uprating`, `reset_growthfactor_uprating`, `normalized_dataset` and `subsample_dataset` raise it for the same multi-year datasets, and `filter_dataset` also raises it for a `household_id` that is not a whole number naming a household of that year, where it returned an empty extract. Identifiers outside the 32-bit range that stay distinct still load with an `EntityIdWarning`, and the simulation stores each as its low 32 bits, a float identifier as the integer it equals, where it stored a float outside the range by platform. The loader, uprating, the frozen-assumptions reset, ISA normalisation and subsampling now match each year's rows to the first year's by exact identifier, so a later year listed in another order no longer gives people and households each other's values. Loading a `UKMultiYearDataset` leaves the caller's dataset as it was: the loader encodes text enum columns in its own copy, which `sim.dataset` holds, where it encoded an additive dataset's tables in place.


## [2.182.0] - 2026-12-06

### Added

- Model Wales's £100 Household Energy Payment Scheme in 2026-27 for Council Tax bands A to D and Council Tax Reduction recipients in any band.


## [2.181.0] - 2026-12-01

### Added

- Model Scottish Budget options for property income tax, household energy support and council tax, and add Scottish disability, family and winter benefits.


## [2.180.2] - 2026-11-25

### Fixed

- The Childcare Offer for Wales income test now counts only the claimant's and partner's income-related ESA and income-based JSA towards a parent's gross income, not an award that another member of the benefit unit claims in their own right. New tests check that only the applicant's or partner's own income-related ESA gives a single applicant under 25 the higher council tax reduction personal allowance in Scotland and Wales. New tests check that the Housing Benefit and council tax reduction non-dependant exemptions for Income Support, income-based JSA and income-related ESA go only to the person the award is payable to, and that another member's award leaves a non-dependant couple banded on its own income.


## [2.180.1] - 2026-11-25

### Fixed

- The rules for `is_claimant_or_partner` now appear in its variable metadata, not only in the class docstring.
- Label the contributory (New Style) JSA rate parameters correctly: the 18 to 24 rate no longer says income-based, and the other rate applies at 25 or over. Council Tax Reduction take-up now points to its tracking issue and says that an override only changes awards where the local scheme is simulated.


## [2.180.0] - 2026-11-24

### Added

- Add `would_claim_uc_housing_costs_element`, a benefit unit input that defaults to true and gates `uc_housing_costs_element`, so a dataset can represent a Universal Credit award that carries no housing costs element for a family that rents; such an award gets the higher work allowance.

### Fixed

- The model now takes the rent, less the prescribed deduction for meals, as the Housing Benefit eligible rent of a private renter in a houseboat, caravan or mobile home, instead of capping it at the Local Housing Allowance (SI 2006/213 and SI 2006/214 reg 13C(5)(d)(i); SR 2006/405 and SR 2006/406 reg 14C(5)(d)(i)). By default `LHA_eligible` returns false where the household's recorded `accommodation_type` is `MOBILE`. `housing_benefit_eligible` reads `benunit_is_renting` in place of `LHA_eligible`, so these families stay eligible, and a supplied `LHA_eligible` now selects the eligible-rent calculation without changing eligibility. The model has no rent officer's rent amount, so it can overstate their Housing Benefit.


## [2.179.4] - 2026-11-24

### Changed

- Document that Microcosm UK datasets built from microcosm#1550 on carry PIP daily-living and mobility points, so a reform to the PIP point thresholds can move people in microsimulation on them; the Enhanced FRS still stores categories.
- Spread the Python tests across ten CI shards instead of eight, so each job has more room under its 90-minute limit.

### Fixed

- The Universal Credit education protection for a claimant moved off legacy benefits (SI 2014/1230 reg. 60(1); SR 2016/226 reg. 61(1) in Northern Ireland) now needs a full-time course that reg. 12(2) of the Universal Credit Regulations 2013 (in Northern Ireland, of the Universal Credit Regulations (Northern Ireland) 2016) covers: advanced education, or a course with a student loan or grant for maintenance. A young person whom an existing benefit kept outside the qualifying young person definition on the migration day (SI 2014/1230 reg. 28; SR 2016/226 reg. 29), and who was on another full-time course, met the condition that day. The protection doesn't reach them, and the model no longer pays them Universal Credit through it.


## [2.179.3] - 2026-11-19

### Changed

- Updated the labour supply parameter-read test and the uprating cache test so they pass when policyengine-core builds parameter-node children on first read.


## [2.179.2] - 2026-11-18

### Fixed

- Excluded from the Universal Credit qualifying young person test a person who reports their own income-related ESA, income-based JSA, Income Support, Housing Benefit, Child Tax Credit or Working Tax Credit in a year the model pays that benefit, unless the model's legacy closure, or for a claimant or partner the family's Universal Credit claim, has ended the award on that report or a reform neutralises it, and a claimant or partner on the couple's tax credit award (SI 2014/1230 reg. 28). The Universal Credit education condition reads that test as it stands on the first day of a claimant's Universal Credit award, while a Housing Benefit award (in Northern Ireland, a rent rebate or allowance) or an income-related ESA award the claim ends still runs, and reads every reported existing benefit for the migration day's reg. 60(1) protection. Scotland's working-age Council Tax Reduction reads the Universal Credit qualifying young person test, so it leaves the same young persons out of the applicant's family (SSI 2021/249 reg. 6(1), read with SI 2014/1230 reg. 28(b)). The supplied input `housing_benefit_report_is_rate_rebate_only` marks a Northern Ireland report that covers only a rate rebate, which the claim ends the day before the award (SR 2016/226 reg. 6(2)).


## [2.179.1] - 2026-11-16

### Fixed

- The search for the least-tax share of reliefs and allowances now applies the Marriage Allowance rate test at the statutory limits, instead of with room below them (about 3.9p near the £37,700 basic rate limit), so a recipient whose only qualifying share leaves income at a limit gets the reduction. The search keeps the room where float32 could hold income entered over a limit at the limit: where an amount the test reads reaches £65,536, or where the model cannot bound the float32 error in the amounts behind it, such as pay before expenses, under the least amount the entries can sit over a limit. An amount supplied as an input in place of its formula, such as pay set through Simulation.set_input or in a YAML test, counts as an entry: the model bounds that amount's own float32 error, with no bound from £131,072, and does not read the amounts its formula would.


## [2.179.0] - 2026-11-14

### Added

- Simulations read three new stored inputs, `uc_new_claimant_health_element_draw`, `pip_phase_in_draw` and `would_claim_student_loan`, in Universal Credit rebalancing, the PIP phase-in scenario and student loan uprating when a dataset supplies them, and keep their own seeded draws when it does not.


## [2.178.8] - 2026-11-13

### Fixed

- The model now deducts from Council Tax Reduction income only the income tax and National Insurance each scheme allows: in Scotland's working-age scheme the extra tax earnings cause and the notional tax on self-employed profit, and in the pensioner schemes of England, Wales and Scotland that same earnings tax, the tax on the other counted income and the notional tax on profit, with no tax on savings, dividends, rent from property or the Scottish Carer Supplement, and no High Income Child Benefit Charge, where earnings do not raise them.


## [2.178.7] - 2026-11-13

### Fixed

- The LHA size criteria now count other families' children, give foster children no bedroom of their own and add the foster-parent, adopter and overnight-care bedrooms (UC Regs 2013 Sch 4 paras 9-12 and 29(9A); HB Regs 2006 reg 13D(3)-(3B)), with new inputs for adoption placements, foster parents between placements, non-resident overnight carers and adopters who are a foster parent or close relative of the child (UC reg 89(3)(a)). Housing Benefit counts a child placed with a non-dependant, boarder or lodger in the claimant's size criteria (reg 21(3) names only the claimant or partner), and the legacy household, Income Support (Sch 1B paras 2 and 2A) and Tax-Free Childcare leave out a child placed for adoption. A Universal Credit renter whose claim counts a non-dependant from another family, such as a sharer's foster child aged 16 or 17 who is not a qualifying young person, no longer gets the shared accommodation rate (Sch 4 para 28(4)).


## [2.178.6] - 2026-11-12

### Fixed

- Included the VAT effect of road fuel duty reforms without grossing up the additional household VAT or double-counting VAT already embedded in consumption.


## [2.178.5] - 2026-11-12

### Fixed

- Tested that Pension Credit, Child Benefit and Child Tax Credit each stop counting a young person who receives Income Support in their own right as a qualifying young person, and Universal Credit does not (SPC Regs 2002 reg. 4A(5); Child Benefit (General) Regulations 2006 reg. 8(2)(a); CTC Regs 2002 reg. 5(4)(c); UC Regs 2013 reg. 5(5)), in the baseline and under reforms that remove Income Support. Pension Credit and Child Tax Credit read the benefit unit's calculated Income Support for whichever of the claimant and partner receives it, so a reform that pays no Income Support ends the exclusion for that person; Child Benefit reads the young person's own report while Income Support is in payment.


## [2.178.4] - 2026-11-12

### Changed

- The test suite fails on any new random draw, sampling call or hash of entity ids in the package. It lists today's draws in a ratchet and `Simulation.subsample`'s draw as a reviewed sampling tool.


## [2.178.3] - 2026-11-12

### Changed

- The CI shard durations table now comes from 11 November's logs, to keep Python shard 4/8 inside its 90-minute limit.

### Fixed

- Added the Child Benefit qualifying young person conditions for young people who have left education (Child Benefit (General) Regulations 2006 regs 4, 5 and 7), which the Housing Benefit, legacy benefit and Council Tax Reduction young persons follow: a 16-year-old counts until the 31 August after their 16th birthday, in any year that starts before it, two new inputs place the 20-week extension period and the terminal date, and the model pays no Child Benefit for a young person who qualifies only through the terminal date and works 24 hours or more a week (reg. 7(3)). A young person who reports their own Universal Credit, Employment and Support Allowance or income-based Jobseeker's Allowance, or their own Income Support while DWP pays it, is not one, on any route (reg. 8).
- Counted a 16-year-old who has left education as a Child Tax Credit qualifying young person until the 31 August after their 16th birthday, in any year that starts before it (Child Tax Credit Regulations 2002 reg. 4), and added an input for the 20 weeks after leaving while registered for work or training (reg. 5(3)(b)). Remunerative work of 24 hours a week ends both for a young person who has left education (reg. 5(4)(a)), and Income Support received by the young person ends every route (reg. 5(4)(c)).


## [2.178.2] - 2026-11-11

### Changed

- The enhanced disability premium property test now checks a Kingston upon Thames claimant whose highest-rate DLA care award carries £1,000 a year, below 52 times the top weekly rate.


## [2.178.1] - 2026-11-11

### Fixed

- The model now adds the disabled child premium and the enhanced disability premium to a pensioner's Council Tax Reduction applicable amount for each qualifying child or young person in England, Wales and Scotland, with each nation's armed forces independence payment routes by year.


## [2.178.0] - 2026-11-10

### Added

- Added inputs for the UK totals of the components of corporate_sector_wealth and consumption (uk_total_*), and policyengine_uk.utils.uk_totals.add_uk_totals to write them: where the data carries them, shareholding, consumption_shareholding and carbon tax's corporate part give each household its national share in any simulation of part of the UK, such as a region, an extract or one block of a build, and filter_dataset's extracts carry them.

### Fixed

- A household situation no longer takes the whole UK total of business rates, corporate Stamp Duty Land Tax, corporate land and the other amounts shared out by shareholding, consumption_shareholding or income decile; whatever its weight or axes, it takes no share unless one is set.

### Removed

- Removed the household financial net worth parameter (household.wealth.national_balance_sheet), whose only reader was the shareholding fallback for household situations.


## [2.177.9] - 2026-11-10

### Fixed

- The model now counts a carer's Universal Credit award with the carer element, where the award comes to at least one penny, when deciding the severe disability premium and the Pension Credit severe disability addition, and in Scotland's working-age council tax reduction it counts such an award for the carer premium from 1 April 2022 (#2120, #2124).


## [2.177.8] - 2026-11-10

### Changed

- `is_benefit_unit_non_dependant_for_universal_credit` now cites Universal Credit Regulations 2013 Sch 4 para 9(2)(b) and reg 3 for the partner of a renter who claims as a single person. Two Council Tax Reduction test comments now cite reg 9(1) of SI 2012/2885 beside reg 9(2)(a).

### Fixed

- Corrected Scottish income tax rates and limits for 2018-19 to 2021-22 to match Parliament's annual resolutions, including the 41% higher rate from 2018-19.


## [2.177.7] - 2026-11-10

### Fixed

- The model now sets the Personal Allowance, other allowances and trade loss relief against non-savings, savings and dividend income in the way that gives the least tax (ITA 2007 s. 25(2)), and from 2027-28 against other income before property, savings and dividend income (s. 25(3A)), where it previously always took them from non-savings income first. When it compares ways, it counts the Marriage Allowance tax reduction that each wins or loses (s. 55B(2)). Pension relief stays on non-savings income, and the income tax that Universal Credit deducts from earnings still follows the order non-savings, savings, dividends.


## [2.177.6] - 2026-11-10

### Fixed

- Pay the legacy enhanced disability premium for an award of enhanced PIP daily living or armed forces independence payment as well as the highest DLA care rate, and apply its State Pension Credit age limit. Count an award only where its amount is positive, and count an amount entered without its category when it reaches `52 × (top weekly rate − £1)`. Give four working-age Council Tax Reduction schemes their own lists. Scottish councils count attendance allowance at either rate from April 2023, and the Scottish Ministers removed the age limit from June 2022. Merton and Westminster count either PIP daily living rate and omit armed forces independence payment; Newham counts either PIP daily living rate and armed forces independence payment. In Kingston upon Thames the model keeps reading `is_enhanced_disabled_for_benefits`, with no age limit, until it can apply the council's own list.


## [2.177.5] - 2026-11-10

### Fixed

- The model no longer pays income-related ESA to a claimant who has reached pensionable age, or to a couple that would get State Pension Credit without that award, whether the model's formulas, an input or a reform set that Pension Credit, and it pays no Pension Credit to a couple while it pays the couple income-related ESA (Welfare Reform Act 2007 s.1(3)(c) and Sch 1 para 6(1)(c) and (d)).


## [2.177.4] - 2026-11-09

### Changed

- Run the tests that need the dataset in their own CI shard, with one worker, so the other seven shards no longer build simulations of the whole dataset.
- Require policyengine-core 3.34.9 or later. From that release, an input set on a variable that a reform has neutralised has no effect, as core documents, so a reform that restores the variable reads the input supplied before neutralisation.

### Fixed

- The real income variables now price to the year in gov.simulation.price_base_year (2026) instead of the year the simulation runs, and inflation_adjustment_ahc uses one price index on both sides of its ratio.


## [2.177.3] - 2026-11-09

### Fixed

- Pay Carer's Allowance and Carer Support Payment, and count a carer for the Universal Credit carer element, on caring hours only where the new input `cares_for_severely_disabled_person` says the person cared for gets a qualifying disability benefit; it defaults to true, so results change only where a calculation sets it false.
- The student loan repayment formula now charges Plan 5 borrowers nothing before 6 April 2026, as SI 2009/470 reg. 15(2BA) requires.


## [2.177.2] - 2026-11-09

### Fixed

- The model now reports Scottish tax bands from 2017-18 using Scottish limits for non-savings, non-dividend income and UK limits for savings and dividends, and tests the Marriage Allowance income conditions directly under ITA 2007 s. 55B(2)(b) and (ba), allowing income at a rate limit and savings at a permitted nil rate. It gives the Marriage Allowance recipient a Step 6 tax reduction of the basic rate, or the Scottish basic rate, on the transferable amount (s. 55B(1) and (3)), in place of a deduction from taxable income. A reduction larger than the tax on earnings now also comes off the tax the Welsh working-age Council Tax Reduction route disregards on pensions and benefits.
- The aggregate checker reports non-finite baseline values as blocking failures and continues checking readable households.
- Pay the Scottish Carer Supplement for each award week in which Carer Support Payment is payable, up to 52 a year, counting the weeks from the larger of the payment and the entitlement before the overlapping-benefit reduction, so a carer paid 13 weeks of Carer Support Payment after moving to England gets £152.10 of supplement in 2026-27 rather than £608.40.
- The model now dates the main residential rates in s. 55(1B) Table A from 4 December 2014, first-time buyers' relief from 22 November 2017, the higher rates for additional dwellings from 1 April 2016 and the 2016 non-residential rates from 17 March 2016. Before 17 March 2016 it computes SDLT on a non-residential purchase as one percentage of the whole price. It computes SDLT on purchases in Wales until 31 March 2018 and Land Transaction Tax from 1 April 2018.
- Scottish working-age Council Tax Reduction counts Carer Support Payment after the overlapping-benefit reduction, so a carer whose contributory ESA or another overlapping benefit reduces it to nil has none counted.


## [2.177.1] - 2026-11-09

### Changed

- Document that state_pension_reported is the weekly State Pension times 52, the weeks the State Pension components read it back at, and test the route from a survey's weekly amount to Income Tax under the Pension Tax Allowance.

### Fixed

- - Model the 25p a week State Pension age addition at 80 (SSCBA 1992 s.79) for basic State Pension recipients, never uprated, and take it out of the reported amount before the flat-rate and additional pension split.


## [2.177.0] - 2026-11-09

### Added

- Added property tests for VAT grossing (the routing between the survey coverage and the deprecated combined factor, including the closeness band, and VAT as the statutory liability over the shipped product, times one minus private school fees' share of VAT receipts, on a vector of households), a test that the model grosses 2024 by the same product as later years, and a record of how the coverage of 0.67 performed on the Microcosm UK cuts `6cba5d71` and `a133f37a`, which followed `f9d1922c` (#2633).

### Changed

- Re-derived the survey VAT consumption coverage (`gov.simulation.vat.survey_consumption_coverage`) on the certified Microcosm UK 2024-25 national cut `a6299504` and moved it from 0.67 to 0.69: on that cut, 2024-25 total `vat` comes to £176.06bn at 0.67, 3.0% above OBR receipts of £170.994bn, and £171.02bn at 0.69, 0.02% above. Moved the deprecated combined factor `gov.simulation.microdata_vat_coverage` to the new product, 0.483.


## [2.176.3] - 2026-11-09

### Fixed

- `Simulation.subsample()` no longer raises `TypeError` about a missing `dataset` argument: it keeps a weighted sample of households with every supplied weight total unchanged, and replaces the baseline and `dataset` with copies holding the same households. It keeps the stored inputs and model values of neutralised variables for the sampled records.
- `supplied_input` and `supplied_input_periods` no longer count a value cached over a supplied input as supplied, and read an input stored on disk from disk when a value is cached over it in memory (#2307).


## [2.176.2] - 2026-11-09

### Fixed

- The model now calculates Housing Benefit and national Council Tax Reduction non-dependant deductions under each scheme's rules. Bands include their lower edge. For a non-exempt non-dependant outside remunerative work, including someone on Income Support, income-based JSA or income-related ESA, the council deducts the lowest amount whatever their income. The council bands a couple on its joint gross income plus the family's awards, counting Universal Credit after the benefit cap and before debt deductions, and normally makes one deduction, the higher. Under Wales's working-age scheme, it deducts both members' amounts when their own Universal Credit award assesses either member. It deducts separately for each other adult. The model counts other investment income, ISA interest and ISA dividends in gross income, and treats a self-employment or property loss as nil. Councils apply the claimant and non-dependant exemptions, and for the Universal Credit exemption the model reads Universal Credit's own calculation of earned income. The model gives the England pensioner, Scottish and Welsh Council Tax Reduction schemes their own scales from 2013-14, and follows each jointly liable applicant's own scheme. For the Universal Credit benefit cap, the model now totals welfare benefits without Housing Benefit (`uc_benefit_cap_welfare_benefits`). A caller who supplies the combined total, `benefit_cap_welfare_benefits`, must also supply `housing_benefit_pre_benefit_cap` or `uc_benefit_cap_welfare_benefits` for every benefit unit; otherwise the model raises `ValueError` when it calculates the Universal Credit cap.
- Give each member of the benefit unit aged 16 or over who is not the claimant or partner a bedroom in the Universal Credit LHA size criteria (UC Regs 2013 Sch 4 para 10(1)(b) and (c)), except a qualifying young person no one is responsible for (para 9(2)(g)) and a household head who does not claim and is not a qualifying young person the renter is responsible for, whom the formula treats as liable for the rent (para 9(2)(d)). The bedroom reads the definition that the housing cost contribution uses (is_benefit_unit_non_dependant_for_universal_credit), and the claim that bears an in-unit non-dependant's contribution has their bedroom.
- - Charge Universal Credit, Housing Benefit and national Council Tax Reduction non-dependant deductions for members of the claimant's own benefit unit who are not the claimant, partner or a child or young person, such as an adult son (UC Regs 2013 Sch 4 para 9; HB Regs 2006 and HB (SPC) Regs 2006 reg 3; SI 2012/2885 reg 9 and the Welsh and Scottish equivalents). Housing Benefit and Council Tax Reduction apportion every non-dependant between joint occupiers or jointly liable applicants, a lodger's adult son included, and a household head is never her own benefit unit's non-dependant. Apply the Universal Credit renter exemption from housing cost contributions (Sch 4 para 15) where a claimant, not a partner whom reg 3(3) leaves out of the claim, is blind or receives a listed benefit, armed forces independence payment included (reg 2's attendance allowance), and give the para 16(2)(b) Pension Credit exemption only to the claimant or partner who receives it, so a pensioner's adult son is no longer exempt by her award.


## [2.176.1] - 2026-11-06

### Fixed

- Placed the 1 September following a qualifying young person's 19th birthday from their date of birth, for Universal Credit and Pension Credit (UC Regs 2013 reg. 5(1)(b); SPC Regs 2002 reg. 4A(1)(b)). The model now counts a 19-year-old in education for Universal Credit by default in household calculations, as the microdata already did, and applies the date to Pension Credit, which had no terminal date.


## [2.176.0] - 2026-11-06

### Added

- Model rent from boarders, lodgers and sub-tenants for the householder: rent-a-room relief in income tax, the £20 and board-and-lodging disregards in the legacy means tests (not Universal Credit), and no non-dependant deductions for a boarder or lodger and their partner, while a non-paying adult in their family stays a non-dependant. For Universal Credit, the model also leaves a boarder's or lodger's child or qualifying young person out of the householder's extended benefit unit, so they add no bedroom.


## [2.175.8] - 2026-11-06

### Fixed

- Give Scotland's working-age council tax reduction scheme and the Welsh rules for persons who are not pensioners their own route: Universal Credit claimants are means-tested under each country's Universal Credit rules (Wales against the Universal Credit maximum amount; Scotland counting only the child and childcare elements), Income Support, income-based JSA and income-related ESA passport to the maximum reduction, applicable amounts include each country's personal allowances, child amounts, family premium and disabled child premiums (2013-14 to 2026-27), and income follows the law (Child Benefit disregarded, earnings disregards, tariff income from capital, and childcare charges capped by the number of children with charges, which Scotland deducts after adding unearned income).


## [2.175.7] - 2026-11-05

### Fixed

- The aggregate checker fails an infinite or NaN response on every counted-once check, says which failures rest on such a response or on a head it could not hold, judges as usual every household where the heads it holds stay finite, names two heads that turn NaN instead of stopping with an error, says when the base could not confirm a failure, and rejects a fiscal partition that puts a colon in a name it writes into a check id or scope.
- The documentation site now publishes nine programme and validation notebooks it left out, among them Housing Benefit and the childcare entitlements, and lists the gambling duties page. Links on three pages reach their targets, and the model baseline page pins its parameter links to a commit so each line anchor stays on the value it cites. Twelve parameter labels now spell LBTT, LTT, LHA and TV in capitals. The residential SDLT lease rent rates take the unit /1, and the programme registry names HMRC as the agency for Scottish income tax. The childcare examples now state the birth dates and school status behind their amounts, the student loan page describes each plan from the regulations and says Plan 5 carries no liability before 6 April 2026, and the Housing Benefit page gives the 1 July 2026 abolition date with its exceptions.
- The trading loss property test now holds Universal Credit's income tax and National Insurance deductions in respect of the trade at their with-loss values when it nets the loss off the profit. The test no longer fails when a loss exceeds the profit beside a private pension.


## [2.175.6] - 2026-11-05

### Fixed

- Dataset projection grows alcohol and tobacco quantity inputs with the OBR's forecasts of clearances per person, using one index per product group. The model charges later duty rates on those projected quantities.


## [2.175.5] - 2026-11-05

### Fixed

- Add pensioner child amounts and family premiums to Council Tax Reduction in England, Scotland and Wales, and count a Scottish pensioner's whole capital over £10,000 in tariff income, as SSI 2012/319 reg 27(2) sets no ceiling.


## [2.175.4] - 2026-11-05

### Changed

- The NICs salary sacrifice cap, childcare hours and childcare income limit property tests build fewer simulations, with the same strategies, example counts and assertions.


## [2.175.3] - 2026-11-05

### Fixed

- Model income-related ESA payments up to the 2026 abolition dates and Universal Credit claims when a family's award starts to end. The model pays unsaved claims to 30 June 2026 in Great Britain and 30 September 2026 in Northern Ireland, using 86/365 and 178/365 of the 2026-27 year, and from 2027-28 moves each affected family off its legacy benefits. Users can preserve an award with the new appointee-saving input. A family in specified or temporary accommodation now keeps or can newly claim Housing Benefit for that rent beside a Universal Credit claim or DWP's move off legacy benefits, and Universal Credit leaves the rent out of its housing costs element.


## [2.175.2] - 2026-11-05

### Fixed

- PolicyEngine now includes the claimant's and partner's Maternity Allowance when it calculates the benefit cap on Universal Credit and Housing Benefit. It leaves a non-dependent adult's allowance out (#2784). Parliament lists the allowance among the welfare benefits whose total the Secretary of State may cap (Welfare Reform Act 2012 s.96(10)(i)).


## [2.175.1] - 2026-11-05

### Fixed

- The model now opens the reg 60A Universal Credit route on a legacy closure claim only when the claimant or partner reports Working Tax Credit, and the formula for the pension-age Council Tax Reduction test reads the same reports; a report by a child or another adult in the benefit unit no longer opens the route or makes the award a reg 60A award.


## [2.175.0] - 2026-11-05

### Added

- The budget totals `household_tax` and `household_benefits` now read their terms from the `budget` fields in `programs.yaml`, and `policyengine_uk.programs.budget_programs()` returns each term with its label, tax or benefit flag and group. Calculated values do not change.


## [2.174.8] - 2026-11-05

### Fixed

- Apply the £10,000 capital tariff threshold to Income Support, income-based JSA and income-related ESA claimants who live permanently in prescribed accommodation. Callers mark them with the new legacy_prescribed_accommodation_capital_exception input, which defaults to false.
- Assess a working-age Oxford Council Tax Reduction applicant who receives Universal Credit on the Appendix 3 income Oxford City Council sets from April 2026. The council adds DWP's net earned income, from which DWP deducts pension contributions in full, to the award before deductions for debts and other unearned income. It ignores £48.15 a week of each carer element and £84.46 a week of each disabled child element. The model counts as other income Child Benefit, child maintenance, the Scottish Carer Supplement and the other regular receipts the council does not ignore in Appendix 3. It leaves out interest, dividends, rent, Universal Credit's assumed yield from capital and the miscellaneous income it already counts in DWP's net earned income. The model had assessed these applicants on the income for applicants without Universal Credit, on which the council deducts only half of pension contributions and leaves out Child Benefit and child maintenance. Some of their reductions rise and some fall, a reform of Oxford's pension contribution share no longer moves them, and model years before 2026 keep their earlier results.


## [2.174.7] - 2026-11-04

### Changed

- Document why the model leaves out Great Britain's £200 Alternative Fuel Payment.

### Fixed

- The model applies the 2020–21 residential SDLT relief dates that Parliament set in the SDLT (Temporary Relief) Act 2020 and Finance Act 2021 s87. It uses a £500,000 nil band without first-time buyers' relief from 8 July 2020 to 30 June 2021, then a £250,000 nil band from 1 July to 30 September 2021. In model year 2021 it charges no SDLT on a main-home purchase up to £500,000. The model also dates the residential lease rent table to those periods and adds its £250,000 nil band from 23 September 2022 to 31 March 2025.
- Classified the Budget 2026 helper variables in the fiscal partition.
- Pay the 2022 £150 to Council Tax Reduction recipients in any council tax band in Scotland and Wales, as Scottish and Welsh councils did.
- The aggregate impact tool's `calibrate` command now refuses a reform when any result lacks a finite target change for a year, and names the reform and the year. It stopped with a bare `TypeError` on a withheld year, read past NaN and infinity in a later year, and ignored a year in the horizon that a result lacked.


## [2.174.6] - 2026-11-04

### Fixed

- Universal Credit deductions count a supplied latent deduction rate only where `uc_has_deduction` is true, as the rate's own formula does. Under a protected floor reform, the flag reads the award left after the benefit cap as the floor limits it.


## [2.174.5] - 2026-11-04

### Fixed

- Fix evidence reads a period after a quoted reproducer id as the end of the sentence, and its hint says to put an id in backticks when its name contains a comma or semicolon.


## [2.174.4] - 2026-11-04

### Fixed

- Benefit cap reduction now reports the amount the cap takes off the awards: the Universal Credit part is the regulation 81 amount up to the award (uc_benefit_cap_reduction_after_floor), not the gross regulation 81 amount, which can exceed it.


## [2.174.3] - 2026-11-04

### Fixed

- - Model the 25p a week State Pension age addition at 80 (SSCBA 1992 s.79) for basic State Pension recipients, never uprated, and take it out of the reported amount before the flat-rate and additional pension split.


## [2.174.2] - 2026-11-04

### Fixed

- Counted a 16-year-old outside education as a Universal Credit and Pension Credit qualifying young person until the 1 September following their 16th birthday (UC Regs 2013 reg. 5(1)(a); SPC Regs 2002 reg. 4A(1)(a)), in any year that starts before that date. Excluded young people reporting their own Universal Credit, income-related or contributory ESA, or income-based or contribution-based JSA from both statuses, and those receiving Income Support from Pension Credit's (UC Regs 2013 reg. 5(5); SPC Regs 2002 reg. 4A(5)).


## [2.174.1] - 2026-11-04

### Fixed

- Use the Universal Credit award before debt deductions when calculating working-age Council Tax Reduction in Merton, Kingston upon Thames, Newham and Westminster.


## [2.174.0] - 2026-11-04

### Added

- The OBR forecasts importer now writes national living wage growth from the EFO economy tables' national living wage table (Table 1.13). It reads the OBR's levels across the table's row of years, projects each estimate from the last national living wage rate in the minimum wage parameters as the model does, and writes growth that keeps each estimate's penny.

### Changed

- Bring the economic assumptions page into line with the uprating map, the rent and water projections and the October 2026 road fuel forecast.

### Fixed

- The model now counts each person's cash ISA and stocks and shares ISA balances in their own benefit unit for Universal Credit, Housing Benefit, Pension Credit, Income Support, income-based JSA and income-related ESA, so a lodger's or an adult child's ISA no longer adds to the main family's capital.
- When a caller sets an input for an earlier year after a calculation, recalculate the later years the default branch had grown, carried over or calculated from earlier inputs, as a named branch and a new simulation do.
- Count armed forces independence payment as attendance allowance in the Universal Credit housing cost contribution exemption, so the model deducts no contribution for a non-dependant who receives it.


## [2.173.4] - 2026-11-04

### Fixed

- The aggregate impact report's `small_target_change` condition now reads only the reform's own target, so a reform that moves another reform's target in fewer than 10 records keeps its costing and target change unless another condition withholds them.


## [2.173.3] - 2026-11-04

### Fixed

- Stop counting rent from property, and deducting tax on rent, interest and dividends, in the Income Support, Housing Benefit, Pension Credit and council tax reduction means tests, which treat income derived from capital as capital; count rent for letting part of the home less the £20 weekly sub-tenant disregard, except where a working-age council tax reduction applicant's income is the Universal Credit assessment. The residential finance-cost tax reduction now comes off the tax on property income. Council tax reduction now counts land and property other than the home as capital, at market value less 10% for the expenses of sale and less any debt secured on it; adds the national schemes' tariff income from capital (England for pensioners, Wales and Scotland); uses the Universal Credit assessment of capital for a working-age applicant with an award of Universal Credit, including one the benefit cap or deductions reduce to nil, where the scheme says so; and disregards the whole capital of an applicant on Income Support, income-based Jobseeker's Allowance or income-related Employment and Support Allowance in Wales, in Scotland before April 2022, and in the Kingston, Merton, Westminster and Oxford schemes. All four tests deduct the same income tax: the tax before the winter fuel payment charge, less the tax that rent, interest and dividends, and any Step 7 charge, would bear if nobody had earnings, so earnings carry the extra tax they cause. Council tax reduction counts the rent its own applicant and partner receive for letting part of the home: where a household head applies alone, it counts her rent and not the benefit unit's claimant's and partner's, and it counts her tariff income even when the claimant and partner receive Pension Credit. Each test floors at nil the sum of the deducted income tax over the members it counts, and Pension Credit first takes out the tax on self-employed profit that its notional tax replaces.


## [2.173.2] - 2026-11-04

### Fixed

- The model now applies the Universal Credit condition that a claimant is not receiving education, with its exceptions, to people a user or dataset flags with the new `is_in_full_time_education` input, and reads maintenance funding for non-advanced courses from the new `has_education_maintenance_funding` input.


## [2.173.1] - 2026-11-04

### Fixed

- The Cost of Living Payment amounts now read zero before 2022, so the model no longer pays them in 2015-16 to 2021-22. Following the Social Security (Additional Payments) Acts 2022 and 2023, the model now pays the means-tested payment to each benefit unit on Universal Credit, Pension Credit, income-based JSA, income-related ESA or Income Support, or on Child Tax Credit or Working Tax Credit alone (in 2022-23, with at least £26 of either credit), but not to one on Housing Benefit alone, and pays the £150 disability payment to each person on PIP, DLA, Attendance Allowance or Armed Forces Independence Payment.


## [2.173.0] - 2026-11-03

### Added

- Add `soc2020_major_group` and `soc2020_sub_major_group`, person enum inputs for the SOC 2020 major group (9 groups) and sub-major group (26 groups) of the person's main job, or of their last job if they are not in work, with NONE for none or unknown, so that datasets can carry occupation. `SOC2020_MAJOR_GROUP_CODES` and `SOC2020_SUB_MAJOR_GROUP_CODES`, beside the enums, give each member's SOC code. The FRS codes the major group; the sub-major group has to be imputed within it from a survey that codes it.

### Changed

- `sic_industry_division`'s label and documentation now say the division is the main job's, or the last job's for a person not in work, since the FRS asks the employment questions of everyone who has ever worked.


## [2.172.1] - 2026-11-03

### Fixed

- Housing Benefit reserves the Working Tax Credit income disregard before deducting childcare costs in historical tax-credit years, and settles it separately before and after the accommodation disregard starts under a reform that keeps tax credits.
- Housing Benefit helpers apply reform conditions when they rebuild the earnings, Working Tax Credit and accommodation disregards, the childcare deduction, its limit and applicable income.


## [2.172.0] - 2026-11-03

### Added

- Add `trading_allowance_claim_status`, a person input saying whether the input data's self-employment profit already deducts the trading allowance (claimant), deducts actual expenses above it (non-claimant), or is unknown (the default, which keeps the current treatment), so that changes to the allowance, such as the Budget 2026 raise to £3,000, reach the traders who already claim it. Add `gov.simulation.trading_allowance_claimant_expense_share`, which sets claimants' unknown expenses, by default so that a cut adds nothing to their taxable profit (a lower bound).

### Changed

- Raise the time limit of the Python test shards from 75 to 90 minutes: on 1 November shards took up to 75 minutes on slower runners and were cancelled with no test failing.


## [2.171.1] - 2026-11-03

### Fixed

- Economic assumption indices now end where the growth series end (2074) instead of at 2039, so the State Pension, tax thresholds, benefit rates and every input grown by an index keep moving after 2039 rather than freezing at their 2039 level.


## [2.171.0] - 2026-11-02

### Added

- The aggregate impact report now records why it withholds a standard reform's costing and target change in a year. For each withheld year, `withheld_because` names every condition that holds (`suppressed_component_changed`, `small_component_left`, `small_balance_change`, `small_target_change` or `no_baseline`) and the component or variable it holds for, in `result.json` and in the long-format report that qualification reads. The pull request comment lists the reasons under the reform costings. No reason gives a count or an amount.

### Changed

- Test statutory paternity pay as wages at every pension contribution level, and share the cloned tax-benefit system in the UC work-related groups property tests.
- Spread the Python tests across seven shards to reduce the work per job.

### Fixed

- Keep the household ISA totals a dataset stores after the years it holds, grown like the person balances they sum, so means-tested capital no longer drops by those holdings from 2033.


## [2.170.4] - 2026-11-02

### Fixed

- Projected the sixteen gambling duty inputs per person from HMRC's 2025-26 receipts and the OBR's October 2026 betting and gaming forecast (receipts Table 4.10), divided by the rates the model charges and by population growth. The inputs no longer stay at their 2024-25 cash level, their weighted totals follow each duty's base as household weights grow with population, and the 2026 and 2027 remote gambling rate rises and the 2027 higher-stake machine rate rise apply once.


## [2.170.3] - 2026-11-02

### Fixed

- The aggregate checker detects movement in undeclared tax heads independently of their baseline levels, and counts an infinite or NaN response as movement.


## [2.170.2] - 2026-11-02

### Fixed

- The programme registry identifies the correct responsible bodies and nations for Scottish income tax, tax credits, the Energy Price Guarantee, Council Tax, Council Tax Reduction and Winter Fuel Payment.


## [2.170.1] - 2026-11-02

### Fixed

- Round projected State Pension weekly rates as each Up-rating Order does. Each April the model now raises the previous year's full new State Pension and basic State Pension rates by the triple lock and rounds them to the nearest 5p (`gov.dwp.state_pension.weekly_rate_rounding`). It used to multiply the last published rate by the index's growth and leave the product unrounded. On the October 2026 forecast the full new State Pension becomes £250.70, £259.20 and £265.70 a week in 2027-28 to 2029-30 (from £250.71, £259.24 and £265.72). The Pension Tax Allowance threshold, 52 weeks of that rate, moves to £13,036.40 in 2027-28, the figure in HM Treasury's explainer, and in 2028-29 the full allowance falls from £183 to £182. The model no longer rounds the triple lock index to five decimal places.


## [2.170.0] - 2026-10-31

### Added

- Add the Household Energy Payment announced at Budget 2026: £100 in 2026-27 for households in council tax bands A to D in England, counted in household benefits, government spending and HBAI income (as HBAI counted the 2022 Council Tax Rebate).
- Add the Pension Tax Allowance announced at Budget 2026: from 6 April 2027 to 5 April 2030, people over State Pension age (or reaching it within the tax year) get a non-refundable Income Tax reduction of 20% of the full new State Pension above the Personal Allowance, rounded up to the pound (£94 in 2027-28), tapered by £1 for every £3 of total income above the full new State Pension (52 weeks at the weekly rate, so it follows any change to that rate). Universal Credit's deduction for tax on earnings sees it.

### Changed

- Replace the cliff edge at the Carer's Allowance earnings limit with the 100% taper that Budget 2026 announced, in England and Wales: the weekly allowance falls by £1 for each £1 of weekly earnings above the limit. The taper starts within 2030-31; until DWP confirms the date the model starts it on 6 October 2030, so 2030-31 carries 182 of its 365 days. In that year the weeks before the taper and the weeks under it each get their own couple restriction and overlapping-benefit reduction, so State Pension reduces the allowance only in the weeks the allowance pays for. A couple caring for the same person elect which of them has the allowance, and the model gives it to the partner with the larger award (before, it preferred the benefit-unit head), so the taper never leaves a couple with less than the cliff edge did, and one partner has the award for the year: where the two have the same award for some weeks, the couple elect the one with the larger award over the year. An amount before the couple restriction or the overlap rule that an input supplies, or that a reform neutralizes, calculates with a formula of its own or otherwise changes, reaches the payment with the whole year's treatment for the stages after it, even where it equals the model's. The payment ignores the stage before the couple restriction wherever an input supplies, or a reform calculates, the amount before overlap. A mask that takes away a fraction of a penny counts as a change, since the couple restriction chooses only among partners with an award. A payment of less than half a penny for the year is nil.
- Extend the temporary zero rate of VAT on domestic electricity to 30 June 2027, and apply it in Northern Ireland from 1 April 2027, as announced at Budget 2026.
- Keep the 5p fuel duty cut, and the proportionate cut for LPG and natural gas, to 1 July 2027, as announced at Budget 2026. On that date petrol and diesel rise to the OBR's forecast of 60.59p (57.95p uprated by RPI growth to 2027 Q1), and LPG and natural gas return to their full rates with the same uprating, at the rates HM Treasury publishes (natural gas 25.82p a kilogram); all three then rise by RPI each 1 April from 2028.
- Raise the savings and property income rates to 24%, 44% and 49% from 6 April 2027 (Budget 2026).
- Raise the trading allowance to £3,000 from 6 April 2027 (Budget 2026).


## [2.169.0] - 2026-10-31

### Added

- Added Northern Ireland's £200 Alternative Fuel Payment (`ebr_alternative_fuel_payment`), paid with the £400 Energy Bills Support Scheme amount in January 2023, so a Northern Ireland household's Energy Bills Rebate totals the £600 the December 2022 direction set.

### Fixed

- Stopped paying the 2022 £150 Council Tax Rebate in Northern Ireland, which levies domestic rates rather than council tax and had no rebate. The enhanced FRS gives every Northern Ireland household band A, so the model had paid it to all of them.


## [2.168.1] - 2026-10-31

### Changed

- Project household electricity and gas spending with retail energy price indices instead of headline CPI. The indices follow the ONS CPI electricity, gas and solid fuel indices to the latest month and the OBR's utilities inflation forecast after it, and leave out the electricity VAT cut and its extension, so a VAT reform no longer moves projected spending.


## [2.168.0] - 2026-10-31

### Added

- Add the April 2027 minimum wage rates Budget 2026 announced (paragraph 6.128): £13.21 for the national living wage, £11.27 for ages 18 to 20, and £8.31 for ages 16 to 17 and apprentices. The projection by earnings growth now starts from them.

### Fixed

- Project the minimum wage rates, including the national living wage, after the last rate set by the OBR's national living wage forecast (EFO economy Table 1.13) and average earnings growth after it, so the Universal Credit benefit cap earnings exception, the minimum income floor, ESA permitted work, the childcare earnings tests and the Carer's Allowance earnings limit rise with them instead of holding April 2026 rates. A reform that sets a minimum wage rate from some year onwards now holds that rate flat against a rising baseline, where before it was an uplift on a flat one.


## [2.167.0] - 2026-10-31

### Added

- Machine Games Duty charges the new `machine_games_standard_rate_higher_stake_net_takings` input, the part of standard-rate takings from machines with a maximum charge to play above £1 or a maximum prize above £100, at the higher rate of 25% from 1 April 2027 (Budget 2026, OOTLAR paragraph 1.50). The dated parameter `gov.hmrc.gambling_duty.machine_games.higher_stake_machines_at_higher_rate` switches the change on.


## [2.166.1] - 2026-10-31

### Changed

- The YAML test run releases each case's simulation and its file's reformed systems once they have run, so its peak memory falls from 16.1 GiB to 1.65 GiB and CI's YAML job finishes well within its time limit.

### Fixed

- Applied Housing Benefit accommodation earnings disregards from their statutory commencement within the first fiscal year, calculating awards before combining date segments.
- Fixed `Simulation.build_from_populations` with another simulation's populations: the simulation, its clones and its branches now treat the values that simulation supplied as supplied and the values the model set itself as the model's, record inputs set afterwards, and calculate again the values that simulation calculated or this one cached for the replaced populations.


## [2.166.0] - 2026-10-30

### Fixed

- - Limited Income Tax reductions to the tax calculated at Step 5, so they no longer offset the High Income Child Benefit Charge or the pension annual allowance charge added at Step 7 (ITA 2007 ss. 23, 29 and 30). The married couple's allowance reduction is no longer capped at the Step 5 tax plus the High Income Child Benefit Charge. The Step 5 components, Step 6 reductions and Step 7 charges are now separate parameter lists: `step_5_tax_components`, `step_6_tax_reductions` and `step_7_additional_tax` replace `income_tax_additions` and `income_tax_subtractions`.

### Removed

- - Removed the `gov.hmrc.income_tax.income_tax_additions` and `gov.hmrc.income_tax.income_tax_subtractions` parameter lists. Use `step_5_tax_components` and `step_7_additional_tax` for the first, and `step_6_tax_reductions` for the second.


## [2.165.3] - 2026-10-30

### Fixed

- Counted the 2022 Energy Bills Rebate (the Energy Bills Support Scheme credit and the £150 Council Tax Rebate) in HBAI household net income as miscellaneous income, as DWP's HBAI does, and paid the one-off Council Tax Rebate in 2022-23 only rather than again in 2023-24.
- Applied the trading allowance to income not otherwise charged (ITTOIA 2005 Part 5 Chapter 8), sharing one allowance with trade receipts, through a new optional `income_not_otherwise_charged` input that defaults to zero. Means tests and gross income bases now read `miscellaneous_income_before_trading_allowance`, so the income tax relief does not reach them.


## [2.165.2] - 2026-10-30

### Changed

- Datasets can declare that their savings income was calibrated to grow by the OBR's savings income forecast per person from 2022-23 to 2025-26 (October 2026 EFO, Table 4.5), in the H5 root attribute `policyengine_uk.savings_income_projection`. Dataset projection then grows savings interest, other investment income, interest on cash held in non-cash ISAs and, in datasets on the additive ISA contract, ISA interest by that series in those years and by GDP per head in other years. Datasets on the legacy gross ISA contract grow gross interest and hold its ISA part flat, as before. Datasets that declare nothing project exactly as before, by GDP per head in every year.


## [2.165.1] - 2026-10-30

### Fixed

- A family no longer takes a Universal Credit award worth less than the Tax-Free Childcare the award would end: it keeps Tax-Free Childcare instead (`forgoes_universal_credit_for_tax_free_childcare`, #2689). The comparison counts the Scottish Child Payment that an award brings in Scotland. No debt deduction comes out of an award that only a reform creates (`uc_award_carries_deductions`), whether the reform is applied when the simulation is built, by `apply_reform`, or by a simulation modifier followed by `drop_computed_arrays`; this is an assumption that slightly raises the cost of reforms that widen Universal Credit. Together these stop a cut in the Universal Credit taper from leaving families worse off (#2753).


## [2.165.0] - 2026-10-29

### Added

- Added the company car and car fuel benefits in kind from 2020-21 (ITEPA 2003 ss. 120 to 152), with the s. 139 appropriate percentages to 2029-30, person inputs for the company car, and Class 1A NICs on both benefits in `ni_employer` and `total_national_insurance`; the benefits are taxed through `taxable_employment_income` and kept out of Class 1 earnings, means-tested earnings and student loan repayment income, and the `company_car_tax_rise_2030` scenario applies Budget 2026's one-point rise for 2030-31.


## [2.164.4] - 2026-10-29

### Fixed

- Count `other_investment_income` (National Savings, gilt and other securities interest, and trust interest) in `capital_income`, as market and HBAI income now do. Nothing reads `capital_income`, so income tax, benefits and the other income measures are unchanged.


## [2.164.3] - 2026-10-29

### Fixed

- Count `other_investment_income` in `market_income`, `household_market_income` and `hbai_household_net_income`. Income tax already charged it as savings income, so household net income carried the tax on it without the income.


## [2.164.2] - 2026-10-29

### Fixed

- The property allowance election (`uses_property_allowance`) now compares routes in a branch holding only the households where someone has a choice, so its cost follows those households rather than the whole population. Every election is unchanged. A branch holding only some households (`utils.household_subset`) takes `months_since_last_birthday` and the labour supply response (`employment_income_behavioral_response`) from the whole population.


## [2.164.1] - 2026-10-29

### Changed

- Update the economic assumptions to the OBR's October 2026 Economic and fiscal outlook, including its revised 2025 outturn and its new 2031 forecast, with a smooth join to the long-run paths from 2032. Population to 2031-32 is the OBR's October forecast, read from its economy tables; it grows more slowly than the March forecast, so household weights are about 0.7% lower by 2030-31. Bank Rate, which caps Plan 1 and Plan 4 student loan interest, is the calendar-year average from the October economy Table 1.9 in every year, so 2026-2031 follow the OBR's market path. The regulated rail fare indices rise by July 2026 RPI plus 1 point in 2027 and by the October RPI forecast plus 1 point to 2031, which raises rail_subsidy_spending from 2028. Households' financial assets follow October Table 1.11 to 2031; the October tables revise 2020 onwards down, so the property wealth, corporate wealth and land value totals they grow are about 10% lower in 2026, which moves land value tax and wealth tax reform results.

### Fixed

- Limited Housing Benefit childcare deductions to remaining earnings after the shared applied standard plus tax-credit payments, retaining childcare_expenses and the existing age-based cap approximation; deferred detailed qualifying-care rules without adding an input. Prevented negative overridden net earnings from producing a negative permitted-work applied standard.


## [2.164.0] - 2026-10-28

### Added

- Added the 20% Lifetime ISA withdrawal charge for a first-home purchase above the £450,000 property price cap that meets every other condition, for withdrawals from 29 October 2026 (ISA Regulations 1998 Schedule paragraphs 5 and 6A, inserted by SI 2026/1130); the annual model applies it from fiscal 2027-28.
- Added the ISA annual subscription limit (ISA Regulations 1998 reg 4ZA: £15,240 from 2015-16 and £20,000 from 2017-18), a cash ISA limit for people under an age at the end of the tax year that current law leaves unset (Budget 2026 retains £20,000 for cash, so SI 2026/1018's £12,000 for under-65s is a reform setting), per-person cash and stocks-and-shares ISA subscription inputs, and `cash_isa_subscriptions_above_limit` and `isa_subscriptions_above_limit`, the subscriptions a limit leaves out.

### Changed

- The household `cash_isa` and `stocks_and_shares_isa` now sum new per-person `cash_isa_balance` and `stocks_and_shares_isa_balance` inputs. A dataset or situation that stores a household total keeps it, and stored totals still project with savings, but a household total given for one year no longer carries into later years.


## [2.163.2] - 2026-10-28

### Fixed

- Made the test that dead systems' variable modules are released during a test independent of automatic garbage-collection timing.
- Made Pension Credit and pension-age Housing Benefit projections non-negative and safe under reforms, validated their common enacted base year from the YAML as loaded, and preserved Guarantee Credit boundary continuity. Forecast thresholds and protected Housing Benefit allowances follow the reformed guarantee and maximum as uprated, as on main.


## [2.163.1] - 2026-10-28

### Fixed

- Corrected the two-child limit full roll-out page: it now describes the modelled exceptions to the limit and uses the FYE 2011 absolute poverty variables instead of overriding the thresholds.


## [2.163.0] - 2026-10-28

### Added

- Added a pre-assessed Housing Benefit permitted-work earnings disregard with lone-parent precedence and separate additional-disregard handling.

### Fixed

- Fixed double counting of Housing Benefit standard earnings disregards in savings-credit-only income, including permitted work and the special £20 route.


## [2.162.21] - 2026-10-28

### Changed

- Moved the two-child limit child-poverty comparison from the validation page to PolicyEngine Scorecard, which recomputes it on a certified release; the page now documents the method and links to each Scorecard row.


## [2.162.20] - 2026-10-28

### Fixed

- Limited the Income Support earnings disregard to the claimant's and partner's net earnings, so unused disregard no longer reduces statutory pay, pensions or other income.


## [2.162.19] - 2026-10-28

### Changed

- Corrected comments, docstrings and citations from reviews of recently merged pull requests, and added property tests for claimant roles and the Childcare Offer for Wales income sources.


## [2.162.18] - 2026-10-28

### Changed

- Documented that the Universal Credit route for pension-age Working Tax Credit migrants (SI 2014/1230 reg 60A) reads reported Pension Credit receipt, not Pension Credit entitlement.


## [2.162.17] - 2026-10-28

### Fixed

- Project the Carer's Allowance earnings limit after its last legislated amount as 16 hours at the national living wage, rounded up to the next pound, as the Government sets it from April 2025, instead of holding £204 in every later year.


## [2.162.16] - 2026-10-28

### Changed

- Documented that the OBR shows Northern Ireland domestic rates in two places, a council tax line that appears to be the district rates and an other taxes line that appears to be the regional rate, while `domestic_rates` charges both.


## [2.162.15] - 2026-10-28

### Fixed

- Uprate the Scottish Carer Supplement each April by the previous September's CPI, rounded to the nearest 5p, instead of holding it at £11.70 a week from 2027-28, and round the Carer Support Payment component's projected rate to the nearest 5p in the same way.


## [2.162.14] - 2026-10-27

### Changed

- Give the YAML test job 45 minutes, not 30, so a slow runner no longer cancels it after its tests have passed and takes the pull request out of the merge queue; passing jobs take 22 to 28 minutes.


## [2.162.13] - 2026-10-27

### Changed

- Work out the winter fuel payment charge in the property allowance election only where it can change the choice. Add `winter_fuel_payment_charge_ceiling`, the most the charge could be whatever benefits are received, and settle each election on income tax before the charge wherever the ceilings on the two routes cannot reverse it. Each household's landlords now decide in their own order, and every household's next decision is compared in one pair of branches, so the elections that turn on the charge are compared on income tax including it together rather than once per round and rank. Where an input or a structural reform replaces income tax, the ceiling, the charge, the payments it recovers or entitlement to them, or a reform neutralises income tax or the ceiling, every election is still compared on income tax including the charge. Routes, income tax and household net income are unchanged; a Microcosm UK 2024-25 microsimulation builds and calculates 2026 household net income in about half the time.


## [2.162.12] - 2026-10-27

### Changed

- Split the Python tests in CI over six runners instead of five.


## [2.162.11] - 2026-10-27

### Changed

- Participation responses now impute non-workers' wages once on the reform simulation and reuse the result for gain-to-work, earnings quintiles and the entry step, halving the imputations per step from four to two. Outputs are unchanged.


## [2.162.10] - 2026-10-27

### Changed

- The ESA permitted work higher earnings limit is now calculated as 16 x the national living wage, rounded up to the next 50p (ESA Regs 2008 reg 45(4) and (9A)), so it follows a change to gov.hmrc.minimum_wage instead of being listed year by year and projected with average earnings. The gov.dwp.ESA.exempt_work.higher_earnings_limit parameter is removed, and the minimum wage rates and apprentice age limit now start at 1 October 2010. Regression tests cover historical wage categories and national living wage reforms across ESA claimants. The historical fixed limit now includes £95 from 1 October 2010, and both the model and reference tests use the designated adult wage band.


## [2.162.9] - 2026-10-26

### Changed

- - Updated `uv.lock` to the newest dependency releases.
- Clarified the fractional entity-ID warning for builds that core rejects.


## [2.162.8] - 2026-10-26

### Fixed

- Screen income-related ESA and income-based JSA reports separately for people outside the claimant couple, preserving scoped award readers, and use assessed ESA receipt in the 16–19 Bursary Fund own-right signal.

  Use the report-aware ESA callback in the Housing Benefit cap reader, restore ESA/JSA documentation citations and spacing, and clarify bursary test comments.


## [2.162.7] - 2026-10-26

### Changed

- Added property and full-person fixture coverage for Housing Benefit's protected family premium. Clarified that the fixed test totals exclude the unmodelled child personal allowance.

### Fixed

- - Preserved each benefit unit's Universal Credit advance repayment fallback when other units supply cash, while retaining explicit zero repayments.
- - Keep Universal Credit advance repayment cash demand fixed through standard allowance reforms while preserving supplied deduction rates, existing caps, abolition switches and protected-floor allocation.
- Apply the apprentice minimum wage only to apprentices under 19 or explicitly in their first 12 months, including historical calculations from October 2012, while preserving employer National Insurance relief for later-year apprentices under 25.


## [2.162.6] - 2026-10-26

### Changed

- Balance the CI Python test shards: the slowest tests, listed with their measured CI durations, are dealt out by duration instead of by hash, so no shard carries most of them.


## [2.162.5] - 2026-10-26

### Fixed

- Uprate reported Council Tax Reduction with household council tax bills and restore base awards when resetting economic assumptions. The historical `enhanced_frs_2024_25` CI comparison at `ea9ee921b` against `fba0c0a53` raises projected CTR spending by about £0.1bn in 2025-26, rising to £0.6bn in 2031-32 ([review](https://github.com/PolicyEngine/policyengine-uk/pull/2680#issuecomment-6413849354)).


## [2.162.4] - 2026-10-26

### Fixed

- Extended fiscal parameter annualisation beyond 2040 while preserving legacy annual records and dated reform checks, and rejected unrepresentable dates before changing parameters.


## [2.162.3] - 2026-10-26

### Fixed

- Retain every surviving explicit input through `reset_calculations`, including ordinary `set_input` calls made after construction outside any modifier or scenario. A reset alone no longer undoes those overrides: use `delete_arrays(variable, period)`, then reset or recalculate to restore the variable's formula or default. Retain these inputs through dynamics, marginal-rate calculations and exports, including input-only variables absent at construction.

  Refresh dependent values before the next outermost read after every top-level `set_input` on a built simulation, even without a modifier. Preserve selective invalidation for internal formula and framework writes and keep independent baselines. Use collision-safe temporary branches with cleanup on failure for all three marginal rates, and avoid duplicate cleanup after a successful construction-time modifier. Require PolicyEngine Core 3.33.0 or later for the documented public `drop_computed_arrays` method.


## [2.162.2] - 2026-10-25

### Fixed

- Correct ISA income and cash-ISA capital treatment, with a versioned adapter for legacy gross-interest datasets. Add qualifying Lifetime ISA bonuses and withdrawal charges, and the final charge on cash interest in non-cash ISAs from fiscal 2027–28, with separate capital-flow accounting. Carry ISA dividend and non-cash interest inputs into later household years using their ordinary-income counterparts' growth indices, and grow stored dataset values with their ordinary counterparts throughout the projection horizon. Name the Lifetime ISA medical-exemption input `lifetime_isa_terminally_ill`.
- Preserved recorded student loan plans and stopped clearing existing-holder repayments from inferred course dates during dataset projection; documented the remaining projected Plan 1 to Plan 2 and Plan 2 to Plan 5 cohort gaps and exact cancellation-date limitations.


## [2.162.1] - 2026-10-25

### Changed

- Corrected the Housing Benefit eligibility description of the Universal Credit route open to pension-age Working Tax Credit recipients moved off legacy benefits.


## [2.162.0] - 2026-10-25

### Added

- Added the Housing Benefit special standard earnings disregard with regime-specific qualifying routes, explicit residual pre-assessment and no stacking with ordinary amounts.


## [2.161.2] - 2026-10-25

### Fixed

- Correct `gov.dft.rail.ridership_index` to ORR Table 1220 passenger journeys (2021-22 is 2.55 and 2024-25 4.46 on a 2020-21 base, not 0.40 and 0.95), hold it flat from 2026-27, and project `rail_usage` by its growth per person, which it was not projected by before.


## [2.161.1] - 2026-10-25

### Fixed

- The build-hook test that checks a failed build still removes its directory counts only the hook's own exit registrations, so it no longer fails when it runs before anything else in the process has created a finalizer.
- Separated Northern Ireland's dated Energy Price Guarantee discounts from Great Britain's calculation; spending-only cases in 2022 and 2023 now return zero subsidy with `ni_epg_subsidy_calculable=false` during supported months. Historical monetary totals remain incomplete for those cases; zero does not establish that no support was due.
- Assigned lone fathers the OBR lone-parent substitution, income and participation elasticities.


## [2.161.0] - 2026-10-25

### Added

- Model the exceptions to the Universal Credit and Child Tax Credit two-child limit (UC Regulations 2013 Schedule 12 and CTC Regulations 2002 regs 9 to 14): multiple births, adoption, non-parental caring arrangements, non-consensual conception and continuation of an earlier exception, as person-level inputs that default to false. Adopted children and children in non-parental care are left out of the Universal Credit order of children, as reg 24B(2A) requires, and a third Child Tax Credit child gets the element when all, or all but one, of the others are adopted or cared for, both from 28 November 2018 (two new dated parameters). Children born on the same day are ordered so the element reaches as many as possible, whatever the exception.

### Changed

- Tested the Housing Benefit child disability premiums with a real pension-age claimant and child, deriving the 2021 cutoff from the claimant.

### Fixed

- Fixed a Pension Credit property test that compared Guarantee Credit pound for pound where it started from zero.


## [2.160.0] - 2026-10-25

### Added

- Added protected Housing Benefit family premiums with jurisdiction-specific closure dates and an explicit pre-assessed historical category.

### Changed

- Document that the inferred carer claimant convention can select an unpaid partner and does not maximise the couple's Carer's Allowance or Carer Support Payment.

### Fixed

- The Aggregate impact report now reports a Dependabot pull request as skipped, as it was meant to, instead of failing it. Dependabot runs have no data access, and the measure step stopped before it set up the tool the comparison runs.
- - Zero-rate employer Class 1 National Insurance for earners under 21 up to the upper secondary threshold (SSCBA 1992 s.9A) and for apprentices under 25 up to the apprentice upper secondary threshold (s.9B), with both thresholds kept equal to the upper earnings limit after 2030-31. The employer cost variables, the fixed-employer-cost pay response and the salary sacrifice employer NI measure apply the same schedule through one shared helper. The fixed-employer-cost pay response now solves for NIC earnings (pay plus statutory pay) on each side of the reformed threshold, so it also holds where statutory pay takes earnings over a threshold or a reform moves a threshold across a person's earnings. From 2029 the employer cost variables and the pay response also charge employer NI on salary sacrifice above the £2,000 cap, as Class 1 does, and count the broad-base haircut and returned pay as pay, so the baseline and reformed costs equal `employer_cost` in their simulations.
- - Limited Carer's Allowance and Carer Support Payment to one eligible partner when a couple cares for the same person, preserving reported-award defaults and underlying entitlement before overlapping benefits.


## [2.159.0] - 2026-10-25

### Added

- Warm Home Discount receipt rates by group (85% for Pension Credit households, 70% for other qualifying benefits), from DESNZ's 2026 impact assessment, so the rebate no longer goes to every household modelled as receiving a qualifying benefit.

### Fixed

- Allowed caller-verified joint occupier exclusions in the legacy severe disability premium's non-dependant test.


## [2.158.3] - 2026-10-25

### Changed

- Clarified bottled gas coverage and ONS levelling requirements for liquid and solid heating fuel inputs.

### Fixed

- Held reported Bereavement Support Payment flat for datasets supplying both separate bereavement-benefit inputs, while preserving CPI uprating for legacy and partial splits and the separate pensions.
- Corrected England outside London's bus fare yield to exclude only older and disabled concessionary journeys, and refitted the cap-savings table using the same priced boardings.


## [2.158.2] - 2026-10-25

### Changed

- - Documented that the Northern Ireland business rates statistic counts the regional and district rates, while the OBR line that projects it appears to cover the regional rate only.


## [2.158.1] - 2026-10-25

### Fixed

- - Defined total income as Income Tax Step 1 income, introduced programme-specific gross income for Housing Benefit and Council Tax Reduction non-dependant deductions including statutory pay, and preserved the historical household income and basic income phase-out bases explicitly.
  - Apply income bands to Housing Benefit and Council Tax Reduction non-dependants only in remunerative work (at least 16 hours a week and not receiving Income Support, income-based JSA or income-related ESA); other eligible non-dependants with banding income, including pension income, pay the flat deduction instead of a band. A non-dependant with no banding income still pays nothing until the deduction exemptions are modelled.


## [2.158.0] - 2026-10-25

### Added

- Added Housing Benefit disabled-child and enhanced-child premiums for qualifying benefits and blindness represented by existing inputs.


## [2.157.3] - 2026-10-25

### Fixed

- - Counted widowed parent's allowance as Pension Credit income less £10 a week (State Pension Credit Regulations 2002 reg. 15(1) and Sch. IV para. 7), so an award that displaces Carer's Allowance or Carer Support Payment no longer raises Guarantee Credit by the whole amount displaced.


## [2.157.2] - 2026-10-25

### Changed

- - Without any parent flag, a member at least 20 years younger than the claimant is now presumed to be their child at any age (`presumed_child.minimum_age_gap_at_any_age`), so ages 50 and 25 entered without relationships are a single claimant and an adult child, not a couple. Members 16 to 19 years younger stay partners from age 20. The presumption only applies where `is_claimant_or_partner` is not supplied: a dataset that carries it (such as policyengine-uk-data's enhanced FRS, which has supplied the FRS roles since 1.58.0) is unaffected, while datasets without it are not.

### Fixed

- - Corrected the higher pension-age Housing Benefit personal allowances for 2015 to 2018, retaining the 2019 rates from 2019.
- - Use the separate historical under-65 pensioner Housing Benefit allowances, with jurisdiction-specific category end dates and the existing annual sampling convention.


## [2.157.1] - 2026-10-25

### Fixed

- - Charge VAT at the standard rate on private school fees from 1 January 2025 (Finance Act 2025 ss.47 and 49), through the new `gov.hmrc.vat.private_school_fees_exempt` parameter. The contributed rate `gov.contrib.labour.private_school_vat` now raises the rate rather than adding to it, so reforms that set it to 20% score nothing from 2025. Household taxes include private school VAT as a change from baseline (`private_school_vat_change`), as they do VAT; government tax revenue includes the level.
  - Allocate school-fee VAT out of receipt-calibrated general VAT before counting it separately: general VAT is gross VAT less private school fees' official share of VAT receipts (new parameter `gov.simulation.vat.private_school_share_of_receipts`, HMRC's OBR-certified costing over OBR VAT receipts). No household's general VAT is made negative, school-specific reforms move only private school VAT, and standard-rate reforms move each head once.


## [2.157.0] - 2026-10-25

### Added

- - Add the winter fuel payment charge (`winter_fuel_payment_charge`, ITEPA 2003 s.681I, from 2025-26) with parameters under `gov.hmrc.income_tax.charges.winter_fuel_payment`. It is charged person by person: the whole Winter Fuel Payment (England, Wales and Northern Ireland) or Pension Age Winter Heating Payment, when the person's own total income (ITA 2007 s.23 Step 1) exceeds £35,000 and they are not entitled to Income Support, income-based JSA, Pension Credit, income-related ESA or Universal Credit. It is added to `income_tax` after tax reductions (ITA 2007 s.23 Step 7).
  - Add `income_tax_before_winter_fuel_payment_charge`. The Pension Credit means test, including the income tax it attributes to employed and self-employed earnings (SPC Regs 2002 reg. 17(10) and (11)), and the Income Support, Housing Benefit (applicable income and net earnings) and Council Tax Reduction means tests now deduct it instead of `income_tax`. The charge recovers a payment rather than taxing the income those tests assess, and it depends on Pension Credit and Universal Credit receipt, so deducting it would make the model circular. Universal Credit earned income and the benefit cap's earnings test already deduct only each person's own tax on earnings, which leaves out the charge. The property allowance election still compares `income_tax`, which now includes the charge: a route can change total income and Pension Credit, and so whether the charge applies. Landlords decide one per household rather than one per benefit unit, because a couple's Pension Credit can change another benefit unit's shared payment and so its charge. Landlords without finance costs still take the allowance without comparing, as before; that can rarely cost more once the charge applies (when the lower tax ends Pension Credit and with it the exemption), but comparing for them made simulations several times slower.
  - Add `total_income_charged_to_tax`, total income as ITA 2007 s.23 Step 1 defines it: the model's taxable income components (after employment expenses, capital allowances, the trading and property allowances and exempt ISA interest), less employee pension contributions relieved under a net pay arrangement (`net_pay_pension_relief`, new: FA 2004 s.193(2) deducts them from employment income, so up to taxable employment income, statutory sick, maternity and paternity pay included, and none from age 75), with losses brought forward added back. The winter fuel payment charge tests it, and `adjusted_total_income` now reads it for Step 1 instead of computing it itself, deducting at Steps 3 and 4 only the relieved contributions not already deducted, so its values are unchanged up to float32 rounding. `total_income` still sums gross income.

### Changed

- - Deprecate `gov.dwp.winter_fuel_payment.eligibility.taxable_income_test`: it is off in every year and has effect only in a reform that both switches it on and requires a relevant benefit. Its limit now admits total income equal to it. Use `gov.hmrc.income_tax.charges.winter_fuel_payment` for the charge.
- Corrected the Widowed Parent's Allowance description: it is closed for deaths on or after 6 April 2017, not to new claims.

### Fixed

- - From the 2025 qualifying week, pay the Winter Fuel Payment to everyone of pensionable age in England, Wales and Northern Ireland who meets its other conditions (SI 2025/969 reg. 2; NISR 2025/142 reg. 2) and recover it through the winter fuel payment charge, in place of a household income test. The test paid a whole household if any member of pensionable age had total income under £35,000. It applied only in England and Wales, so pensioners in Northern Ireland not on a relevant benefit were paid nothing, and nothing stood in for the charge on the Pension Age Winter Heating Payment. Its boundary was also wrong: total income of exactly £35,000 is not charged.
- - Correct fiscal-partition eligibility reads for income tax and the TV licence after separating the Winter Fuel Payment charge from tax deducted by Pension Credit.
- - Fixed aggregate counted-once checks falsely identifying unchanged large tax heads as containing a component read through a declared dependency.


## [2.156.2] - 2026-10-24

### Fixed

- - Clarified parameter label and description wording standards, including sentence case and capitals in programme names and acronyms.


## [2.156.1] - 2026-10-24

### Fixed

- - Start England’s universal and targeted childcare provision in the term after the qualifying birthday, allocating base and working-parent hours once in common terms while preserving supplied annual inputs.
  - Preserve genuine and model-owned input provenance when aggregate checks perturb childcare awards.
  - Keep the standalone aggregate-impact tool's model fingerprint ahead of model construction by loading input-provenance helpers only during simulation operations.


## [2.156.0] - 2026-10-24

### Added

- Added a documentation page on reproducing fully rolled-out two-child limit estimates and absolute child poverty: the 2025-26 year, the `born_before` settings for full roll-out, full Universal Credit take-up, which poverty variables are absolute or relative, and how to use the FYE 2011-based absolute line.
- - Added a person-weighted household income decile after housing costs, using the existing income-decile ranking conventions.

### Fixed

- - Exclude the Child Tax Credit child element for ineligible families so phantom tax credit income does not reduce Housing Benefit or Council Tax Reduction.
- - Made pre-2027 rUK property income follow reforms to the full main income-tax scale, while preserving separate property rates from 2027-28 and Scottish treatment.


## [2.155.1] - 2026-10-24

### Fixed

- - Restored neutral pre-2021 Housing Benefit and Council Tax Reduction cohort flags while retaining the existing FY2021-22 annual split.


## [2.155.0] - 2026-10-24

### Added

- - `import_obr_forecasts.py` now refreshes the OBR receipts growth series that project corporate SDLT and business rates (`yoy_growth.obr.stamp_duty_land_tax.*` and `.business_rates.*`) from a new EFO's receipts tables, with the previous EFO's tables (`--previous-receipts-file`) as the base for outturn growth, and refuses receipts tables from a different or unidentifiable EFO or without an unambiguous pound-billion unit declaration in every selected table in both releases.
- Add the Childcare Offer for Wales: the childcare element for working parents, and from September 2022 parents in further or higher education, of 3- and 4-year-olds, valued at the Welsh Government's hourly rate to providers.
- Add the HBAI absolute low-income line on the FYE 2011 reference in every year (`absolute_poverty_threshold_fye2011_bhc` and `_ahc`, `poverty_threshold_fye2011_bhc` and `_ahc`, and `in_absolute_poverty_fye2011_bhc` and `_ahc`), for comparison with absolute poverty estimates published before HBAI moved to the FYE 2025 reference in March 2026. The labels of `in_poverty_bhc`, `in_poverty_ahc`, `poverty_threshold_bhc` and `poverty_threshold_ahc` now say they follow HBAI's current reference line.

### Fixed

- - Rebuild the 2027-2029 England and Wales water bill growth (`yoy_growth.ofwat.water_bills`) from Ofwat's PR24 final determinations and the OBR CPIH forecast, with the source table committed so the values can be reproduced, and rederive the after housing costs CPI from it (#2384).
- Take population growth from the OBR's March 2026 long-term economic determinants (ONS 2024-based projections after 2030-31) and re-derive the per-capita GDP, mixed income and non-labour income series and the road-fuel spending proxies from it, so they share one vintage.


## [2.154.1] - 2026-10-24

### Fixed

- Count the State Pension and Widowed Parent's Allowance as step-one pension income in tax credit income, so the £300 disregard on step-one income applies to them (SI 2002/2006 regs 3(1), 5(1)(a) and 7(2); ITEPA 2003 s.577).


## [2.154.0] - 2026-10-24

### Added

- - Added the Warm Home Discount in England and Wales (`warm_home_discount`) from winter 2025-26 to the end of the scheme period on 31 March 2031, with parameters for the rebate amount and the qualifying means-tested benefits, and its rebate counted as miscellaneous income in HBAI household net income.

### Changed

- - CI test and check jobs can run on another runner pool named by the repository variables `CI_RUNNER_ARM`, `CI_RUNNER_X64` and `CI_RUNNER_EVENTS`. With no variable set, every job runs where it does today.

### Fixed

- - Added the enacted 2015 to 2017 Housing Benefit non-dependant deduction thresholds and amounts instead of backdating the 2018 scale.
  - Corrected the 2018 scale commencement so the 2018-19 Housing Benefit and Council Tax Reduction deductions use the April rates.
- - Calculate Childcare Grant from eligible children's childcare costs and pay the family award once per benefit unit.


## [2.153.5] - 2026-10-24

### Fixed

- Modelled the temporary zero rate of VAT on domestic electricity in Great Britain from 1 October 2026 to 31 March 2027 (SI 2026/987), with Northern Ireland and gas staying at 5%. VAT on domestic electricity and gas is now charged on the households' own bills (`domestic_energy_vat`), at a new nation-split `gov.hmrc.vat.domestic_electricity_rate` and the reduced rate, instead of on a flat share of total consumption grossed up to receipts. Energy-bill VAT is not grossed up by the survey coverage or the household share of VAT receipts. The ONS domestic fuel and power share of spending now comes out of the reduced-rate share, which leaves at most 0.01% of spending in the generic reduced-rate base in any year since 2006. The bills are taken net of the 5% VAT they were priced at (`gov.simulation.vat.energy_input_price_basis_rate`), so a reform to the reduced rate no longer changes the VAT-exclusive energy base.


## [2.153.4] - 2026-10-24

### Fixed

- - Excluded Child Benefit, Sure Start Maternity Grants and dependent children's own income from the ordinary Housing Benefit income assessment.


## [2.153.3] - 2026-10-24

### Fixed

- - Count statutory sick, maternity and paternity pay in the legacy Income Support means test.


## [2.153.2] - 2026-10-24

### Fixed

- Pull requests now fail a Changelog fragments check when they add a `changelog.d` file without a towncrier type, or an empty fragment; towncrier silently left these out of CHANGELOG.md. `.github/bump_version.py` now counts only typed fragments and warns about the rest. Dependency-only manifest/lock updates can omit a fragment after a release without bypassing fragment checks.


## [2.153.1] - 2026-10-24

### Fixed

- - Store `person_household_id` and `person_benunit_id` as integers, like the other identifier variables, so identifiers above 16,777,216 read back exactly from `calculate`, `to_input_dataframe()` and `UKSingleYearDataset.from_simulation`. A simulation built from a policyengine-core dataset file no longer merges households or benefit units whose identifiers rounded to the same number. A simulation now gives an `EntityIdWarning` when an identifier is not a whole number from -2,147,483,648 to 2,147,483,647, the range it can store exactly.


## [2.153.0] - 2026-10-24

### Added

- - Wheels record the commit they were built from in `.dist-info/extra_metadata/build_info.json`, and `build_metadata` reports it as `git_sha` for installs that have no other record, such as wheels from PyPI. The release build now builds the wheel from the checkout instead of from the sdist so that the commit is available.

### Changed

- Corrected the bereavement support plan (docs/book/programs/gov/dwp/bereavement-support-plan.md): Microcosm UK as the certified default and its split of FRS code 9, the BSP claim-time limits and higher-rate test, the cohabitee rules after the 2023 Remedial Order, and the WPA dates, continuation and uprating, including that WPA is closed to deaths from 6 April 2017 but still takes new claims for earlier deaths.
- Corrected the child maintenance planning page (`docs/book/programs/gov/cms/child-maintenance.md`): the Child Maintenance Service default rate for one child is £39 (SI 2012/2677 reg. 49), shared-care fractions are averaged across the children in each carer's care, the further £7 reduction for 175 or more nights is per child with a £7 floor, shared care of 52 or more nights reduces the flat rate to nil where it applies because of a prescribed benefit, and the model reproduces UC's treatment of child maintenance but not the paying parent's combined marginal rates described by the Centre for Social Justice.

### Fixed

- - Fixed household wealth deciles to split equal wealth by original household order while retaining person weights.
  - Clarified gross wealth, person weights, order-sensitive ties, negative outputs and indivisible-weight limits in the wealth-decile documentation.
- Release the tax-benefit systems and simulations that five test modules cache once each module's tests finish, build the two-child limit and cliff property tests' reforms over one shared baseline system, and check that every test module cache is released (#2357).


## [2.152.7] - 2026-10-24

### Changed

- Updated the capital gains distribution page (docs/book/assumptions/capital-gains-distribution-plan.md) for Microcosm UK becoming the certified default dataset, the default retention-rate elasticity of 1, policyengine-uk-data's donor bands, the 27 August 2026 HMRC release and the Microcosm stage details.
- Corrected the Cold Weather Payment plan (docs/book/programs/gov/dwp/cold-weather-payment-plan.md): the full regulation 1A conditions (care homes, England and Wales, Income Support and JSA premiums, mortgage-interest loans with Pension Credit), the winter 2022-23 Scottish replacement, the Winter Heating Payment rule and the weather data source.
- Updated the reform impacts dashboard plan (docs/book/validation/reform-impacts-dashboard-plan.md) for the fixture receipts, the certified Enhanced FRS 2024-25 pin and the per-pull-request aggregate-impact costings now on main, and corrected the higher-rate fixture, the external benchmarks and the two-child limit reform.
- Corrected the Ubuntu vs macOS reproducibility page (docs/book/validation/ubuntu-vs-macos.md): the parameter dumps on #1209 point to order-dependent chained uprating, not the import-time growth-factor table, #1092 added macOS alongside Ubuntu, and the Python tests now run on five shards.
- Corrected the Warm Home Discount plan (docs/book/programs/gov/ofgem/warm-home-discount-plan.md): the April-to-March scheme year, the Scottish core group under Schedule 1 to SI 2026/488, the pre-2022 rebate amounts, the 2025-26 qualifying benefits, the helpline route and the ESA take-up caveat.


## [2.152.6] - 2026-10-24

### Changed

- Corrected the future-dated announcements page (docs/book/policy/future-date-announcements.md): the Class 1 employee rate now lives in employee_scale.yaml, the levy and repeal wording, the 30 April caveat for mid-year NI changes, the preserve_calendar_dates wording, and a link to the dated-changes guide.
- Corrected the policyengine.py household-impact page (docs/book/validation/policyengine-py-household-impact.md): the zeros in #1628 came from a policyengine-core 3.24 bug fixed in 3.24.4, not from policyengine-uk; re-checked on 2.148.2.
- Brought the PIP point system planning page (`docs/book/programs/gov/dwp/pip-points-plan.md`) up to date: #1661 merged on 21 October 2026, so total points and the 8- and 12-point thresholds are modelled, with no data path supplying points yet; Microcosm #145 closed without the points item; Microcosm UK is now the certified default; and the descriptor-weighting source is DWP's Pathways to Work evidence pack (Tables 2.27 and 2.28).
- Corrected the regional childcare planning page (docs/book/programs/gov/dfe/regional-childcare-plan.md) against current law, data and main: the Scottish two-year-old, SAAS, Childcare Offer, Flying Start and PSEP descriptions, the Childcare Grant calibration claim and the Microcosm UK geography.
- Corrected the effective take-up analysis plan (docs/book/assumptions/takeup-analysis-plan.md): Microcosm UK as the certified default dataset, the SPI-before-reweighting order, the size of seed-to-effective drift, the Council Tax Reduction, Carer's Allowance, State Pension and disability rows, new legacy-closure and JSA/ESA rows, and two broken gov.uk links.


## [2.152.5] - 2026-10-24

### Changed

- Corrected the indirect tax effects planning page (`docs/book/policy/indirect-tax-effects-plan.md`): UKMOD's TCO technical note does not give the 0.8 consumption elasticity reported in #1114, labour supply responses run through two separate routes, fuel duty also reads LPG and natural gas inputs, and a formula on a consumption input would not change values supplied by a dataset.
- Corrected the non-UK benefit receipt planning page (`docs/book/assumptions/non-uk-benefit-receipt-plan.md`): Microcosm UK's resident State Pension series removes pensions paid abroad but still includes care-home residents, the Enhanced FRS keeps its own targets, fraud and error overpayments reach households, so they are treated separately, Winter Fuel Payment has not been paid abroad since winter 2025-26, Housing Benefit doesn't pay for a care-home place, Attendance Allowance can be paid abroad in limited cases, and the overseas share of State Pension spending has fallen since 2019-20.
- Brought the pension tax relief page (`docs/book/programs/gov/hmrc/pension-tax-relief.md`) up to date with main: #2488 has merged, unused annual allowance is now estimated from 2020-21 rather than defaulting to nil, defined-benefit accrual can be supplied as `defined_benefit_pension_input_amount`, with `defined_benefit_pension_share` for the workplace contributions it replaces, relevant UK earnings follow taxable employment income and trading profit before losses, relief-at-source contributions stay in income for the annual allowance charge and raise its rate limits only under the s. 192(4) condition, which HMRC's PTM056120 does not state, and s. 192(4) raises the higher rate limit as well as the basic rate limit. The worked examples were re-run on policyengine-uk 2.148.2.
- Corrected the UK pipeline alignment planning page (`docs/book/assumptions/uk-pipeline-alignment-plan.md`): five `would_claim_*` formulas read reported receipt (Council Tax Reduction was missing); in data-built simulations `claims_all_entitled_benefits` is false and Housing Benefit and Council Tax Reduction ignore it, and eligibility for tax credits, Income Support and working-age Housing Benefit needs a reported award; policyengine-uk-data anchored take-up (#359), imputed gift aid (#347) and added a second-stage imputation (#362) in April 2026; the residual aggregates are #1621's April 2026 figures; the Income Support phase-out landed in #1631; `CTC_child_element` is not gated on `is_CTC_eligible`, so in tax-credit years an ineligible Child Tax Credit claimant's `tax_credits` enters its Housing Benefit and Council Tax Reduction means tests; and the third small item in #1621 was a `~`-on-bool warning, not `state_pension_type`.
- Corrected the STBM pension comparison page (`docs/book/programs/gov/hmrc/pensions-comparison-stbm.md`): STBM raises the basic-rate limit and every limit above it for non-savings income, and every savings and dividend limit, rather than widening every band, its basic amount is £10,000 in its 2023-24 to 2026-27 systems, Microcosm UK imputes employer contributions from the same ONS ASHE table (P10) as STBM, PolicyEngine UK now estimates carry-forward of unused annual allowance from 2020-21, the threshold income test has been £200,000 since 2020-21, and salary sacrifice under arrangements made before 9 July 2015 can be supplied.


## [2.152.4] - 2026-10-24

### Changed

- Corrected the default-dataset switch plan (`docs/book/assumptions/mp30k-uk-switch-plan.md`): the tests now pin Enhanced FRS 2024-25 from policyengine-uk-data 1.58.1, policyengine.py 6.10.0 already switched its UK default to Microcosm UK, an inline situation takes precedence over any dataset, unknown enum names raise an error, and the VAT survey-coverage parameter is calibrated to Microcosm UK and must be re-derived on a switch or rollback.
- Corrected the firm-level VAT planning page (`docs/book/programs/gov/hmrc/firm-vat.md`): #1333 is closed as a duplicate of #1320, the proposed `Firm` entity no longer names a non-existent `state` containing entity, the data table now says FRS self-employment income is profit rather than turnover and that the FRS carries a main-job SIC division, and turnover-band counts come from ONS *UK business: activity, size and location* rather than Business demography.

### Fixed

- - Northern Ireland Local Housing Allowance rates now follow new gov.dfc.LHA.maximum, gov.dfc.LHA.maximum_monthly and gov.dfc.LHA.march_2020_minimum parameters, so reforms to the Great Britain maxima and minimum change Great Britain rates only.


## [2.152.3] - 2026-10-24

### Changed

- - Used explicit Boolean conjunctions for basic-income eligibility and unreported Universal Credit claimant masks.
- - Clarified that the non-primary-residence wealth tax uses gross wealth and deducts no debt.


## [2.152.2] - 2026-10-24

### Changed

- - Updated certifi from 2026.7.22 to 2026.10.19 in `uv.lock`, which removed the "emSign ECC Root CA - G3" root certificate from the CA bundle that the locked environment trusts.

### Fixed

- - Kept declared energy projection and reset limited to the three energy inputs, rejected projections before the selected index's supported history, and documented generic CPI as an interim price proxy.


## [2.152.1] - 2026-10-24

### Fixed

- - Lint and the documentation build now install from uv.lock, as the tests already do, so a new release of ruff, jupyter-book or another dependency cannot change what pull requests are checked against.


## [2.152.0] - 2026-10-24

### Added

- - Added the higher Housing Benefit personal allowance for pre-assessed main-phase ESA claimants without double counting the ordinary allowance.

### Fixed

- Update the corporate SDLT and business rates statistics behind `corporate_sdlt` and `business_rates` to the latest official outturn (HMRC stamp tax statistics to 2024-25; England, Scotland and Northern Ireland non-domestic rates to 2025-26; Wales to 2024-25) and project them with the OBR's March 2026 receipts forecasts instead of holding 2018-2021 values flat. Northern Ireland business rates no longer include domestic rates.
- - Targeted (2-year-old) childcare now qualifies through Pension Credit only when the family receives a guarantee credit, so pensioners who do not claim Pension Credit no longer qualify through a computed guarantee credit. Receipt of a guarantee credit now also requires a Pension Credit payment, so a reform that stops Pension Credit being paid closes the routes that read it.


## [2.151.3] - 2026-10-24

### Changed

- Corrected the two-child limit child poverty validation page (`docs/book/validation/child-poverty-tcl.md`): its snippet counted absolute low income (`in_poverty_ahc`) against DWP and Resolution Foundation benchmarks that measure relative low income. Re-run on policyengine-uk 2.148.3 with the certified Microcosm UK 2024-25 release, using relative low income and HBAI dependent children, removing the limit lifts about 548,000 children after housing costs and 460,000 before in 2029-30, at a cost of £3.21bn: above both benchmarks on headcount. The page also corrects the Resolution Foundation report's title and forecast vintage and the reason for the cost's sign.
- Give each Python test shard 75 minutes, not 60, so a slow runner no longer times out a merge-queue run; five shards now take 45 to 60 minutes.


## [2.151.2] - 2026-10-24

### Fixed

- - The salary sacrifice National Insurance measures (`salary_sacrifice_pension_ni_employee` and `salary_sacrifice_pension_ni_employer`) now equal the change in the Class 1 liability from the NIC-only salary sacrifice pension excess: an amount crossing the upper earnings limit is split between the main and additional rates, and the thresholds and age conditions apply. No tax total changes.
- - Corrected units: `shareholding` and `consumption_shareholding` are shares (`/1`, so a month's value is no longer a twelfth of the share), `free_tv_licence_value` is in pounds, and seven true/false variables (`sdlt_liable`, `lbtt_liable`, `benunit_is_rent_liable`, the three Pension Credit eligibility flags and `car_is_ved_exempt`) no longer declare a unit. No yearly value changes.


## [2.151.1] - 2026-10-23

### Fixed

- Uprate the Pension Credit standard minimum guarantee and the lower Housing Benefit pension-age personal allowances by the previous May-July earnings increase, meeting the SSAA 1992 s150A earnings floor after the last published rates. Derive projected Savings Credit thresholds from the guarantee and a September-CPI-uprated maximum award, keeping the threshold in force when a reform sets a zero phase-in rate, and the higher pension-age allowances as the guarantee plus that maximum. April 2027's single guarantee rises from £238 to £247.282 before rounding, rather than £243.47.


## [2.151.0] - 2026-10-23

### Added

- - Added seven input-driven gambling duty families from 2024/25 to household and government taxes, including a documented casino incidence proxy.


## [2.150.1] - 2026-10-23

### Fixed

- Project Scottish Child Payment and Pension Age Winter Heating Payment by the previous September's CPI with annual nearest-5p rounding, replacing outdated Scottish Child Payment forecast anchors from 2027.


## [2.150.0] - 2026-10-23

### Fixed

- - Stop discounting Land Transaction Tax and Land and Buildings Transaction Tax twice. `expected_ltt` and `expected_lbtt` multiplied `land_transaction_tax` and `land_and_buildings_transaction_tax` by `gov.hmrc.stamp_duty.property_sale_rate` (0.045), but those liabilities are already charged only on the year's purchases and rent increments. Each expected value now equals its liability, the convention `expected_sdlt` follows, so `gov_tax`, `household_tax` and `pre_budget_change_household_tax` count LTT and LBTT at their full value and LTT or LBTT reforms are scored at full value rather than 4.5% of it.

### Removed

- - Remove `gov.hmrc.stamp_duty.property_sale_rate`, a 2021 placeholder with no remaining reader once `expected_sdlt`, `expected_ltt` and `expected_lbtt` stopped scaling by it. A reform that sets it now raises an unknown-parameter error instead of silently doing nothing.


## [2.149.1] - 2026-10-23

### Fixed

- - Corrected the ordinary pension-age Housing Benefit capital threshold history to £6,000 before 2 November 2009 and £10,000 thereafter.


## [2.149.0] - 2026-10-23

### Added

- - Added `pension_contributions_via_bonus_sacrifice`, an input for employer pension contributions made in place of a bonus. It is read summed with `pension_contributions_via_salary_sacrifice`, so the £2,000 NICs exemption cap from April 2029 and the annual allowance threshold income cover both routes, and datasets can keep the two apart.
- - Added `liquid_fuel_consumption` and `solid_fuel_consumption`, household spending on heating oil, LPG, coal and wood (COICOP 04.5.3 and 04.5.4). They default to zero, are already part of `housing_water_and_electricity_consumption` so add nothing to `consumption`, and dataset projection uprates them by CPI like other LCFS spending, since Ofgem's price cap does not cover them.
- - Added `spousal_maintenance_income`, maintenance paid by a spouse, civil partner, former spouse or former civil partner. It is Universal Credit unearned income, Pension Credit income (but not savings credit qualifying income) and Housing Benefit income, less £15 a week where the family includes a child or young person, as well as market and HBAI income. `maintenance_income` is documented as child maintenance, which counts in none of the means tests.
- - Added `widowed_parents_allowance_reported` (CPI-uprated) and `widowed_parents_allowance`, so datasets can separate Widowed Parent's Allowance from Bereavement Support Payment. Unlike Bereavement Support Payment, the allowance is taxable, Universal Credit unearned income, a welfare benefit for the benefit cap and an overlapping benefit for Carer's Allowance and Carer Support Payment. Housing Benefit counts it less £15 a week and Income Support less £10 a week.

### Fixed

- - Fixed `uprate_student_loan_plans` in dataset projection: it takes the base year from the dataset instead of assuming 2023, compares the data's fixed ages with the base year's oldest holder of each plan (so new Plan 2 holders above the 2012 intake now appear, and new Plan 1 holders come only from the 1998 and later intakes, with loans first paid before September 2006 written off at 65), and keys each person's take-up draw on `person_id`, so the same people hold a loan in every year and in any row order.
- - Count claimant and partner spousal maintenance and Widowed Parent’s Allowance in Council Tax Reduction income across Great Britain, with the statutory £15 weekly disregards and Pension Credit routing.
- - Count the claimant's and partner's spousal maintenance in Income Support while continuing to disregard child maintenance.
- - Included spousal maintenance in Housing Benefit and Council Tax Reduction non-dependant income bands while preserving its income-tax exemption.
- - Correct newly assigned projected student loan plans by funding nation, using household region as a proxy: Plan 4 for Scotland, Plan 1 for Northern Ireland, Plan 2 for Wales, and Plan 2 or 5 by entry cohort for England.
- - Charged income tax on statutory paternity pay, which ITEPA 2003 s. 660 Table A lists as taxable with statutory sick and maternity pay, and counted it as earnings in Housing Benefit and Council Tax Reduction income, so the tax on it does not raise those awards.


## [2.148.5] - 2026-10-23

### Fixed

- Stop projected council tax counting the growth in households twice (#2067). Each country's council tax series is the growth in its receipts, which already includes growth in the number of Band D equivalent dwellings, while household weights grow with population as well. Each household's bill now grows by its country's receipts growth divided by the growth in household weights, so each country's weighted total grows with its receipts; before, totals outgrew receipts by population growth, 0.4% to 0.7% a year from 2025-26 (2.8% by 2030-31). The 2023-24 and 2024-25 values, which held Band D level growth, now hold receipts outturns: MHCLG's council tax requirement for England, the Scottish Government's net amount billed and the Welsh Government's net collectable debit.
- - Corrected Housing Benefit allowance age-threshold citations and added precise age-boundary regressions.
- - The release version commit now moves uv.lock's entry for policyengine-uk with pyproject.toml, and its guard refuses any other change to uv.lock.
- - Fixed the absolute poverty line for 2011-2020 (FYE 2012 to FYE 2021): each year is now 60% of DWP's published FYE 2011 median in that year's prices, deflated as HBAI does. Previously 2011-2019 stayed at the FYE 2011 cash value and 2020 used headline CPI.
- - Charge Scottish LBTT on lease rent at 2% over £2 million from 7 February 2020 (SSI 2020/24), not 5% from January 2019, and stop charging LBTT and Welsh LTT on residential lease rent, which the law exempts.


## [2.148.4] - 2026-10-23

### Fixed

- - Added the working-age Housing Benefit residential capital threshold using one separately pre-assessed qualification input.
- Income-related ESA ends for the claimant and partner of a family that claims Universal Credit, as the claim brings its abolition into force (Welfare Reform Act 2012 s.33(1)(b); SI 2013/983 art. 4), so it is no longer paid alongside Universal Credit (#1914).


## [2.148.3] - 2026-10-23

### Fixed

- - Fixed a simulation given an input for a year before its data holding no person, benefit unit or household identifiers in that year, so that formulas reading them, such as `months_since_last_birthday` and the Universal Credit deduction draws, gave different values there from the simulation its exported frame loads back to.


## [2.148.2] - 2026-10-23

### Changed

- Uprate benefits each April by the previous September's CPI, the measure every Social Security Administration Act 1992 s150 review uses, instead of the previous calendar year's CPI (#2533). `gov.benefit_uprating_cpi` now follows `gov.economic_assumptions.indices.september_cpi_uprating`, so the Universal Credit standard allowance and health element indices built on it follow September CPI too, as the Universal Credit Act 2025 requires. Add September 2026 CPI (3.5%, ONS 21 October 2026), which sets the April 2027 rise. IIDB moves from same-year calendar CPI to the benefit index. Propagate the index to the Universal Credit childcare cap so it uprates after its last published value. Amounts not raised by September CPI in practice that were on the index (Pension Credit standard minimum guarantee and savings credit threshold, Housing Benefit pension-age allowances and non-dependant deduction income bands, DfE funding rates, council tax high value surcharge) keep their previous lagged calendar-year CPI projection. This remains a placeholder for the earnings-linked Pension Credit and Housing Benefit group; the savings credit threshold and pension-age allowances are within the s150 review.
- - Cite mortgage interest growth for 2030 to the OBR November 2025 EFO, which it comes from, since the March 2026 EFO stops forecasting mortgage interest payments after 2030 Q1; and cite social rent forecasts to the England rent cap (September CPI plus 1 percentage point) instead of the OBR, marking 2027 as a placeholder until September 2026 CPI is published. No values change.

### Fixed

- Make `current_education` and the maintenance loan evidence checks independent of calculation order. A year with no `current_education` input now keeps the latest input for an earlier year (for datasets, the last projected data year) and imputes from age only when there is none; before, it copied last year's value only if last year had happened to be calculated, so eFRS 2034 differed between a fresh simulation and one that had calculated 2033 first. `maintenance_loan_in_higher_education`, `maintenance_loan_living_arrangement` and `maintenance_loan_household_income` now count only supplied inputs as evidence (current-year inputs first, then the latest earlier input), not any value already calculated, so the age-based enrolment and the default tenure no longer count when something else calculated them first.
- - Correct the free TV licence discount so the over-75 person and Pension Credit recipient must belong to the same benefit unit.
- - A change to the statutory Marriage Allowance rate (`gov.hmrc.income_tax.allowances.marriage_allowance.max`) no longer switches on the CPS expanded Marriage Allowance reform. That reform now switches on only from its own parameters: `remove_income_condition`, or an `ma_rate` other than its default. Before, setting the statutory rate to 0 kept a 10% allowance for basic-rate couples and gave it to higher- and additional-rate couples, so income tax fell; now it removes the allowance.


## [2.148.1] - 2026-10-23

### Changed

- - Removed the `core_reform_api` test cases, which called policyengine-core's `Reform.from_api` through a replaced `requests.get`, and added a test that fails if code here uses the policyengine-core functions that call the Public API.

### Fixed

- - Targeted (two-year-old) childcare and the Kingston upon Thames, Merton, Newham and Westminster Council Tax Reduction schemes now read Universal Credit earned income before the work allowance (`uc_earned_income_before_work_allowance`), as SI 2014/2147 reg 1(3)(a) and the schemes require.
- Added explicit energy price-period declarations for dataset projection using the existing annual CPI assumption, while preserving flat energy amounts in unlabelled inputs.
- - Rederive CPI after housing costs growth (`consumer_price_index_ahc`). Outturn for 2022-2025 now comes from ONS ad hoc 3582 calendar-year averages, and 2026-2030 from `create_ahc_deflator.py` on the March 2026 OBR forecasts (2026: 1.58% to 2.17%). The method is documented in the parameter metadata instead of being cited to the OBR, which does not publish the series.


## [2.148.0] - 2026-10-22

### Added

- Added statutory council tax discounts across Great Britain (Local Government Finance Act 1992 sections 11 and 79, and the Council Tax (Discounts, Disregards and Exemptions) (Wales) Regulations 2026): per-nation appropriate-percentage and no-resident-multiple parameters, a derived discount rate variable, and council tax net of discounts.

### Changed

- - A weekly workflow now runs `uv lock --upgrade` and opens a pull request with the result, so CI's test suite, which installs from `uv.lock`, moves to new dependency releases.

### Fixed

- - Stop Hypothesis drawing literal constants from policyengine_uk's own modules in tests, so pull request checks (source tree) and Release test (installed wheel) generate the same property-test examples (#2397).
- - Fixed the aggregate-impact uniform-change test to use visible monetary shifts and cover the half-penny and £1 reporting boundaries.


## [2.147.2] - 2026-10-22

### Fixed

- - Start a child's working parent hours with the first 1 January, 1 April or 1 September after it reaches the minimum age (SI 2022/1134 reg 27(1)(a); SI 2016/1257 reg 35(3) before December 2022), each of the year's terms counting for a third of it. The new `extended_childcare_entitlement_term_share` reads the date of birth, so a child aged 0 in the middle of the year who was born from October to March now gets one or two terms' hours, where none did before, and a 1-year-old who reached nine months after 1 April loses the summer term. Universal and targeted hours meet the working parent hours term by term. From 2025, household simulations that give only whole ages are unchanged, since such a child is taken to be born on 6 April; in earlier years, at a minimum age of two or three, such a child now qualifies from September.
- - Stop the universal and working parent free hours in England, and Scotland's funded early learning and childcare, from the term a child starts school. A council meets both English duties for a child in a state-funded or council-funded reception class through the school place (DfE statutory guidance, footnotes 7 and 17, paras A4.8 and C.6), and a child at primary school is not an eligible pre-school child in Scotland (Children and Young People (Scotland) Act 2014 s.47(2)(b)). The new `early_years_term_share_before_school` gives the share of the year's terms before the child starts school, from the date of birth. In England a child starts reception in the September following its fourth birthday (School Admissions Code 2021 para 2.17), so most 4-year-olds keep only the summer term; Scotland's primary 1 starts in August for children who turn five from March to February, and Northern Ireland's in September for children who are four by 1 July. A household simulation that gives only a whole age of 4 takes the child to be born on 6 April, so it now gets a third of the year's universal and working parent hours. Set the new `early_years_school_start_deferred` for a child whose start is deferred, or who takes funded hours in a council-funded independent reception class, to keep the year.


## [2.147.1] - 2026-10-22

### Fixed

- - Count landlords' property income after mortgage interest (`property_income_after_finance_costs`) in `hbai_household_net_income`, `market_income` and `household_market_income`, as the Family Resources Survey records it (rent from property after the mortgage payments and loan interest on show card K6). They added `property_income`, the profit before finance costs, so finance costs raised HBAI income by the tax reduction they earn. Income tax and the means tests are unchanged.


## [2.147.0] - 2026-10-22

### Added

- - Add `directly_held_shares` and `unit_and_investment_trusts` household inputs for the share-like components of `corporate_wealth`, count share-like capital in every means test as `corporate_wealth` or, where the components exceed it beyond float32 rounding, their sum (`share_like_capital`), and uprate the components and the ISA balances with per-capita GDP.

### Changed

- - Give corporate SDLT its own head in `policyengine_uk/data/fiscal_partition.yaml` now that the totals count it once, and empty `model_double_counts`. Each tax head now names its row of the OBR current receipts table (EFO November 2025, Table A.5) and, where the March 2026 EFO's Table 3.1 footnotes place it, that table's line. The file also lists the receipt rows the model does not cover, more exclusions (tax assessments, wage-change measures, income tax reductions) and more overlap guards. New tests check on simulated households that each tax total is the sum of its heads and counts each head once.

### Fixed

- - Count corporate SDLT once in `household_tax`, `gov_tax` and `pre_budget_change_household_tax`. `expected_sdlt` no longer adds `corporate_sdlt`, which those totals already list. `gov.hmrc.stamp_duty.abolish` now zeroes `corporate_sdlt` and the `stamp_duty_land_tax` liability (no household is `sdlt_liable` once the tax is abolished) as well as `expected_sdlt`, so abolishing SDLT removes all of it. `expected_sdlt` also no longer adds `property_sale_rate` (a 0.045 share) to every household as £0.045 of SDLT.
- Housing Benefit, Income Support, tax credit and Council Tax Reduction means tests no longer count a child's or young person's own income, tax or personal benefits as the claimant's (HB Regs 2006 reg 25(3), IS Regs 1987 reg 23(2), Tax Credits (Definition and Calculation of Income) Regs 2002 reg 3(1), the Council Tax Reduction applicant-and-partner rules).


## [2.146.6] - 2026-10-22

### Fixed

- - Evaluated `claims_all_entitled_benefits` per benefit unit in hand-entered situations, so one family's reported benefits no longer switch off another family's take-up. Data-built simulations keep main's result, false for every family, so survey take-up of tax credits and Income Support still follows reported claims; Council Tax Reduction and Housing Benefit take-up there is limited to reporters (d1390 and d1455) until calibrated take-up inputs land (policyengine-uk-data#448). Explicit take-up inputs continue to override these defaults.
- - Count statutory sick, maternity and paternity pay as Pension Credit earnings of an employed earner (State Pension Credit Regulations 2002 reg. 17A(2)(h) and (i)), including in the Schedule VI earnings disregard and the income tax on earnings.


## [2.146.5] - 2026-10-22

### Fixed

- - Count only the claimant's and partner's own income-related ESA towards the higher Pension Credit earnings disregard (SPC Regs 2002 Sch VI para 4(1)(a)(vii)): an award another member of the benefit unit claims in their own right no longer raises the disregard to £20 a week.


## [2.146.4] - 2026-10-22

### Fixed

- - Levied the hypothetical wealth tax (`gov.contrib.ubi_center.wealth_tax`) on household net wealth (`net_wealth`: total wealth less mortgage, consumer and student loan debt), as its documentation says, instead of on gross `total_wealth`. Wealth held against debt is no longer taxed. Baseline results are unchanged because the schedule's rates are zero.


## [2.146.3] - 2026-10-22

### Fixed

- - Give the Universal Credit LCWRA element, carer element and work allowance on the claimants' own circumstances (UC Regs 2013 regs 27(1), 29(1), 22(1)(b)), not a dependant's: a disabled child no longer adds the LCWRA element, and a child or qualifying young person who cares no longer adds the carer element. The work allowance still counts the other member of a single claim by a member of a couple (reg 22(3)). Joint claimants who both have limited capability get one LCWRA element (reg 27(4)). Each claimant who is a carer gets a carer element, but carers of the same severely disabled person get one between them (reg 29(2)-(3)). A carer with the LCWRA element does not also get the carer element (reg 29(4)). `receives_uc_carer_element` follows the claimant the carer element is included for, and the disability basic income reform's LCWRA route needs a claimant with limited capability on a UC award.


## [2.146.2] - 2026-10-22

### Fixed

- Retain both the minimum-age and earnings conditions when combining Carer Support Payment fixes.
- Applied the minimum ages to computed Carer's Allowance, Carer Support Payment and DLA mobility awards, preserving DLA care and explicit amount overrides.


## [2.146.1] - 2026-10-22

### Changed

- - Store marginal National Insurance schedules as parameter scales while preserving contribution calculations and existing scalar reform paths.
  - Reject unsupported changes to the fixed zero-rate, zero-threshold NI scale sentinel with a targeted error.
  - Direct YAML readers must migrate the ten removed scalar files to the canonical scale files; parameter-tree readers retain the legacy compatibility paths.
  - Retain incoming savings indexation, director and liability rules while migrating NI readers; hide legacy and fixed-zero discovery controls without removing their IDs or update contracts.
- - Expanded Savings Credit regression coverage for protected mixed-age couples and clarified computed-amount metadata.

### Fixed

- Preserve age-conditioned National Insurance deductions when validating Carer Support Payment earnings after main integration.
- Disregard already-allowable employment expenses in Universal Credit employed earnings before the minimum income floor.

  Nonzero employment expenses supplied by a dataset can change Universal Credit microsimulation results. The aggregate effect has not been quantified.
- - Applied the Carer Support Payment earnings limit, including its own dated thresholds and favorable fractional-penny rule.
- Fix the default historical income-tax band thresholds and strict upper boundaries, including Marriage Allowance eligibility in 2016 and 2017.


## [2.146.0] - 2026-10-22

### Added

- Add council_tax_band_d_amount and simulated_council_tax, computing gross council tax from local authority Band D amounts and statutory band ratios. Band D amounts cover all 350 April 2023 local authorities across England, Wales and Scotland for fiscal 2025 and 2026.

### Fixed

- Keep annual legacy-benefit closure scoped to the claimant and partner or a separate member's own award, so unrelated reports cannot close or shield each other's awards. Preserve the existing migration-date proxy and bounded work and capital tests.

  Keep each person's legacy closure false alongside the family closure when the report-only benefit reform holds migration off.


## [2.145.2] - 2026-10-22

### Fixed

- Preserve cohabiting-couple participation groups when calculating responses for an explicit year.
- - Added Universal Credit benefit cap earnings exception regression tests (Universal Credit Regulations 2013 reg. 82), including the per-claimant earned income cases (tax on pension income, one partner's pension contributions, contributions after 75), and cited regs. 55 and 57 and Finance Act 2004 s. 188 on `is_uc_benefit_cap_exempt_earnings`.
- Use the requested year and eligible-only spillover bins in participation dynamics, preserving seeded MT19937 draws without changing global NumPy state.
- When Universal Credit rebalancing is inactive, uprate the LCWRA award from its pre-Act amount while preserving explicit inputs and refreshing cached awards after amount reforms. Preserve the benefit-cap claimant filter through the internal LCWRA amount wrapper while retaining explicit awards and external reforms. Anchored the inactive 2026-27 health-element counterfactual to September CPI with monthly-penny rounding, before projecting later years from that anchor.


## [2.145.1] - 2026-10-21

### Fixed

- - Uprate additional State Pension and protected payments by September CPI, as the Up-rating Orders do (SI 2026/148 arts 4(3) and 6(3)(b)), not by the full rate's triple-lock rise; reforms to the full rates no longer move them.


## [2.145.0] - 2026-10-21

### Fixed

- - Bus fares from journeys now follow DfT's published local bus fares index (BUS0415a) by area and fiscal year from the 2024-25 benchmark, and the OBR CPI after the last published quarter (March 2026), instead of holding the benchmark yield and adding a cap term against a fixed 2024 cap schedule. The 2025-26 yield per fare-paying boarding outside London rises 12.6% (the index) instead of 24.9%. Northern Ireland, which has no published index, follows CPI. Cap changes after the last published quarter (the £2 cap in 2027 and its end in 2028) enter the baseline through the cap term. The bus fare cap schedules now keep their calendar dates, so a cap change part-way through a year applies from its date.
  - Cap changes are priced from a three-band table of uncapped single fares (`gov.dft.bus.uncapped_single_fares`), fitted to DfT's evaluation of the £2 cap, the 2023-24 fare cap grant, the January 2025 fares index step and the funding announced for the £3 cap in 2025 and the £2 cap in 2027, and uprated with CPI, instead of one £2.748 fare for every single ticket. A £3 cap now binds, and a full year at £2 against no cap saves about £0.36bn a year at 2024-25 boardings instead of £0.70bn. A supplied `local_bus_uncapped_single_fare` replaces the table for that person.

### Removed

- - Removed `gov.dft.bus.reference_year` and `gov.dft.bus.uncapped_single_fare`. The benchmark year of the published bus fare yield is `gov.dft.bus.benchmark_year`; the cap term reads `gov.dft.bus.fares.cap` and `gov.dft.bus.reference_fares.cap` in the same year; and cap changes are priced from `gov.dft.bus.uncapped_single_fares`. A reform naming a removed parameter fails with directions.


## [2.144.0] - 2026-10-21

### Added

- Add `pip_dl_points` and `pip_m_points` person-level inputs and points-threshold parameters under `gov.dwp.pip.{daily_living,mobility}.points_thresholds`, and derive `pip_dl_category` and `pip_m_category` from each person's latest points when the category is not provided as input. A person's category supplied for an earlier year still carries forward unless that person has points for a later year.


## [2.143.0] - 2026-10-21

### Added

- Added a PIP point system planning page (docs/book/programs/gov/dwp/pip-points-plan.md) setting out the SI 2013/377 scoring rules and a phased route to modelling them, starting from #1661.
- Added a regional childcare planning page (docs/book/programs/gov/dfe/regional-childcare-plan.md) listing the Scottish, Welsh and Northern Ireland childcare schemes not yet modelled and how to add them.
- Added a plan for modelling Cold Weather Payment and the Scottish Winter Heating Payment (#435) at `docs/book/programs/gov/dwp/cold-weather-payment-plan.md`.
- Added a plan for a rule-based Bereavement Support Payment and historical Widowed Parent's Allowance (#466, #465) at `docs/book/programs/gov/dwp/bereavement-support-plan.md`.
- Added a plan for modelling the Warm Home Discount (#502) at `docs/book/programs/gov/ofgem/warm-home-discount-plan.md`, reflecting the benefit-based eligibility in England and Wales from winter 2025-26 and the separate Scottish scheme.
- Added a page (docs/book/policy/future-date-announcements.md) on encoding announced policy changes as date-keyed parameter values, and how those dates become model-year values.
- Add a planning docs page for child maintenance (`docs/book/programs/gov/cms/child-maintenance.md`): how `maintenance_income` and `maintenance_expenses` are treated today, the gap for spousal maintenance in Universal Credit, and a route to modelling the Child Maintenance Service calculation.
- Add a documentation page (`docs/book/programs/gov/hmrc/pensions-comparison-stbm.md`) comparing PolicyEngine UK's treatment of pension contributions in income tax with the Scottish Tax-Benefit Model's source code, including a gap both share: contributions do not reduce adjusted net income for the personal allowance taper.
- Add a documentation page at `docs/book/programs/gov/hmrc/pension-tax-relief.md` explaining how PolicyEngine UK models personal pension tax relief (full marginal-rate reduction in taxable income via `pension_contributions_relief`, with separate annual-allowance excess charge via `personal_pension_contributions_tax`), and clarifying that the model correctly reports the *total* relief (both relief-at-source + higher-rate top-up combined) for the scenarios reported in #704.
- Added a plan for a reform impacts dashboard (#806) at `docs/book/validation/reform-impacts-dashboard-plan.md`, tracking the regression fixtures in `reforms_config.yaml` over model and dataset versions.
- Documented how capital gains are modelled and imputed (#818, #817) at `docs/book/assumptions/capital-gains-distribution-plan.md`, including the Microcosm UK stages that now fit gains jointly to HMRC Table 3 and what is left to do.
- Add a planning docs page (`docs/book/assumptions/non-uk-benefit-receipt-plan.md`) on benefit spending that does not reach UK private households (payments abroad, institutions, fraud and error) and how calibration targets should exclude it.
- Add a planning docs page (`docs/book/policy/indirect-tax-effects-plan.md`) on letting indirect tax revenue respond to direct tax reforms through a consumption elasticity, from a single household-level factor to per-category elasticities and a link to `consumer_incident_tax_revenue_change`.
- Documented the Ubuntu vs macOS reproducibility issue (#1209) at `docs/book/validation/ubuntu-vs-macos.md`: the import-time uprating cause, how it was resolved, and the October 2026 check that the parameter tree is byte-identical across macOS and Linux.
- Add a planning docs page for firm-level VAT (`docs/book/programs/gov/hmrc/firm-vat.md`): a proposed `Firm` entity, the registration threshold and supply split, output, input and net VAT, the data needed for a synthetic firm panel, and open questions.
- Added an effective take-up analysis plan (docs/book/assumptions/takeup-analysis-plan.md) listing each programme's take-up flag, reference parameter and current handling, where the data builds' seed rates live, and how to measure drift from them.
- Added a child poverty validation page (docs/book/validation/child-poverty-tcl.md) comparing the two-child limit removal on Microcosm UK 2024-25 (about 463,000 children lifted after housing costs, £3.26bn in 2029-30) with the DWP, Budget 2025 (OBR-certified) and Resolution Foundation estimates.
- Added a UK pipeline alignment planning page (docs/book/assumptions/uk-pipeline-alignment-plan.md): the model-side take-up gap still open, and what Microcosm UK now covers (reported-anchored take-up, the SPI stage-2 fill).
- Documented the policyengine.py household-impact zero-return diagnosis (docs/book/validation/policyengine-py-household-impact.md); the UK model returns the expected values, re-checked on 2.123.7.
- Add a planning docs page (`docs/book/assumptions/mp30k-uk-switch-plan.md`) setting out the gates and rollback path for changing the default dataset. It was written for Microplex UK and now applies to its successor, Microcosm UK.

### Fixed

- Stack capital gains on top of taxable income when splitting them between the higher and additional CGT bands, so reforms to either rate no longer give every gainer the whole higher band, and set the annual exempt amount against the gains where each pound saves most tax.
- - Northern Ireland Local Housing Allowance rates now follow new gov.dfc.LHA.freeze and gov.dfc.LHA.percentile parameters, so reforms to gov.dwp.LHA.freeze and gov.dwp.LHA.percentile change Great Britain rates only.


## [2.142.0] - 2026-10-21

### Added

- - Add `defined_benefit_pension_share`, `defined_benefit_pension_contributions` and `defined_benefit_pension_input_amount`, so data can say which workplace pension contributions go to defined-benefit arrangements and supply their statutory pension input amount (Finance Act 2004 s. 234) for the annual allowance. Where the input amount is not supplied it is those contributions times `gov.simulation.pensions.defined_benefit_input_per_contribution`, set at 1 from the accrual and contribution rates of the main public service schemes.

### Changed

- - Estimate unused annual allowance carried forward (Finance Act 2004 s. 228A) from 2020-21 where none is supplied, instead of nil: each of the five previous years' pension input is this year's times `gov.simulation.pensions.prior_year_input_ratio` (1), with incomes and input deflated by average earnings growth, against that year's tapered allowance, used earliest first (s. 228A(7)).

### Fixed

- - Use one definition of relevant UK earnings (Finance Act 2004 s. 189(2)) for pension contribution relief, the annual allowance income tests and the pension deduction in adjusted total income: employment income after allowable expenses but before pension deductions, and trading profits after capital allowances and the trading allowance but before losses brought forward. Relief previously counted pay before expenses and trading profits before capital allowances and the trading allowance.
- - Uprate water and sewerage charges by country when a dataset is projected: England and Wales by Ofwat's average bills, Scotland by a new Scottish Water series (8.8% in 2024-25, 9.9% in 2025-26 and 8.67% in 2026-27, then the CPI + 2% cap in WICS's draft 2027-33 determination), and Northern Ireland, which has no domestic water charges, not at all. The charges were previously held flat to 2030 and then grown by the England and Wales series everywhere.
- - Derive the Universal Credit benefit cap's earnings exception threshold each year from the national living wage: the pay for 16 hours a week, times 52 and divided by 12, with any fraction of a pound disregarded (Universal Credit Regulations 2013 regs. 82(1)(a) and 6(1A)(za)), and a fixed £430 a month before April 2017. It was fixed at the 2025-26 figure of £10,152 a year for every year; it is now £9,516 in 2024-25 and £10,572 in 2026-27. The national living wage parameter ends at its April 2026 rate, so the threshold stays at £10,572 in later years until that parameter is projected.


## [2.141.12] - 2026-10-21

### Fixed

- - Fixed the Carer's Allowance earnings-limit property test to count pence in the precision the model stores earnings in (float32), as the formula does, so a draw whose float32 arithmetic rounds across a penny boundary no longer fails at random.


## [2.141.11] - 2026-10-21

### Fixed

- - Indexed the annual savings starting-rate limit by September CPI from 2031–32, with statutory £10 rounding after the freeze.


## [2.141.10] - 2026-10-21

### Changed

- - Reuse Pension Credit earnings tax calculations when checking Universal Credit housing contribution exemptions.

### Fixed

- Apply the Pension Credit earnings disregards of SPC Regs 2002 Schedule VI: 20 pounds a week for lone parents, carers and claimants or partners on a listed disability benefit (including working tax credit with a disability element) or certified blind, otherwise 5 pounds (single) or 10 pounds (couple), capped at net earnings. Employed earnings are net of the income tax they add; self-employed earnings, in Pension Credit income too, are net of the notional tax and contributions of the Computation of Earnings Regulations 1996 reg. 14. The Housing Benefit savings-credit-only route now deducts only the higher Housing Benefit disregards.


## [2.141.9] - 2026-10-21

### Fixed

- Council Tax Reduction income now counts the applicant's and partner's industrial injuries disablement benefit, severe disablement allowance and incapacity benefit in every scheme (SI 2012/2885 Sch 1 para 16; SI 2012/2886 Sch paras 39 and 54; WSI 2013/3029 Sch 1 para 10 and Sch 6 para 17; SSI 2012/319 reg 27; SSI 2021/249 reg 57).


## [2.141.8] - 2026-10-21

### Changed

- Clarify domestic and overseas carbon flows and household incidence, including imported emissions in the consumption footprint and the chart's 2019 DEFRA fallback intensities.
- Use public Core operations for UK parameter initialization and dated-cache clearing while preserving parameter and reform behavior.

### Fixed

- Updated recent residential SDLT purchase schedules and applied the inclusive first-time-buyer price maximum, retaining annual sampling and contract-protection limitations.
- - Kept the pension salary-sacrifice cap in National Insurance earnings without inflating ordinary pay or member pension contributions, retained actual supplied ordinary returns in the annual-allowance calculations, and preserved the childcare income tests in #2173.


## [2.141.7] - 2026-10-21

### Fixed

- - Added the 2022–23 annual employee National Insurance schedule for explicitly declared full-year category A directors in one employment, preserving ordinary employees and other years.
- - Corrected the JSA, ESA and DLA program registry variable mappings, narrowed Benefit Cap's parameter prefix to its own subtree, removed Maternity Allowance's unrelated DWP parameter prefix, and added validation of all declared registry variables and parameter prefixes.
- - Reject data-axis aggregate-impact comparisons when either measurement omits its Python version or machine identity.


## [2.141.6] - 2026-10-20

### Fixed

- - Uprate `water_and_sewerage_charges`, `housing_service_charges` and `pension_contributions_via_salary_sacrifice`, which declared an uprating index but were absent from `uprating_indices.yaml` and so stayed flat through 2030. Also uprate twelve columns added since with the same gap, each by the index it declares: `cash_isa`, `stocks_and_shares_isa`, `mortgage_debt`, `consumer_debt`, `rent_paid_as_boarder`, `rent_paid_as_lodger`, `owned_company_capital`, `owned_company_holding_value` and `owned_company_trade_assets` (per-capita GDP) and `self_employment_gross_receipts` and `owned_company_income_share` (per-capita mixed income), plus `pension_contributions_via_salary_sacrifice_pre_2015` (average earnings). Adds a code-health test asserting that every variable declaring `uprating` appears in that file under the matching index, so the gap fails at the point it is introduced. `rail_usage` is excluded because its declared index is a cumulative level rather than a year-on-year rate, and the three energy columns because the data build already prices them (#1868). Updates Ofwat water bill growth to the published 27% for 2025-26 (was the 26% forecast) and 5.4% for 2026-27 (was a 5.5% projection), and documents the sources and vintage of the water bill and population growth series.
- - Limited the ordinary income-tax loss-cap pension uplift above earnings to relief-at-source contributions.


## [2.141.5] - 2026-10-20

### Fixed

- Means-test the Council Tax Reduction applicant and their partner rather than the benefit unit's claimant and partner, so a household head who is liable for the council tax but shares a benefit unit with a young couple is assessed on her own income, allowance, premiums and exemption.


## [2.141.4] - 2026-10-20

### Fixed

- A before-load `Scenario` change to DfE, DHSC or DfT spending now constructs: `adjust_budgets` skips a year with no allocation instead of writing NaN, and scales each year's allocation by that year's own budget change without carrying an earlier year's change forward.


## [2.141.3] - 2026-10-20

### Fixed

- - The Aggregate impact report now compares a pull request's merge commit with that commit's first parent, the tip of the branch it merges into. It used the event's `pull_request.base.sha`, which lags that branch once it moves on, so newer merges to `main` were counted as the pull request's impact.
- - Fixed Universal Credit deductions and benefit cap reductions to report what the award actually loses under a protected minimum floor, so the components sum to the reduction applied instead of over-reporting it. Where the floor binds, deductions are met first and the cap reduction absorbs the rest, however heavily the award is capped.
  - Added `uc_benefit_cap_reduction_after_floor`, the benefit cap reduction applied to a Universal Credit award after the protected floor and bounded by the award, leaving the regulation 81 amount `uc_benefit_cap_reduction` gross.
  - Fixed a protected floor above 1 adding money to Universal Credit awards, by clamping the permitted reduction at zero.
  - Fixed Universal Credit deductions applying to benefit units that do not claim Universal Credit. Deductions and the applied cap reduction use the same claim test as the award (`claims_universal_credit`), so a claim made when legacy benefits close keeps both.
  - Corrected the effective date of the 25% deductions cap to 12 April 2021, and the one-penny minimum payable citation to Schedule 6, paragraph 3(1)(a) of SI 2013/380.


## [2.141.2] - 2026-10-20

### Fixed

- - Council Tax Reduction and Income Support read their own pension contribution deduction shares (one-half in each scheme) instead of a hard-coded 0.5, and the Council Tax Reduction pensioner earnings disregards cap at net earnings with the scheme's own share, so a reform of Housing Benefit's share no longer moves them.
- - Carer's Allowance earnings read their pension contribution deduction share (one-half, Computation of Earnings Regulations 1996 regs. 10(4)(b) and 13) from a new parameter, `gov.dwp.carers_allowance.pension_contribution_deduction_rate`, instead of a hard-coded 0.5, so the share can be reformed.


## [2.141.1] - 2026-10-20

### Fixed

- Give pension-age Housing Benefit claimants who attained State Pension age on or after 1 April 2021 (and couples who both did) the lower personal allowance in SI 2006/214 Sch 3 para 1(1)(c) and (2)(c), £238.00 and £363.25 a week in 2026-27, instead of the £256.00 and £383.35 kept by earlier cohorts. England's pensioner Council Tax Reduction applies the same split (SI 2012/2885 Sch 2 para 1); Scotland and Wales keep one rate. Adds `state_pension_age_date`, the day each person attains State Pension age.


## [2.141.0] - 2026-10-20

### Fixed

- - Pension Credit income now counts industrial injuries disablement benefit, severe disablement allowance, incapacity benefit and maternity allowance (SPC Regs 2002 reg 15(1)); Savings Credit treats working tax credit, incapacity benefit, severe disablement allowance and maternity allowance as non-qualifying income (reg 9); Housing Benefit income now counts industrial injuries disablement benefit, severe disablement allowance and incapacity benefit.
- - Count war disablement pensions, war widow's or widower's pensions and Armed Forces Compensation Scheme guaranteed income payments of the claimant and partner in Pension Credit income, each payment less £10 a week (State Pension Credit Regulations 2002 Sch. IV para. 1). Housing Benefit and Council Tax Reduction continue to disregard them in full, including where they take the Pension Credit assessment of a savings-credit-only award.

### Removed

- - Removed the unused duplicate parameter `gov.dwp.pension_credit.income.savings_credit_excluded_sources`; `gov.dwp.pension_credit.savings_credit.excluded_income` is the list the model reads.


## [2.140.1] - 2026-10-20

### Fixed

- - Fixed Housing Benefit applicable income to use the configured pension contribution deduction rate, preserving the current 50% deduction.
- Preserve dataset-supplied values for variables with formulas in default input DataFrame exports, so reloading an export retains inputs such as reported State Pension. Exclude calculated caches and model-generated pseudo-inputs while retaining recorded input storage and branch precedence.
- - Based TV licence charges on licensable viewing and corrected the HBAI free-licence value.


## [2.140.0] - 2026-10-20

### Added

- Added normalized annual BHC and AHC squared poverty-gap components and documented person-weighted aggregation and undefined poverty-line handling.
- - Added a configurable Income Support withdrawal rate, preserving the existing 100% default.

### Fixed

- Use Scotland's working-age Council Tax Reduction young-person definition for the severe disability premium's non-dependant test within the applicant's benefit unit, retaining existing looked-after and other-benefit-unit treatment.
- Count Incapacity Benefit and Severe Disablement Allowance as Universal Credit unearned income from the GB transitional commencement, preserving earlier history and the existing annual-model limitations.
- Fix stale construction-time reform wrappers after foreign writes or direct edits while preserving copied scenarios and constructor readings; document mixed-composite replay, indexed-threshold construction and the existing rejection of built overrides whose keys contain no 1 January annual value.


## [2.139.5] - 2026-10-20

### Changed

- - Documented employer NI incidence assumptions, input handling, revenue measures and current household examples.

### Fixed

- - Separated Universal Credit's higher disabled child condition from tax credits, included certified blindness, and prevented the lower and higher additions from stacking.
- - Corrected Working Tax Credit eligibility so age, disability and hours conditions applied to the same claimant or partner, while preserving the parental combined-hours and partner-exception routes.
- - Restricted the Child Tax Credit family element to families responsible for a qualifying child or young person born before 6 April 2017, while preserving earlier supported years.
- - Excluded Child Benefit from Great Britain's pensioner Council Tax Reduction general-rule income, preserving working-age and statutory-pay treatment.


## [2.139.4] - 2026-10-19

### Fixed

- - Corrected dividend income-tax band thresholds from 2016 to 2025 to use their statutory tax-year dates.
- - Corrected historical Care to Learn weekly caps while preserving the existing annual date approximation.
- - Exempted non-dependants responsible for a child under five from Universal Credit housing cost contributions.
- - Applied the shared Pension Credit eligibility conditions to computed Savings Credit amounts.
- - Included statutory sick and maternity pay in the relevant earnings limits for pension contribution relief and annual-allowance income tests.


## [2.139.3] - 2026-10-19

### Fixed

- - Updated Welsh residential Land Transaction Tax tables for annual model years from 2023 (main rates) and 2025 (higher rates), retaining their statutory change dates.


## [2.139.2] - 2026-10-19

### Fixed

- - Updated the Scottish Additional Dwelling Supplement to 8% for annual model years from 2025, retaining its statutory 5 December 2024 parameter date.
- - Reduced the savings starting-rate band from the first pound of taxable non-savings income, correcting savings tax on mixed incomes.
- - Added migration directions for saved reforms using the removed couple carer premium parameter.
- - Fixed group inputs being assigned to the wrong benefit unit or household when dataset tables were not sorted by identifier.
- - Froze the Scottish higher, advanced and top income tax thresholds through 2028-29 under the announced Budget policy, with subsequent CPI projections starting from the frozen amounts.


## [2.139.1] - 2026-10-19

### Fixed

- - Corrected OBR labour supply grouping so cohabiting couples receive the same demographic coefficients as married couples.
- - Corrected the 2016-17 personal allowance to £11,000, fixing income tax calculations for that tax year.
- - Corrected Carer's Allowance earnings to deduct notional Class 2 and Class 4 National Insurance only when the carer is liable for those contributions.
- - Corrected residential property uprating and the High Value Council Tax Surcharge's 2026 valuation conversion to use the OBR house-price index.
  - Aligned projected additional-dwelling purchase prices with residential house-price growth.
  - Preserved exact 2026 surcharge-band classifications in later-year property projections without rounding household valuations.


## [2.139.0] - 2026-10-19

### Added

- Record the unused FYE 2019 joint Income Support/income-related ESA caseload take-up benchmark with its publication-date availability and sampling interval.

### Fixed

- - Count other investment income (National Savings, securities and trust interest) in `total_income`, which income tax already charges, so post-tax income and the Winter Fuel Payment income test see it. Housing Benefit and national Council Tax Reduction non-dependant deductions keep banding on income without it until the remunerative-work test is modelled (#2007) (#2174).
  - Keep the Winter Fuel Payment for a pensioner whose total income is exactly £35,000: the winter fuel payment charge applies only where total income exceeds £35,000 (ITEPA 2003 s.681I(1)(b)).


## [2.138.0] - 2026-10-19

### Added

- Document the field-specific handling of negative FRS tax, benefit and income amounts, with pinned source code and the boundary between raw survey fields and model inputs.

### Fixed

- Document parameter description conventions and validate year-zero YAML, required descriptions and malformed files without silently skipping them.


## [2.137.1] - 2026-10-19

### Changed

- - Clarified the Pension Credit qualifying-age documentation for men born on 6 November 1953, who reach it at their State Pension age of 65.
- - Documented historical Housing Benefit child personal allowance rules and their deferred implementation.

### Fixed

- - Updated England childcare entitlement valuations to the published 2025–26 and 2026–27 national-average funding rates.
- - Fixed non-finite wealth and consumption tax incidence when dataset-weighted totals were zero.


## [2.137.0] - 2026-10-19

### Added

- Compare two datasets on one model with the aggregate-impact tool: measure an unpinned built file by its SHA-256, and `compare --axis data` fails unless both sides ran the same model, runtime, partition and metric definitions.


## [2.136.1] - 2026-10-19

### Fixed

- - Fixed Universal Credit capital assessment so reported financial savings do not suppress countable property, with assessment-year sale-expense and secured-debt valuation and property allocation independent of financial reports. Retained the inherited residual financial convention, including subtraction of complete overrides from the financial pool, and company substitution after ordinary-source overrides, and documented the legacy pension-proxy limitation. Complete overrides consume their owners' disregarded company holdings once. Override floors and separate holding deductions share one household corporate-wealth budget proportionally, preventing inconsistent holdings from consuming ordinary savings. Bounded each holding before that budget to isolate negative and infinite inputs from other units' capital.


## [2.136.0] - 2026-10-18

### Added

- - Added an aggregate-impact report (`python -m policyengine_uk.utils.aggregate_impact`) that measures a model checkout on the pinned certified dataset and compares base with head: receipts by tax head, spending and caseloads, poverty, inequality, deciles and the standard reform costings over 2025-26 to 2031-32, with accounting identities and a counted-once check against a reviewed fiscal partition (`policyengine_uk/data/fiscal_partition.yaml`).

### Changed

- - Microsimulation tests now run on the certified uk-data 1.58.1 dataset, pinned by commit and SHA-256, and fail instead of skipping when `POLICYENGINE_UK_REQUIRE_TEST_DATA` is set and the data is unavailable; the reform-cost fixtures are rebased onto it, keeping their earlier values as receipts.


## [2.135.7] - 2026-10-18

### Changed

- Split the undated VAT grossing factor `gov.simulation.microdata_vat_coverage` (0.38) into two documented factors: `gov.simulation.vat.household_share_of_receipts` (0.7, HMRC's share of VAT liabilities on household consumption) and `gov.simulation.vat.survey_consumption_coverage` (0.67, derived on Microcosm UK 2024-25 against OBR VAT receipts). Total VAT on that dataset now matches 2024-25 receipts instead of overshooting by 24%. `microdata_vat_coverage` is kept as a deprecated parameter equal to their product (0.469); a reform that sets it to another value still takes effect.

### Fixed

- - Add `war_widows_pension_reported` (CPI-uprated) and `war_widows_pension`, counted wherever `bsp` is, so datasets can move FRS benefit code 9 (War Widow's or Widower's Pension) out of `bsp_reported`. Bereavement Support Payment rates have been frozen since April 2017, but `bsp_reported` is about 90% war widow's pension in FRS 2024-25, so it keeps CPI uprating until the datasets split the two (#2381). Results are unchanged for existing datasets.


## [2.135.6] - 2026-10-17

### Fixed

- - Corrected the pension annual allowance taper to use separate threshold and adjusted income tests, including employer pension inputs, full salary sacrifice before the NICs exemption cap and gross pension relief. Applied whole-pound rounding and the statutory limits from 2016–17 onwards.
  - Removed the NICs-only salary-sacrifice reclassification from the taper income tests, including post-75 and basic relief-at-source cases.
  - Excluded member contributions made at 75 or over from the default DC pension input while retaining all employer contributions and salary sacrifice.
  - Recomputed income-dependent trading-loss relief from actual income for both annual allowance income tests, including the general-income and relief-cap limits.
  - Limited trading-loss relief after relievable net-pay contributions in every year and kept supplied adjusted-net-income inputs independent of the NICs cap.
  - Restricted the basic pension-relief uplift above earnings to relief at source when rebuilding the annual allowance trading-loss cap.


## [2.135.5] - 2026-10-17

### Fixed

- - A clone or branch that applies a reform now links the tax-benefit system to itself while it does, so a reform that sets inputs, such as `disable_simulated_benefits`, sets the clone's or branch's inputs and never its parent's. A reform applied after the simulation is built (one passed as `reform=`, or applied to a built simulation, clone or branch) now keeps through `reset_calculations` (and, before policyengine-core 3.33.0, `derivative`) every input it stores and leaves in place, however it stores it, including one that replaces an input set since the build; an input set since the build that the reform did not store is still reset, as before, unless the reform stores an input of the same variable (a reset keeps or clears whole variables).
  - Under `disable_simulated_benefits`, set the claimant's and partner's income-related ESA and income-based JSA (`claimant_or_partner_esa_income`, `claimant_or_partner_jsa_income`) for each year from the dataset-year reports of whoever is the claimant or partner that year, and set Income Support from their reports alone. The reform holds each benefit at its dataset-year amount while the reported amounts are uprated, so in a later year the stored award matched neither reading of the reports and another member's award was taken to be the claimant's. Another member's own Income Support report is left out of household income, as it is with the reform off, where Income Support is calculated only for the claimant's family.
  - Under `disable_simulated_benefits`, no family is moved off its legacy benefits: the reform holds `legacy_benefits_closed` false for its ten years, since it pays every reported legacy award and Universal Credit in every year. So, after the closure of income-based JSA and Income Support from April 2026, an adult outside the couple is still on the income-related ESA the reform pays them, and the closure ends no family's Housing Benefit or tax credit eligibility and prompts no Universal Credit claim. Only the closure is held: the model's other rules still apply, though the reform pays the amounts reported. So a family the model has claim Universal Credit anyway is still not eligible for Housing Benefit or tax credits, and an adult outside the couple is on the income-based JSA they report, as their own claim, only in the years the model has the scheme open (to 2025); the claimant and partner are on the award the reform holds for them.
  - Under `disable_simulated_benefits`, count a Scottish carer's reported Carer's Allowance once. The reform set `carers_allowance` from the report in every country and left `carer_support_payment` simulated, so from 2025, when the model pays a carer in Scotland Carer Support Payment in place of Carer's Allowance, a Scottish carer was paid both. Now, as with the winter heating payments, in each year the report is the `carer_support_payment` of a carer living in Scotland that year, from 2025, and their `carers_allowance` before then, and everyone else's `carers_allowance`; neither benefit is simulated beside it. The entitlements before the overlapping-benefit reduction stay the model's for both. This split and the winter heating one read where the household lives in each year, as the model does, when the reform is applied, so a household that moves into or out of Scotland is paid under that year's scheme: before, both read the dataset year's country, so a carer who moved to Scotland was paid Carer's Allowance and lost the Scottish Carer Supplement.
  - Neutralizing `esa_income` or `jsa_income` also neutralizes the claimant's and partner's award, so an award entered for them, or set by the reform, no longer outlives the benefit it is part of.
  - Read the claimant's and partner's income-related ESA and income-based JSA in the benefit cap (its total of welfare benefits, and the ESA support component exemptions from both the Universal Credit and Housing Benefit caps) from `claimant_or_partner_esa_income` and `claimant_or_partner_jsa_income` wherever the cap's couple is the claimant and partner. Under `disable_simulated_benefits` the cap read an award held for another member of the benefit unit (a non-dependent adult claiming in their own right) as the couple's in every year after the dataset year, so it raised the cap's total and could exempt a claimant with a support component who receives no ESA. An award entered for those variables directly now reaches the cap too, and an award within half a penny of zero is no award there, as elsewhere. A Universal Credit couple that is not the claimant and partner (only with `is_uc_claimant` or `is_uc_assessed_claimant` entered, or more than two members entered as claimant or partner) is still read from `esa_income` and `jsa_income` by value.
  - Read the claimant's and partner's income-related ESA and income-based JSA in `income_support_eligible` from `claimant_or_partner_esa_income` and `claimant_or_partner_jsa_income`, as the means tests and passports do, so an award entered for them directly, or set by the reform, is read the same way everywhere. The two variables share one formula, which now treats an award within half a penny of zero as no award, as `income_support_eligible` did, so the float residual left by reports that exactly match the tariff income is no longer the claimant's or partner's award, and no passport or status that reads their award counts it. A member outside the couple is still on their own award as before: it is read from their own report, without that rule. When `esa_income` or `jsa_income` holds the plain total of the reported awards, Income Support now reads the plain total of the claimant's and partner's reports, as the two variables already did; it used to read their award after the capital test.


## [2.135.4] - 2026-10-17

### Changed

- - Tests cover more release manifests that pypi-state must refuse (a missing, repeated or unreadable entry), the manifest check-dist writes being the one pypi-state reads, and agreement with a clean dist under every --require state.


## [2.135.3] - 2026-10-17

### Fixed

- - Fixed standalone dated-reform modifiers silently dropping parameter changes, warned when UC rebalancing supersedes an LCWRA amount reform, and restored new-claimant draws for data-built core simulations.
  - Preserved standalone modifier order across repeated and reordered reforms and retained no-op behavior for already-effective reforms on copies.
  - Deferred LCWRA override warnings until standalone tuple and sum modifiers finish, with one warning per amount-reform application.
  - Preserved callback-only Scenario.apply compatibility for lightweight simulation objects without a tax-benefit system.
  - Replayed mixed statutory and legacy modifiers in their requested order, restricting composite no-ops to exact latest write sequences with current values.


## [2.135.2] - 2026-10-17

### Fixed

- - The release workflow's PyPI checks compare PyPI with the manifest of the files it built and tested, written before publishing, so the attestation files trusted publishing adds to dist no longer fail the release after upload, and releases are tagged and announced to policyengine.py again.


## [2.135.1] - 2026-10-17

### Fixed

- - Pay no Pension Credit child amount (SPC Regs 2002 Schedule IIA) to a family awarded child tax credit or working tax credit, including an award at a nil rate (reg 6(6)(d) and (11); TCA 2002 s.14(3)). The new variable `has_tax_credit_award` records the award.
  - Pay no Schedule IIA amount before it began on 1 February 2019 (SI 2018/676 reg 2). The new parameter `gov.dwp.pension_credit.guarantee_credit.child.in_effect` dates it.


## [2.135.0] - 2026-10-17

### Added

- Per-scheme benefit cap variables (`uc_benefit_cap`, `is_uc_benefit_cap_single_claimant_rate`, `is_uc_benefit_cap_exempt`, `is_uc_benefit_cap_exempt_earnings`, `is_uc_benefit_cap_exempt_specified_benefit`, `is_uc_benefit_cap_exempt_qualifying_age`, `uc_benefit_cap_reduction`; `housing_benefit_benefit_cap`, `is_housing_benefit_benefit_cap_single_claimant_rate`, `is_housing_benefit_benefit_cap_exempt`, `is_housing_benefit_benefit_cap_exempt_working_tax_credit`, `is_housing_benefit_benefit_cap_exempt_specified_benefit`, `housing_benefit_benefit_cap_reduction`; `benefit_cap_welfare_benefits`), with the parameter `gov.dwp.housing_benefit.minimum_weekly_amount`.

### Fixed

- Universal Credit and Housing Benefit each apply their own benefit cap. The UC cap (UC Regs 2013 regs 79-83) treats a member of a couple claiming as a single person (reg 3(3)) as a single claimant, lifts the cap for earnings and the LCWRA and carer elements but not for working tax credit, lifts it on age only where the single claimant or both joint claimants have reached the qualifying age for State Pension Credit (SI 2014/1230 reg 60C), and takes the childcare costs element off the reduction (reg 81). The HB cap (HB Regs 2006 Part 8A) treats that couple as a couple, lifts the cap for working tax credit and the benefits in reg 75F (the partner's included) but not for earnings or UC elements, does not reach pension-age claims (reg 5), and leaves at least 50 pence a week of HB (reg 75D(2)). A family paid both (Housing Benefit for specified or temporary accommodation alongside UC, which the model gives only when both are supplied) is capped once, through UC: UC counts the Housing Benefit as nil (reg 80(2A)) and the HB cap does not apply to a claimant receiving UC (reg 75F(1)(g)). The UC shared accommodation test (`is_lha_shared_accommodation_rate_specified_renter`, UC Sch 4 paras 27-29) applies reg 3(3) whatever legacy benefits the family reports, and armed forces independence payment now excepts a renter under 35 from it (UC reg 2). Armed forces independence payment lifts the UC cap only when a claimant receives it (UC reg 83(1)(c) with reg 2), no longer when a young person does, and lifts the HB cap when the claimant, the partner or a young person they are responsible for receives it (HB reg 75F(1)(ea)). The shared-rules stopgap for reg 3(3) single claims (`stays_on_legacy_benefits` and the two helpers built on it) is gone.

### Removed

- The shared benefit cap variables `benefit_cap`, `is_benefit_cap_exempt`, `is_benefit_cap_exempt_earnings`, `is_benefit_cap_exempt_health_disability`, `is_benefit_cap_exempt_other` and `is_benefit_cap_single_claimant_rate`, replaced by each scheme's own. `benefit_cap_reduction` remains as the sum of the Universal Credit and Housing Benefit reductions.


## [2.134.9] - 2026-10-16

### Fixed

- - After a dated reform to the personal allowance or the basic rate limit (indexed by ITA 2007 ss57 and 21) or to the NICs secondary threshold ends, indexation now resumes from the changed amount, as it does after the Finance Act 2021 freeze. The NICs thresholds aligned with the allowance and limit follow them, and one changed on its own is aligned again afterwards. Uprated amounts such as benefit rates still return to their uprated path.


## [2.134.8] - 2026-10-16

### Fixed

- - Deducted relieved pension contributions from adjusted net income so that the Personal Allowance taper and High Income Child Benefit Charge reflect pension relief, while retaining a single deduction from the income tax base and restoring pension relief consistently for supplied ANI in the marriage-neutral reform.


## [2.134.7] - 2026-10-16

### Fixed

- - A dated reform starting exactly on a parameter's first stated date no longer has its value backdated to the years before it.


## [2.134.6] - 2026-10-16

### Fixed

- - Applied the Universal Credit Act 2025 standard allowance uplifts for 2027-28 to 2029-30 through a dedicated uprating index under `gov.economic_assumptions.indices`, including when dated reforms rebuild parameters, while preserving the legislated 2026-27 rates.


## [2.134.5] - 2026-10-16

### Fixed

- - Limited pension contributions relief by relevant UK earnings (or the £3,600 basic amount through relief at source) instead of the annual allowance. Calculated the annual allowance charge across UK or Scottish tax bands with unused allowance carried forward, applying the statutory named-rate ordinary-income condition to the RAS band extension and preserving Gift Aid's separate gross band extension. Separate savings and UK property rates do not establish RAS eligibility.


## [2.134.4] - 2026-10-16

### Fixed

- - From 2030-31, keep paying pre-2026 (protected) Universal Credit LCWRA claimants the protected amount, uprated from its 2029-30 level by the LCWRA element's uprating index, and new claimants the new-claimant amount. The rebalancing scenario used to stop in 2029-30, so every claimant fell to the new-claimant amount (a protected claimant from £457.15 to £235.86 a month). The new-claimant share is now the parameter `gov.dwp.universal_credit.rebalancing.new_claimant_share`, held at 22% after 2029-30.


## [2.134.3] - 2026-10-16

### Fixed

- - Corrected the Scottish 48% top-rate threshold to £125,140 of taxable income for 2024–25, 2025–26 and 2026–27, accounting for the fully withdrawn personal allowance.


## [2.134.2] - 2026-10-15

### Fixed

- - Hold the Universal Credit LCWRA element at £217.26 a month for 2026-27 to 2029-30, as Universal Credit Act 2025 s. 3 freezes it, and uprate it from that amount by the benefit uprating index from 2030-31. It was CPI-uprated from 2027-28. The freeze is `gov.dwp.universal_credit.rebalancing.health_element_freeze` and applies while the rebalancing reforms are active. The amount the rebalancing scenario pays new claimants (`rebalancing.new_claimant_health_element`) follows the same path, so lifting the freeze reaches them.


## [2.134.1] - 2026-10-15

### Fixed

- Stop charging a household's whole stock of other residential and non-residential property as a purchase whenever it buys its main residence. `property_purchased` now sets only the main-residence purchase; `additional_residential_property_purchased` (the price of one additional dwelling, charged at the higher rates for additional dwellings) and `non_residential_property_purchased` are inputs, nil unless set directly or imputed by a dataset, and are uprated like the property stocks when a dataset supplies them.


## [2.134.0] - 2026-10-15

### Added

- - Added `capital_gains_response_assumption` (`policyengine_uk.utils.capital_gains`), which reports the capital gains realisation response a simulation applies in a year (the convention, each elasticity and where it came from), and `CapitalGainsResponseWarning`, issued when an `mtr_elasticity` applies in place of the retention-rate default.

### Changed

- - Made a retention-rate elasticity of 1.0 the default capital gains realisation response (`gov.simulation.capital_gains_responses.elasticity`, previously 0), the central value Advani, Lonsdale and Summers (2024, pp. 36-37) use for the medium-term effect of a package that also broadens the base, with 0.5 and 2.0 as sensitivities. For a rate change alone their reasoning points to a higher value, and responses in the first year can be larger, so the default can overstate what a rate rise raises; for a large rise it can even give the opposite sign to official costings. CGT reforms are no longer costed statically unless the elasticity is set to 0, and gains qualifying for Business Asset Disposal Relief take the same 1.0. Reforms to income tax bands and allowances also move realised gains, by changing the rate gains are taxed at, so costings that include CGT move too. Household net income counts gains no longer realised as income lost, so household and distributional results for these reforms change as well as revenue. An `mtr_elasticity` set while the retention-rate settings keep their defaults now applies alone in its periods, with a `CapitalGainsResponseWarning`; retention-rate settings changed to nonzero values still raise alongside it. Simulations that apply their baseline's rules (any simulation without a reform, and a reform's own baseline) and populations without gains no longer measure marginal rates on gains, and marginal tax rates on earnings hold realised gains fixed instead of measuring the response again at the higher pay. `marginal_tax_rate_on_capital_gains` now measures the rise in capital gains tax rather than the fall in household net income, which gives the same rate at about a sixth of the cost.


## [2.133.0] - 2026-10-15

### Added

- - Added `policyengine_uk.utils.measurement_branches`: `measurement_branch`, which measures a simulation's results at set inputs in a branch with every behavioural response switched off, and `held_behavioural_responses` and `hold_behavioural_responses`, which hold the responses fixed in a branch that steps an input to measure a marginal rate.

### Fixed

- - Measured the elasticity-based labour supply responses against the reform's baseline simulation rather than a copy of the reform, so a reform that changes marginal rates or net income now gets a response when `gov.simulation.labour_supply_responses` elasticities are set. The labour supply and capital gains measurements now start from what their simulation was given, not what it had already calculated, and hold every behavioural response at zero, so neither response depends on what was calculated first or includes the other. Marginal tax rates (on earnings, on employer cost and on capital gains) hold every behavioural response at the simulation's values in the branches where they step an input, instead of measuring the responses again there. A branch that shares its simulation's rules, such as the Pension Credit branch of the UC non-dependant exemption, takes the simulation's labour supply response instead of measuring it again, and a labour supply term whose elasticity is zero is zero without a measurement.


## [2.132.6] - 2026-10-15

### Fixed

- `Scenario.apply` on a built simulation now changes the parameter a deprecated `labor_supply_responses` path copies, as constructing the simulation with the scenario does; it used to edit only the alias copy, which formulas do not read, unless the scenario had been summed.


## [2.132.5] - 2026-10-15

### Fixed

- - Fixed loading local multi-year H5 datasets saved by `UKMultiYearDataset.save` by distinguishing yearly groups from single-year pandas tables.


## [2.132.4] - 2026-10-15

### Fixed

- - HBAI household net income before housing costs now resets a negative figure to zero, as HBAI does; income after housing costs, deciles, poverty flags and poverty gaps follow from the reset figure. Poverty headcounts do not change while both person-weighted BHC and AHC median incomes are positive (as on the enhanced FRS); poverty gaps fall and income totals rise by the sum of the negative incomes. Households whose income is reset now count in the bottom income decile instead of being left out with decile -1, as long as households at zero hold at most a tenth of people, so bottom-decile figures move. The figure before the reset is the new `hbai_household_net_income_before_reset_to_zero`, which the labour supply responses use, so they are unchanged.


## [2.132.3] - 2026-10-15

### Fixed

- Dataset caching no longer couples a macro scenario to other simulations: a scenario built first left its projected incomes for its own baseline and every later simulation from the same `hf://` or `gs://` dataset, and one built after a baseline got current law's data. Dated parameter changes that change what the dataset projection reads, such as a reform dict setting an OBR growth rate for a year, are now written before the data is built, so incomes, rents and council tax follow them.


## [2.132.2] - 2026-10-15

### Changed

- - Added Winter Fuel Payment and Pension Age Winter Heating Payment tests for couples on Income Support, income-based jobseeker's allowance and income-related employment and support allowance: couples of pensionable age, who get one payment, and couples whose claimant is under pensionable age, in the 2024 and 2025 qualifying weeks.


## [2.132.1] - 2026-10-14

### Fixed

- - Removed the projection-horizon job's working notes (`REPORT.md` and `PROGRESS.md`), committed to the repository root by mistake with #2376, and made Lint fail when agent working notes are committed there.


## [2.132.0] - 2026-10-14

### Fixed

- - A sum of scenarios keeps the timing of each part's modifier. A part applied before data load, such as `no_economic_assumptions`, is still applied before it when added to a reform, so `no_economic_assumptions + reform` freezes the data as well as the parameters. Likewise a macro scenario applied before data load, plus a reform, projects the data with the macro growth. Modifiers of parts applied after data load, including ones that edit the data, still run after it. A sum with a part applied before data load applies all of its parameter changes first, as `+` merges them, so the data follows them all and a modifier's edits survive. A simulation with a scenario applied before data load no longer reads or writes the `hf://` and `gs://` dataset cache, so its projection no longer reaches its baseline or later simulations. The sum of scenarios that are all applied before data load is now applied before it. A sum now calls the modifiers its operands had when it was made. Its fields still hold the whole sum, and `Scenario.parts_by_data_load()` returns what is applied before and after data load.

### Removed

- - Removed `gov.simulation.labour_supply_responses.obr_elasticities` and its legacy alias `gov.simulation.labor_supply_responses.obr_elasticities`. Nothing read this switch, so setting it changed no output. A reform or saved policy that still names it now fails with directions to `gov.dynamic.obr_labour_supply_assumptions`, the switch under which `Simulation.apply_dynamics` applies the OBR labour supply elasticities.


## [2.131.2] - 2026-10-14

### Fixed

- - Fixed HBAI household income after housing costs to deduct ground rent and housing service charges, so equivalised AHC income and poverty measures include these costs.


## [2.131.1] - 2026-10-14

### Fixed

- A bare-year reform key, or a key dated 1 January, on the economic growth rates, the indices built from them and the household parameters now names that calendar year. A bare year used to name the fiscal year from 6 April, which moved the next year: a 2027 earnings growth rate showed as 2027's but moved the 2028 index and the April 2029 triple lock. A 1 January key used to override that one day after processing, which nothing built from the parameter read. A change to an uprated household parameter past its last stated value now leaves the years around it on their projected path instead of freezing them. Reforms to series built during processing (the triple lock rate, the indices, the lagged series) now uprate what is built from them. Deprecated `labor_supply_responses` paths in reform dicts reach the parameters formulas read, and changes to a parameter given by both its path and its alias are merged in order instead of one being silently dropped.


## [2.131.0] - 2026-10-14

### Added

- - Added Income Tax trade loss relief against general income under ITA 2007 s.64, subject to available net income and the s.24A relief cap.

### Changed

- - Uprated trading losses separately from profits, applied programme-specific UC and tax-credit income rules, and included losses as negative market and HBAI income. Income Tax carry-forward now uses only explicitly supplied unrelieved losses; Class 4 retains its separate automatic loss history.
  - Coordinated the taxpayer's trading allowance election with current-year Income Tax and Class 4 loss relief, retaining whichever gives the greater current-year income deduction.

### Fixed

- - Base the trading allowance election on losses supplied for that tax year, preserving earlier Class 4 loss balances when later loss inputs are unset.
- - Fixed Universal Credit trading-loss netting to include company trade results.


## [2.130.1] - 2026-10-14

### Fixed

- - Fixed the benefit-cap earnings exemption to count statutory pay and use Universal Credit's actual net earnings before the minimum income floor, with a pinned regression for the release failure.


## [2.130.0] - 2026-10-13

### Added

- - Universal Credit now applies regulation 77 to a person who stands as sole owner or partner of a company carrying on a trade or property business.
    - A trading company's income counts as their self-employed earnings on top of any pay from it. A company loss is set against the profit of any trade they carry on themselves, the tax and National Insurance on their trades come off that total, and a negative result counts as nil, so neither a loss nor the tax on a trade it cancels comes off their pay.
    - Only a claimant's or partner's company earnings reduce the award.
    - The minimum income floor applies when the trade is their main employment.
    - The company's capital replaces the value of their shares. Trade assets are disregarded while they work in the trade. In households with several benefit units, the shares leave the household's capital before it is shared out, including a dependant's, which count for nobody.
    - The intermediaries (IR35) exclusion follows reg. 77(5) as in force: Chapters 8 and 9 of ITEPA Part 2 until 27 November 2018, and Chapters 8 to 10 from main-employment activities from 28 November 2018. Annual simulations take the rule in force at the start of the year, so 2018 uses the earlier rule throughout.
    - New `owned_company_*` inputs describe the company. Every input defaults to no such company, so existing datasets are unchanged.
- - Added explicit, versioned capital-gains projection scenarios shared by dataset and household simulations, with population adjustments, bounded years, errors for direct reforms to generated paths and an experimental OBR EOT sensitivity.
  - Added per-variable and period application provenance distinguishing supplied inputs, applied projections and defaults, an explicit supplied-input flag, and a warning when supplied future gains bypass an explicitly selected projection, including annual inputs read by monthly calculations. Population rebuilds reset this provenance.
  - Added an experimental marker to projection metadata and cache fingerprints, set for the bundled OBR EOT sensitivity without changing its growth assumptions.


## [2.129.1] - 2026-10-13

### Fixed

- - End a reported income-related ESA award when the claimant is engaged in remunerative work or the partner is (Welfare Reform Act 2007 Sch 1 para 6(1)(e), (f)). For the claimant that is any paid work other than exempt work (ESA Regs 2008 reg 41(1)): work with earnings of no more than £20 a week, or of under 16 hours a week with earnings within 16 times the National Minimum Wage rounded up to the next 50p (£195.50 in 2025-26, £203.50 in 2026-27; reg 45(2), (4), (9A)). Earnings (new `esa_exempt_work_earnings`) are pay less PAYE and primary Class 1 on the pay alone and half the pension contributions (reg 96(3)), with statutory sick, maternity and paternity pay, which are not earnings (reg 95(2)(b)), adding neither to the pay nor to the tax and Class 1 taken off it, plus a self-employed profit less reg 99's notional basic-rate tax above the personal and blind person's allowances, main-rate Class 4 on the profit itself (reg 99(4)'s chargeable income, before capital allowances, the trading allowance and loss relief; reg 98(5)), Class 2 until 5 April 2024 (reg 99(3)(a); new `gov.dwp.ESA.income.self_employment_class_2.{deducted, above_lower_profits_threshold}`) and half the personal pension contributions (reg 98(3)), with no loss set against pay (reg 98(11)). The claimant's test is the new `esa_income_claimant_remunerative_work`. For the partner it is 24 hours a week or more (reg 42(1)), except for a carer (reg 43(2)(c)); hours come from the new `esa_income_remunerative_work_hours`.
  - End a reported income-based JSA award when the claimant works 16 hours a week or more (Jobseekers Act 1995 s.1(2)(e); JSA Regs 1996 reg 51(1)(a)) or the partner works 24 or more (s.3(1)(e); reg 51(1)(b)). A member of a joint-claim couple whose partner works 16 to under 24 hours can claim alone (reg 3E(2)(g)), so 24 hours is the limit for the other member of any couple. The JSA regulations have no exception for carers doing unrelated paid work. Hours come from the new `jsa_remunerative_work_hours`.
  - The claimant is a member who reports the award; when the claimant or partner reports one, only they are tested, so a non-dependant's award never changes theirs, other than through the legacy closure (`legacy_benefits_closed`), which reads every member's reports. The Income Support gate reads the screened awards. A member outside the couple, such as a non-dependent adult, claims in their own right, so `is_on_income_related_esa` and `is_on_income_based_jsa` test their own claim on their own work (the ESA claimant's exempt work limits, or JSA's 16 hours) as well as their report, tariff income and the capital limit: a working one's own report no longer exempts them from a council tax reduction non-dependant deduction, and a non-working one stays on their award when the claimant's own claim fails, though not once the family's legacy benefits have closed (`legacy_benefits_closed`), which the model applies to every member's award (a simplification: SI 2014/1230 reg 46(1) ends only the claimant's and partner's). New parameters `gov.dwp.ESA.exempt_work.{lower_earnings_limit, hours_limit, higher_earnings_limit}`, `gov.dwp.ESA.income.remunerative_work.partner_hours` and `gov.dwp.JSA.remunerative_work.{claimant_hours, partner_hours}`; the descriptions of `gov.dwp.JSA.hours.single` and `couple` now say what reg 51 sets.


## [2.129.0] - 2026-10-13

### Added

- - Add `esa_includes_support_component`: whether a person's employment and support allowance includes the support component. Datasets and users can supply it; otherwise it is assumed for anyone with an ESA award of their own. Household calculations with ESA outside the support group should set it to false.
  - Add `has_own_esa_award`: whether a person claims ESA themselves (a reported award, or a directly entered income-related award attributed to the claimant who heads the benefit unit).
  - Add `uc_limited_capability_for_work`: limited capability for work, for the Universal Credit work allowance, reduced minimum age, work preparation group and the partner's exception to the childcare work condition.

### Fixed

- - Lift the benefit cap for employment and support allowance only where the claimant's or partner's allowance includes the support component (HB Regs 2006 reg 75F(1)(a); UC Regs 2013 reg 83(1)(a)), for contributory and income-related ESA alike. Any income-related ESA, and any member's contributory ESA, used to lift it. Without other information the support component is assumed for a person with their own allowance, as for about nine in ten ESA recipients in the Family Resources Survey.
  - Lift the benefit cap for a disability or carer benefit only when the person the regulations name receives it: the claimant or partner for attendance allowance, industrial injuries benefit and armed forces compensation; also a child or young person they are responsible for, for disability living allowance; also a young person, for personal independence payment, Carer's Allowance and Carer Support Payment, and a Housing Benefit young person for armed forces independence payment. A 16-year-old who receives benefits in their own right or is looked after is not a young person here. The Universal Credit LCWRA and carer exceptions now need the element in the award: an element entered directly, or given by a reform's formula, lifts the cap when positive whatever the members' circumstances, and the element the model calculates lifts it unless only members who are not claimants have limited capability or caring responsibilities. This holds in 2026-2029 too: the Universal Credit rebalancing's rescaled LCWRA element is the model's own, not an entered one (`utils/supplied_inputs.set_model_value`). A partner who cannot be a joint claimant (UC Regs 2013 reg 3(3)) lifts no cap with their own benefits. For a family on Universal Credit the claimant and partner are the award's claimants (`is_uc_assessed_claimant`), otherwise Housing Benefit's claimant and partner; the two are the same unless `is_uc_claimant` is entered. A non-dependent adult's disability and carer benefits, ESA, disability flag and caring no longer lift the family's cap.
  - Count armed forces independence payment towards the benefit cap exception.
  - Take a person whose own ESA lacks the support component not to have limited capability for work-related activity (`uc_limited_capability_for_WRA`), whatever their disability flag, since that determination is what gives ESA the support component and Universal Credit takes it (UC Regs 2013 reg 40(1)(a)(ii)). Datasets flag every ESA recipient as disabled and the support component is assumed, so this changes nothing in the data until a dataset reports the ESA group.
  - Give the Universal Credit work allowance and reduced minimum age their own limited capability for work test (`uc_limited_capability_for_work`, UC Regs 2013 regs 8(1)(a), 22, 39): limited capability for work-related activity or the disability flag, so an ESA recipient outside the support group keeps both. The work preparation group (Welfare Reform Act 2012 s.21(1)(a)) and the partner's exception to the childcare work condition (UC Regs 2013 reg 32(1)(b)(i)) read it too, so a claimant flagged as disabled without limited capability for work-related activity is in the work preparation group, outside the minimum income floor, and as a partner still lets a working claimant meet the childcare work condition.
  - Count in the benefit cap only the welfare benefits the claimant or couple is entitled to (UC Regs 2013 reg 80(1); HB Regs 2006 reg 75A): the claimant's and partner's contributory ESA, JSA, incapacity benefit and SDA, their income-related ESA and income-based JSA (`claimant_or_partner_esa_income`, `claimant_or_partner_jsa_income`), and the family's Child Benefit, CTC, Income Support, Universal Credit and Housing Benefit. For a family on Universal Credit the couple is the award's claimants, including the other member of a couple where one member claims as a single person (UC Regs 2013 reg 78(2)); otherwise it is the claimant and partner. Another member's own award no longer reduces the family's Universal Credit or Housing Benefit; it still counts in household income.
  - Give the benefit cap's single or couple limit by the award's claimants where the claimants of a family on Universal Credit are entered (`is_uc_claimant`) and are not Housing Benefit's claimant and partner (UC Regs 2013 reg 80A); otherwise `is_couple` decides, as before.
- - Count only the parent's and partner's own income-related ESA in the extended childcare parent and partner conditions (SI 2022/1134 regs 11A(1)(e), 14(4) and 15(4)): another member of the benefit unit with an award of their own no longer lets a non-working parent or partner meet them.
  - Add tests that the choice between the working-age and pension-age Housing Benefit regulations (HB Regs 2006 reg 5(1)(b)) reads only the claimant's and partner's Income Support, income-based JSA and income-related ESA, as it already does.
  - Add tests that the mixed-age couple Pension Credit saving (SI 2019/37) reads only the couple's own Income Support, JSA and ESA reports, as it already does.

### Removed

- - Remove the unused benefit sums from `is_benefit_cap_exempt_earnings` and `is_benefit_cap_exempt_other`; the earnings and age exceptions keep their results and the armed forces and ESA exceptions move, limited to the claimant and partner, into `is_benefit_cap_exempt_health_disability`.
  - Remove the input `uc_has_limited_capability_for_work`. The work preparation group reads `uc_limited_capability_for_work`, which datasets and users can set instead.


## [2.128.3] - 2026-10-13

### Fixed

- - Count the Pension Age Winter Heating Payment (`pawhp`) in `household_benefits`, `hbai_household_net_income` and `hbai_benefits`, as the Winter Fuel Payment is. It was in `gov_spending` only, so Scottish pensioners' winter heating payment was missing from household net income and HBAI income from the 2024 qualifying week.
  - Make `gov.contrib.policyengine.disable_simulated_benefits` run. `Simulation` now sets `tax_benefit_system.simulation`, through which structural reforms reach the simulation, and the reform no longer names reported amounts that do not exist (Attendance Allowance, DLA and PIP follow the reported award through their categories).
  - Under `disable_simulated_benefits`, count the reported winter heating payment once: as `pawhp` for a household in Scotland in the years PAWHP is paid, and as `winter_fuel_allowance` otherwise.


## [2.128.2] - 2026-10-13

### Fixed

- - Lift the tax credit income test for a claimant or couple entitled to State Pension Credit, guarantee credit or savings credit (TCA 2002 s.7(2); SI 2002/2008 reg 4(1)(d)). Working tax credit is Pension Credit income (SPCA 2002 s.15(1)(b)), so the passport applies where Pension Credit is payable with the passported award counted as income. The new parameter `gov.dwp.tax_credits.means_test.pension_credit_passport` dates the rule from 26 November 2003.
  - Add `tax_credits_current_year_income`, the tax credit income before the passport (TCA 2002 s.7(4); SI 2002/2006 reg 3). `tax_credits_applicable_income` is that income, or nil while the test is lifted. The targeted childcare tax credit criteria now test the gross income against the £16,190 limit (SI 2014/2147 reg 1(2)), not the nil income of a passported award.


## [2.128.1] - 2026-10-12

### Fixed

- - UC deduction draws now apply to every simulation built from data, including a constituency or local authority filtered from the national data, instead of only those carrying over a million benefit units of weight. Simulations rebuilt in place, and policyengine-core simulations built over the UK system from data, count as data too. Household situations never get imputed UC deductions or private school attendance, whatever their weight. `filter_dataset` carries each person's private school attendance into the household it extracts. Private school attendance is still imputed only for data carrying at least a million people of weight, until the data carries a national income rank.
- - Keep the universal and targeted childcare hours when a family becomes eligible for the extended (working parent) entitlement, and value the extended entitlement as each child's working parent hours above them (Childcare Act 2016 s.1(6)). A family whose hours cap is under 15 a week no longer loses funded hours by becoming eligible, and `is_child_receiving_extended_childcare` now counts each child on its own working parent hours.
  - Allocate participating children's first funded hours to the legally applicable universal or targeted programme even when standalone take-up is false, preserving total support and counting only the remaining hours as extended childcare.


## [2.128.0] - 2026-10-12

### Added

- - Move families onto Universal Credit when DWP closes a legacy benefit they receive: tax credits from 2025-26, Income Support and income-based JSA from 2026-27. Families on Pension Credit, and families on Child Tax Credit only that meet the Pension Credit age conditions, go to Pension Credit instead (SI 2019/167 art. 3A). Pension-age families on Working Tax Credit can claim Universal Credit with the upper age condition waived (SI 2014/1230 reg 60A), and protected mixed-age couples on it can claim jointly (UC Regulations 2013 reg 3(2)(a)); either leaves the pension-age route only by claiming and having positive Universal Credit entitlement before the benefit cap and deductions. A new dataset input, `would_claim_uc_at_legacy_closure` (default true), says whether the family claims. `claims_universal_credit` replaces `would_claim_uc` wherever the model asks whether a family claims Universal Credit, including whose claim counts a household's non-dependants. The family's other legacy awards end at the closure whether or not it claims (SI 2014/1230 regs 8 and 46).

### Changed

- - Publish to PyPI with trusted publishing instead of the organisation-wide PyPI token.
- - Cut the CPU the Python tests spend in garbage collection: each test process raises the first-generation GC threshold and freezes the objects that exist once the tests are collected (#2316).

### Fixed

- - Projected single-year datasets to 2032 (fiscal year 2032-33) rather than 2030, so 2031-32, the last year of a forecast made in 2026-27, is a dataset year. Before, 2031 and later were served from 2030: earnings, other incomes and weights grew by their `uprating` indices, but rent, council tax and Northern Ireland domestic rates were held flat, recorded Pension Credit capital fell to -1 (the household capital proxy), and tax-free savings income and other stored inputs with formulas were recalculated.
  - Preserved variable-index growth after 2030 for inputs omitted from the dataset projection map, including salary-sacrifice pension contributions and housing charges. Energy inputs retain their documented FY26/27 price basis, and already projected inputs are reset under `no_economic_assumptions`.
- - Fixed Universal Credit closure claims with ineligible partners, preserved protected mixed-age couples' pension-age route when Universal Credit entitlement is nil, and applied the nation-specific Council Tax Reduction rules for pension-age tax credit migrants.
- - Fixed Gift Aid income tax relief by extending rate limits instead of deducting donations from taxable income, and deducting grossed-up gifts from adjusted net income.
- - Stop the Python tests' memory growing with every Simulation under sys.monitoring coverage: each test process compiles each variable file once and every tax-benefit system runs that code (#2330).
  - Release dead tax-benefit systems' variable modules in the Python tests once eight more systems own modules than were alive at the last release, checked as each new system starts adding its variables as well as after each test.
  - Hand freed memory back to the system after each test file (glibc malloc_trim), and stop keeping the unpinned latest dataset cached after its smoke test.
- - Counted statutory sick, maternity and paternity pay as Universal Credit earned income (UC Regs 2013 reg. 55(4)). Universal Credit already deducted the National Insurance on all three, and the income tax on sick and maternity pay, so it rose as the payments rose. Statutory paternity pay is now also counted in household benefits, HBAI income and government spending, as sick and maternity pay already were.
- - Counted the Scottish Child Payment, Healthy Start vouchers and the Two Child Limit Payment in government spending, so `gov_balance` no longer leaves out benefits that households receive.
- - A failed batch of legacy parameter overrides is now rolled back whole, nodes a structural reform adds to the parameters survive later rebuilds and reprocessing, and the scenario docs say that `Scenario.apply` on a built simulation edits the annualised values.
- - Added tests that building the model and running a simulation leave the process's warning filters and numpy's error state unchanged, and that importing the package adds no filter that ignores a built-in warning category everywhere. A `ReformPeriodWarning` is no longer also written to the log, since warnings now reach the caller.


## [2.127.0] - 2026-10-12

### Added

- - Added a Fix evidence pull request check using a trusted base-branch checker to require bug fixes to name a collectable Python or executable YAML test from the PR's git objects, with an exemption only when model files and dependencies are unchanged.

### Changed

- - Publish only the policyengine-uk release files whose checks passed. The release workflow makes the version commit on the latest main, retrying instead of failing when main moves. It builds the wheel and sdist once from that commit and runs the full test suite on the installed wheel in the locked environment. It uploads the same files only after the tests pass, and tags that exact commit, failing on tag errors. CI tests now fail on any skip, expected failure or XPASS that is not on a reviewed allowlist.

### Fixed

- - `in_receipt_of_savings_credit_only` now requires a Pension Credit payment, so a reform that stops Pension Credit being paid no longer leaves savings-credit-only families assessed on the Pension Credit route for Council Tax Reduction and pension-age Housing Benefit, with or without the Pension Credit freeze. Under `disable_simulated_benefits`, which sets Pension Credit to the reported amount, receipt now also needs reported Pension Credit.


## [2.126.12] - 2026-10-12

### Fixed

- - Every reform route now writes dated changes onto the statutory parameter timeline and reprocesses it as current law is processed. A dict reform dated 6 April now sets that fiscal year, and uprating, threshold indexation and the aligned NICs thresholds follow reformed values. A bounded change on an uprated or indexed parameter now resumes prior law's projected path, not a stale stated value. Reforms applied after the data load now reach the Universal Credit rebalancing inputs and the parameter-gated structural reforms. `parameters.baseline` stays current law under `Scenario(parameter_changes=...)`.


## [2.126.11] - 2026-10-12

### Changed

- Documentation pages in docs/book/assumptions, validation, policy and programs/gov/<agency> are now picked up by folder, so a new page no longer needs a myst.yml entry. This also publishes eight existing pages that were missing from the contents.
- - Removed the stale non-strict expected failure for the 2023-24 Class 4 lower profits limit (#1968, fixed by #2058), so the alignment test now asserts that year.

### Fixed

- Warned when `UKSingleYearDataset` is given a `fiscal_year` alongside a file path, where it cannot take effect, and when it is built from DataFrames without one. Removed the process-wide `warnings.filterwarnings("ignore")` that importing the package installed, which hid these and every other warning from callers.
- - Split the CI `Test` job into a YAML job and three parallel shards of the Python tests, with a check that every collected test ran in exactly one shard, and measured coverage with `sys.monitoring` (#2099).
- Put the petrol and diesel pump prices that convert spending into litres on the DESNZ annual ULSP and ULSD series (the basis Microcosm UK prices fuel spending on), replacing the January 2024 RAC prices, and re-derived the petrol and diesel spending litre proxies so weighted litres still follow the HMRC/OBR road-fuel volume path (part A of #2169).
- - Stop paying Carer's Allowance to a carer whose net earnings exceed the earnings limit (£204 a week from April 2026).
- - Round the High Income Child Benefit Charge as ITEPA 2003 s. 681C(3) requires: the percentage down to a whole number, and the Child Benefit and the charge down to whole pounds.
- - Stop relieving a miscellaneous loss against other income in Income Tax, adjusted net income, total income and Universal Credit earnings: ITA 2007 s. 152(4) allows it only against miscellaneous income.
- Set the Personal Savings Allowance on the rest-of-UK bands for Scottish taxpayers, as ITA 2007 s. 12B(8) requires; give the higher amount at exactly the basic rate limit and the lower amount at exactly the higher rate limit (ITA 2007 s. 10); and use the right bands for periods 2016 and 2017.
- Band savings and dividend income above property income, which is non-savings income (ITA 2007 ss. 16, 16A), including in the income the annual allowance charge's marginal rate is read from.


## [2.126.10] - 2026-10-11

### Fixed

- - Fixed `Simulation.to_input_dataframe()` leaving out the person, benefit unit and household identifiers for years in which a simulation was given inputs after it was built, such as the Universal Credit health element status for 2026 to 2029, so that an exported frame loads back to a simulation that exports the same frame.


## [2.126.9] - 2026-10-11

### Fixed

- Set DWP benefit rates to the amounts announced in DWP's Benefit and pension rates publications and set by the Up-rating Orders, replacing CPI projections: 2025-26 values (including the Pension Credit standard minimum guarantee, £227.10 and £346.60, and the pension-age Housing Benefit allowances, £244.40 and £366.00), the legacy premiums, Constant Attendance Allowance and Pension Credit additions (uprated from a fixed start value, so years without a published key, and every year from 2027-28, were projected from that value; the premiums' and Constant Attendance Allowance's only early key was the 2020-21 rate, keyed at 2015), Income Support personal allowances, Housing Benefit non-dependant deductions, and earlier years where they differed. Fixed amounts the law does not uprate (WTC childcare limits, which Housing Benefit also uses, and the CTC family element) are no longer projected. The pension-age Housing Benefit allowances now cite SI 2006/214 rather than SI 2006/213.


## [2.126.8] - 2026-10-11

### Fixed

- - Let a household situation state whether its Universal Credit health element is at the new-claimant rate (`uc_receives_new_claimant_health_element`, default false), so a household's award no longer depends on its position among the other benefit units in a simulation; simulations built from data keep the seeded draw.
- - Corrected a property test that claimed adding an adult outside the claimant's family never changes the legacy award readers: an adult non-dependant ends the family's severe disability premium, so the test now checks that what such a member reports never changes a reader, that their presence changes one only through that premium, and that Income Support then falls by at most the premium. The benefit cap, which counts such a member's own awards, is held at zero in that test until #2298 is fixed.


## [2.126.7] - 2026-10-11

### Fixed

- - Fixed `Simulation(dataset=<DataFrame>)` for frames in which a benefit unit or household has more than one person. Each benefit unit and household now takes the value on its members' rows, single-person groups no longer take each other's values when the rows are not in identifier order, identifier columns are matched by exact name, an exported frame saved as CSV loads back, and the simulation's `dataset` holds the multi-year dataset the frame describes. Identifiers are read as whole numbers, value by value; frames whose identifier columns contradict each other, repeat a person, or name people or groups only with floats that may stand for more than one identifier (32-bit floats of `2**24` or more) are refused instead of merging households.
  - Fixed the NHS, education and other public spending budget reforms (`gov.contrib.policyengine.budget`) raising `KeyError` when a simulation's data leaves an income decile empty, as a small sample does. An empty decile's share now goes to nobody.


## [2.126.6] - 2026-10-11

### Fixed

- - Defined the young person in Scotland's working-age Council Tax Reduction scheme as a Universal Credit qualifying young person from 2022-23 (Council Tax Reduction (Scotland) Regulations 2021 reg. 6), for lone-parent status and for the members whose income counts; other schemes keep the Child Benefit definition.


## [2.126.5] - 2026-10-11

### Fixed

- - Stopped counting a benefit unit's own claimant or partner as its child or qualifying young person for Child Benefit, Child Tax Credit and Pension Credit (SSCBA 1992 ss.141 and 143 and Child Benefit (General) Regulations 2006 regs 12-13; CTC Regs 2002 reg. 3; SPC Regs 2002 Sch. IIA para. 3), so a lone 16- to 19-year-old no longer gets Child Benefit, a Child Tax Credit child element or a Pension Credit child addition for themselves.


## [2.126.4] - 2026-10-11

### Fixed

- - Place a household with no BRMA input in its region's BRMA with the most private-rented households, from the 2021 and 2022 censuses (Maidstone if the region is unknown), instead of Maidstone in every region. A household that sets no region is in London, the region default, so it now gets Inner South East London's LHA rates. A BRMA input still carries forward to later years while the household stays in the same region.


## [2.126.3] - 2026-10-10

### Fixed

- - Pay pre-2026 Universal Credit health element claimants the legislated protected LCWRA amount (£429.80 a month in 2026-27, one amount for every claimant type), and project later years at the Universal Credit Act 2025 s. 4 floor.
- - Stopped a negative income source, such as a property loss or a self-employment loss, from reducing a claimant's other Pension Credit income.


## [2.126.2] - 2026-10-10

### Fixed

- - Counted salary sacrifice pension contributions only for people with pay, so from 2029 the excess over the £2,000 cap no longer gives employment income to people without pay.
- - From 2031-32, index the personal allowance and basic rate limit by the previous September's CPI with the statutory round-ups (Income Tax Act 2007 ss57 and 21), keep the primary threshold, upper earnings limit and Class 4 profits limits aligned with them, and raise the secondary threshold by September CPI. Before, they followed calendar-year CPI series without rounding.


## [2.126.1] - 2026-10-10

### Fixed

- - Raised the `Test` job's timeout from 60 to 120 minutes: the suite now takes about an hour, so pull request runs were being cancelled at the limit.


## [2.126.0] - 2026-10-10

### Added

- - Add `is_on_pension_credit` and `is_on_universal_credit` (whether the award is payable to the person) and `tax_credit_award` (the tax credit award payable to them). For the claimant and partner they read their couple's award: Pension Credit is paid to one member (the one who reports it, else the claimant, among members who have attained the qualifying age), and Universal Credit and tax credits are joint awards (but not for a partner who cannot be a joint Universal Credit claimant, whose partner claims as a single person). Anyone else is on an award only through their own report.
  - Add person-level `winter_fuel_payment` and `pension_age_winter_heating_payment`, with `winter_fuel_payment_eligible`, `pawhp_eligible`, `is_on_winter_fuel_payment_relevant_benefit` and `is_on_pawhp_relevant_benefit`. The household `winter_fuel_allowance` and `pawhp` now add up their members' payments.

### Fixed

- - Test receipt of a relevant benefit for the Winter Fuel Payment and the Pension Age Winter Heating Payment person by person. Under SI 2000/729, SI 2025/969 and NISR 2025/142 a person is on a relevant benefit when it is paid to them: Income Support, income-based JSA, income-related ESA and Pension Credit are paid to one member of a couple, while Universal Credit is awarded and paid to the couple jointly. Under SI 2024/869 reg 2(5), NISR 2024/160 reg 2(5) and SSI 2024/351 a member of a couple is also on one when the other member is (`partner_receipt_counts`). A non-dependant's income-related ESA, income-based JSA, Income Support or Pension Credit no longer qualifies a pensioner in the same household, or exempts them from the Winter Fuel Payment income test.
  - Count Universal Credit as a relevant benefit for both payments, and a tax credit award of at least £26 for the 2024 qualifying week, as SI 2024/869, SI 2025/969 and SSI 2024/351 list them.
  - Pay each person the amount the regulations set: one payment for a couple on a relevant benefit, the full amount to anyone else living without another entitled person, and the shared amounts (£100, or £200 or £150 over 80, and the PAWHP equivalents) otherwise. Two benefit units in one household can now both be paid.
  - Pay the Winter Fuel Payment in Scotland up to the 2023 qualifying week (SI 2000/729 covered Great Britain) and the Pension Age Winter Heating Payment only from the 2024 week.
  - From the 2025 qualifying week, pay the Pension Age Winter Heating Payment to everyone of pensionable age in Scotland at the legislated amounts (SSI 2025/282, SSI 2025/100 and SSI 2026/170) instead of a flat £100 to households not on a relevant benefit.
  - Cite the Winter Heating Assistance (Pension Age) (Scotland) Regulations 2024 (SSI 2024/351) in the PAWHP parameters; they cited SSI 2024/250, a planning instrument.

### Removed

- - Remove `gov.social_security_scotland.pawhp.amount.base`: the regulations set no flat amount for households not on a relevant benefit; the new shared amounts replace it.


## [2.125.2] - 2026-10-10

### Changed

- - Require policyengine-core 3.32.27, which gives each clone its own record of `set_input` values and forgets the record of a value `Holder.delete_arrays` deletes (PolicyEngine/policyengine-core#561), and remove the `Simulation.clone` override that worked around policyengine-core#559. The `Simulation.delete_arrays` override and the `Simulation.calculate` sweep stay, now for the records that rebuilding the populations leaves behind (PolicyEngine/policyengine-core#605).


## [2.125.1] - 2026-10-10

### Fixed

- - Fix Class 2 National Insurance for 2015-16 to 2023-24 against s.11 SSCBA 1992: charge £3.45 a week in 2023-24; from 2022-23 charge only profits above the Class 2 lower profits threshold (£11,908, then £12,570), with profits from the small profits threshold up to it treated as paid; keep the small profits threshold at £6,725 in 2023-24 and 2024-25 and correct it to £5,965 in 2015-16 and 2016-17; date the abolition 6 April 2024. Class 2 now tests its thresholds on the profits Class 4 is charged on (s.11(3)), after capital allowances, the trading allowance and loss relief, not on self-employment income. A full year of Class 2 is every contribution week in it, so 53 weeks in 2019-20. The Universal Credit minimum income floor's notional Class 2 follows the same rule, so it deducts no Class 2 in 2022-23 and 2023-24 on a threshold the lower profits threshold covers. Every value now cites its amending instrument.
- - Fixed Class 4 NICs against s.15 SSCBA 1992: the 2023-24 lower profits limit is £12,570 (it was £11,908), the 2022-23 rates are 9.73% and 2.73% for the whole year (they were 10.25% and 3.5%), the 2023-24 additional rate is 2% (it was 3.5%), and the 2015-16 upper profits limit is £42,385. Every Class 4 limit and rate from 2015-16 to 2025-26 now cites its legal source.


## [2.125.0] - 2026-10-09

### Added

- - Add `claimant_or_partner_esa_income` and `claimant_or_partner_jsa_income`: the income-related award of the claimant and partner. When `esa_income` or `jsa_income` holds what the reported awards give (its formula, or their plain total), this is the same on the claimant's and partner's reports; any other stored value is taken to be theirs, and a stored zero is zero. An entered award equal to either reported amount, to within half a penny at stored precision, is read through the reports, so enter these variables directly to state the claimant's or partner's award.
  - Add `is_on_income_related_esa`, `is_on_income_based_jsa` and `is_on_income_support`: whether the award is payable to the person. Of the claimant and partner, that is the payee of their award (the one who reports it, or the claimant); for anyone else, the award on their own report alone, after tariff income from the benefit unit's capital and within the capital limit, while the benefit unit's award is positive (for Income Support: their own report while Income Support is active and not neutralised), so another member's report never changes it.

### Fixed

- - Count only the claimant's and partner's income-related ESA and income-based JSA in Housing Benefit, council tax reduction and tax credit income, and in the passports for Housing Benefit (`in_receipt_of_income_support_jsa_ib_or_esa_ir`), working-age council tax reduction, Scottish Child Payment and targeted childcare. Another member of the benefit unit, such as a non-dependent adult, who reports an award claims in their own right; their award still counts in household income.
  - Exempt a council tax reduction non-dependant in the local working-age schemes only when Income Support, income-based JSA or income-related ESA is payable to them, not to their partner or another benefit-unit member. A non-dependant couple on one of these benefits therefore pays the partner's deduction. The maintenance loan schedule for students entitled to benefits now reads whether income-related ESA is payable to the student (HB Regs 2006 reg 56(2)(a)), alongside the existing parent and disability tests, and adds reg 56(2)(c): a student who is the claimant or partner qualifies when their applicable amount would include the disability or severe disability premium, as when their partner receives a disability benefit.
  - Treat a family as claiming Income Support (`would_claim_IS`) when the claimant or partner reports it, or when every entitled benefit is claimed (`claims_all_entitled_benefits`); another member's report no longer counts.


## [2.124.0] - 2026-10-09

### Added

- - Added `benunit_reported_capital`, the benefit unit's recorded savings and investments (such as the FRS's TOTCAPB4; -1 when nothing is recorded). `uc_reported_capital` and `pension_credit_reported_capital` are now formulas that default to it, so a dataset records the observed capital once and each means test derives its own; either can still be set directly. The input uprates like `savings`, as does either programme variable when a dataset stores it directly. Results are unchanged for datasets and situations that do not supply the new input, except as noted under Changed.

### Changed

- - `uc_reported_capital` and `pension_credit_reported_capital` set directly in a situation now apply only to the years they are set, as for any formula variable; later years derive from `benunit_reported_capital`, which is uprated from the year it is set. Before, a value set for one year carried into later years (uprated, for Pension Credit). A dataset that stores `uc_reported_capital` now has it uprated by per-capita GDP, like `savings`, where it used to be held flat; stored `pension_credit_reported_capital` uprates as before.

### Fixed

- - Fixed `build_metadata` reporting the commit of an enclosing git repository, such as a policyengine-uk-data checkout whose virtualenv holds policyengine-uk, as policyengine-uk's `git_sha`. It now reads only policyengine-uk's own checkout or the installer's PEP 610 git record, and otherwise returns `None`.
- - Add the 15.05% employer Class 1 rate for 2022-23 (Health and Social Care Levy Act 2021 s.5(2)(b)) and its end on 6 November 2022 (Health and Social Care Levy (Repeal) Act 2022 s.2(1)). Model year 2022 now reads 15.05%, as the employee main rate reads 13.25%.


## [2.123.10] - 2026-10-09

### Fixed

- - Bar Income Support when the claimant is engaged in remunerative work, 16 hours a week or more of paid work, or the partner is, 24 hours or more (SSCBA 1992 s.124(1)(c); IS Regs 1987 reg 5(1) and (1A), with 24 hours for both before 7 April 1992 and 16 for the partner until 6 October 1996). A carer within Sch 1B para 4, claimant or partner, is not treated as engaged in remunerative work (reg 6(4)(c)). The hours come from the new `income_support_remunerative_work_hours`, which is usual weekly hours and can be entered directly to average fluctuating hours or to leave out work that reg 6(1) excludes, such as child minding at home or a councillor's duties.
  - Bar Income Support when the claimant is entitled to a jobseeker's allowance of either kind, or the partner to income-based JSA (s.124(1)(f)). The partner's contribution-based JSA does not bar it. Income-based JSA is the award on the claimant's and partner's reported amounts after the JSA capital test. A `jsa_income` that holds anything the reported amounts do not give (neither that award on everyone's reports nor their plain total), such as an award entered directly or a reform that removes it, is taken to be theirs. As for ESA, an amount within half a penny of zero is no award, so a float residual does not bar the claim.


## [2.123.9] - 2026-10-09

### Changed

- Cancel superseded test runs on main and give every lint, docs and versioning job a timeout, so outdated or hung jobs free shared GitHub Actions runners.


## [2.123.8] - 2026-10-08

### Fixed

- Universal Credit for a member of a couple who claims as a single person (UC Regs 2013 reg. 3(3)): the single-claimant standard allowance at the claimant's own age, no LCWRA or carer element for the other member, the single-claimant benefit cap and the shared accommodation rate, while the couple's capital and income still count. The other member's own disability and other personal benefits no longer lift the benefit cap. In the childcare work condition the claimant must meet the paid work limb and the other member the partner limb, and only the claimant can be treated as in paid work under regulation 32(2). A partner under 18 outside regulation 8 is now identified as such a partner. The benefit cap rate and exceptions and the LHA shared accommodation test, which Housing Benefit shares, keep the couple rules for a family that stays on legacy benefits (reports one and would not claim Universal Credit).


## [2.123.7] - 2026-10-08

### Fixed

- - Correct the Energy Bills Support Scheme amounts, monthly timing, and eligibility in Great Britain and Northern Ireland.
- - Corrected the 2020 over-75 TV licence Pension Credit transition to start on 1 August while preserving its Boolean eligibility rule.


## [2.123.6] - 2026-10-08

### Fixed

- Assess each family that claims Council Tax Reduction under its own scheme and its own non-dependant exemption, so in a shared-rent household a working-age sharer no longer takes the pensioner scheme because the household head's family is pension-age (or the reverse), and one claimant's disability no longer exempts another's claim from non-dependant deductions.
- - Disregard Housing Benefit income and capital on receipt of Guarantee Credit, so pensioners who do not claim Pension Credit retain the ordinary means test.


## [2.123.5] - 2026-10-07

### Fixed

- - Corrected the Class 1 secondary threshold for 2015-16 and 2016-17 to the statutory £156 a week (£8,112 a year); it held the £155 primary threshold.


## [2.123.4] - 2026-10-07

### Fixed

- - Apply the Income Support ESA and existing-award conditions only to the claimant and partner (SSCBA 1992 s.124(1)). Another member of the benefit unit who is neither the claimant nor the partner (a non-dependent adult or a dependent young person) no longer bars the claim by having income-related ESA, and no longer counts as having an existing Income Support award.
  - Treat the claimant or partner who reports the existing Income Support award as the claimant. No new claim can be made (UC (Transitional Provisions) Regs 2014 reg 6A(1), from 25 July 2022; the model applies this in every year), and a partner who takes over an award makes a claim (Claims and Payments Regs 1987 reg 4(4)). That person must be under the qualifying age for State Pension Credit, in a prescribed category and without ESA, so a partner who cares can no longer take over the other partner's award.
  - Bar Income Support when the claimant is entitled to contributory ESA (s.124(1)(h)). Income-related ESA of the claimant or partner still bars it. An `esa_income` that the reported awards do not explain (one entered directly, or set by a reform) is taken to be theirs. An amount within half a penny of zero is no award, so a float residual no longer bars the claim.
  - Add the IS Regs 1987 Sch 1B para 2 prescribed category: a single claimant or lone parent with a child under 16 placed by a local authority (proxied by `is_looked_after_by_local_authority`).
  - Leave a child placed by a local authority out of `youngest_child_age_for_legacy_benefits`; such a child is not a member of the claimant's household (IS Regs 1987 reg 16(4)).


## [2.123.3] - 2026-10-07

### Fixed

- Preserved Energy Price Guarantee effective dates and added an explicit indicator for when the subsidy applies.
- Corrected the Energy Price Cap parameter to use Ofgem's final quarterly Direct Debit illustrations.
- Added the Energy Price Guarantee prepayment discount from July 2023 through March 2024. Current UK microsimulation data does not identify households using prepayment meters, so the discount applies only when that input is supplied.


## [2.123.2] - 2026-10-07

### Fixed

- - Store the Class 1 secondary threshold from 2025-26 as £5,000 / 52 a week, so employer National Insurance uses the statutory annual £5,000 (SI 2001/1004 reg 11(3A)(b)) rather than 52 x the rounded weekly £96 = £4,992. Employer NI falls by up to £1.20 a year per employee earning above the threshold.


## [2.123.1] - 2026-10-07

### Fixed

- - Split the reported State Pension at the legislated data-year rate, so a State Pension rate reform changes `state_pension` when it also sets the data year's rate: undated reforms, and every reform in a simulation without a dataset (a household calculation), where the data year is the period.
- - Charge the High Value Council Tax Surcharge only on households that own their main residence (owned outright or with a mortgage). Owners, not occupiers, are liable, so tenants now owe nothing even when a positive `main_residence_value` is supplied. Households with no `tenure_type` take the `RENT_PRIVATELY` default and are no longer charged.


## [2.123.0] - 2026-10-07

### Added

- - Added landlords' residential finance-cost tax reduction (ITTOIA 2005 ss. 272A, 274A and 274AA) from three new optional inputs: `property_rental_income` (gross receipts), `property_finance_costs` and `property_finance_costs_brought_forward`. The reduction is the property basic rate (the basic rate before 2027-28) on the lowest of the relievable costs, the property profits and adjusted total income, is limited to the tax left at Step 5, and reports the unrelieved costs as `property_finance_costs_carried_forward`. A new `disallowed_share` parameter carries the 2017-18 to 2020-21 phase-in, and setting it to nil restores full deductibility. Universal Credit sets the reduction against the tax on property income, not the tax on earnings, and the means tests that count property income (tax credits, Housing Benefit, Income Support, Pension Credit and council tax reduction) count it after finance costs.

### Fixed

- - Corrected the reduced VAT rate history from April 1994 through August 1997.
- - Corrected the Tax Credits withdrawal rate effective date to 6 April 2011.
- - Included income equal to the minimum guarantee in Guarantee Credit eligibility.
- - Stopped the property allowance being deducted on top of expenses already netted out of `property_income` (ITTOIA 2005 Part 6A Chapter 2). It now gives full relief only where profit, or receipts when known, are within the allowance, and partial relief when `property_rental_income` shows that expenses fall short of it. A landlord takes the allowance or the finance-cost reduction, whichever leaves less income tax. The allowance now starts in 2017-18.


## [2.122.3] - 2026-10-06

### Fixed

- Put a Universal Credit claimant who has reached the qualifying age for State Pension Credit in the group with no work-related requirements (UC Regs 2013 reg. 89(1)(a)), reading that age (State Pension Credit Act 2002 s. 1(6)) instead of the claimant's own State Pension age. The two differ only for men born before 6 December 1953, in 2018-19 and earlier: such a man in a mixed-age couple now leaves the minimum income floor from his qualifying age rather than from 65.


## [2.122.2] - 2026-10-06

### Changed

- - Note that the council tax reduction (CTR) capital-route loss in #1909 is an artefact of the `corporate_wealth` proxy, so CTR offsets in pension costings that rest on it should not be read as real effects. A pensioner whose Pension Credit award is savings credit only is tested against the CTR capital limit on Pension Credit's capital (`council_tax_reduction_assessable_capital`), and Pension Credit's capital sources count `corporate_wealth` but not `private_pension_wealth`. In datasets built before the `private_pension_wealth` split, `corporate_wealth` also holds imputed pension wealth, which Pension Credit disregards (State Pension Credit Regulations 2002 Sch V paras 22 and 23), so these pensioners can fail the £16,000 limit on pension wealth that is not countable capital. A benefit unit that records `pension_credit_reported_capital` bypasses the proxy. See #1837 and #1936. Two CTR test cases pin the route, and a new Housing Benefit case pins the savings-credit-only route of #1945 for a household built from age, pensions, rent, tenure and capital alone.


## [2.122.1] - 2026-10-06

### Fixed

- Read one household head per household in every programme, so an `is_household_head` input that flags several members, or none, can no longer leave rent, non-dependant and Council Tax Reduction rules disagreeing about whose household it is.


## [2.122.0] - 2026-10-05

### Added

- Add `uc_work_related_group_apart_from_earnings`, `uc_is_responsible_carer`, `uc_expected_hours`, `uc_youngest_child_age` and `uc_is_in_gainful_self_employment`; the inputs `uc_has_limited_capability_for_work`, `uc_is_in_pregnancy_or_post_confinement_period`, `uc_is_adopter_in_first_year`, `uc_is_student_with_no_work_related_requirements`, `uc_is_responsible_foster_parent_of_child_under_one`, `uc_is_foster_parent_or_new_friend_or_family_carer` and `uc_is_ineligible_partner`; and the parameters under `gov.dwp.universal_credit.work_requirements` for the responsible carer's child ages and expected hours and the 16-hour threshold, with `gov.dwp.universal_credit.means_test.minimum_income_floor.no_requirements_partner_hours` and `gov.dwp.universal_credit.means_test.minimum_income_floor.ineligible_partner_hours` (the 35 hours of reg. 90(3)(b)(ii)). Without a recorded nomination, `uc_is_responsible_carer` takes the joint claimant who works fewer hours (`hours_worked`), then the elder; `hours_worked` defaults to 0, so set `uc_is_responsible_carer` (or each member's hours) for a couple with a child entered without hours.

### Fixed

- Apply the Universal Credit minimum income floor only to claimants who would otherwise be subject to all work-related requirements (UC Regs 2013 reg. 62(1)(b)): not to claimants with limited capability for work or work-related activity, carers, claimants over State Pension Credit qualifying age, the responsible carer of a child under 3, or the prescribed descriptions of regs. 89 and 91 (Welfare Reform Act 2012 ss. 19 to 21). Set the floor from the expected hours of reg. 88 (30 a week for the responsible carer of a child under 13, as DWP does, in place of 35), and build the couple threshold from each partner's own threshold (reg. 90(2) and (3)): 16 hours for a partner in the work-focused interview or work preparation group, nothing for a partner with no work-related requirements, and 35 hours at the national living wage for a partner who cannot be a joint claimant.


## [2.121.0] - 2026-10-05

### Added

- - Price supplied person-level bus journeys with regional yields, single-fare caps and proportional reform controls, preserving reported spending for legacy data.

### Fixed

- - Keep the unimplemented Scottish Two Child Limit Payment inactive in the baseline, with explicit counterfactual tests.
- - Recognise housing-association tenants as renting and share the rental tenure predicate between households and benefit units.
- - Preserve the independent Child Benefit claim gate, restore opted-out claimants' payments when a reform lowers the charge below a configurable behavioural threshold, and handle cliff charges without division warnings.


## [2.120.0] - 2026-10-05

### Added

- - Add `is_uc_assessed_claimant`: the single claimant or the two joint claimants whose income a Universal Credit award assesses (`is_uc_claimant`, limited to the two eldest when inputs flag more).

### Fixed

- - Count only the claimants' income in Universal Credit (UC Regs 2013 reg. 22(1); WRA 2012 s. 8(4)). `uc_earned_income` and `uc_unearned_income` also counted the claimant's children and qualifying young people, so a dependant's wages, profits or pension reduced the parents' award. The benefit cap earnings exception (reg. 82(1)(a)), the capped benefit total (WRA 2012 s. 96(1)) and the childcare work condition (reg. 32(1)) now read the claimants only, so a dependant's job neither lifts the cap nor meets or blocks the work condition.


## [2.119.0] - 2026-10-05

### Added

- Add `date_of_birth`, each person's day of birth as a YYYYMMDD number from `age` and `months_since_last_birthday`, which can also be set directly (with `age` as the person's age on 6 October) and then sets State Pension age and the cutoffs below; and add date parameters for the 6 April 2017 cutoffs: `gov.dwp.universal_credit.elements.child.limit.born_before`, `gov.dwp.tax_credits.child_tax_credit.limit.born_before` and `gov.dwp.pension_credit.guarantee_credit.child.first.born_before`, and for the Pension Credit mixed-age couple saving, `gov.dwp.pension_credit.mixed_age_couples.saving_latest_birth_date` (5 February 1954).

### Changed

- `birth_year` is now the calendar year of `date_of_birth`. It is unchanged for household situations with whole ages; in survey data, people whose birthday falls from 7 October to 31 December now have the year before the period less their age, and a fractional age no longer truncates to the year before.

### Fixed

- Apply the "born before 6 April 2017" rules by date of birth: the Universal Credit child limit and higher first child element (UC Regs 2013 reg 24A(3); UC (Transitional Provisions) Regs 2014 reg 43), the Child Tax Credit child limit (Tax Credits Act 2002 s.9(3A)), the Pension Credit first child addition (SPC Regs 2002 Sch IIA para 10), and the Pension Credit mixed-age couple saving, which needs the older member born on or before 5 February 1954 to have reached the qualifying age by 14 May 2019 (SI 2019/37 art. 4). The child rules compared a birth year of the period less the whole age with 2017, so in survey data the whole cohort born from October 2016 to October 2017 counted as born after the cutoff, when about half was born before it. Universal Credit and Pension Credit also now order children by date of birth (UC Regs reg 24B), so the first or eldest child is the one born first. For the child rules, household situations with whole ages, which place each person in the middle of their year of age, are unchanged; a fractional age is now read as the exact age on 6 October, as it already is for State Pension age. The mixed-age saving does change for whole ages: a situation's older member aged period less 1954 is placed on 6 April 1954, after the cutoff, where the birth year admitted them.

### Removed

- Remove `gov.dwp.universal_credit.elements.child.limit.start_year` and `gov.dwp.tax_credits.child_tax_credit.limit.start_year`, which held the year 2017, and `gov.dwp.pension_credit.mixed_age_couples.saving_latest_birth_year` (1954). A reform to a cutoff now sets the matching date parameter, written as a YYYYMMDD number: `born_before` (20170406) or `saving_latest_birth_date` (19540205).


## [2.118.0] - 2026-10-04

### Added

- Add the `gov.dwp.universal_credit.means_test.minimum_income_floor.self_employed_national_insurance` parameter and the `uc_minimum_income_floor_gross`, `uc_minimum_income_floor_income_tax`, `uc_minimum_income_floor_national_insurance` and `uc_individual_earned_income_before_mif` variables; `uc_minimum_income_floor` is now the net floor.

### Fixed

- Apply the Universal Credit minimum income floor as the law sets it (UC Regs 2013 reg. 62): compare each self-employed claimant's earned income after their own tax, NI and pension contributions with the individual threshold converted to a net amount (reg. 62(4)) by deducting the income tax and Class 2 and Class 4 NI due on it, as DWP does, rather than the gross threshold less the tax on their actual profits; apply the couple rule of reg. 62(3); use the minimum wage for the person's age, never the apprenticeship rate (reg. 90(2)); apply the floor to claimants only, including those with a trading loss; and stop setting a trading loss against employed earnings (reg. 57(2)).

### Removed

- Remove `uc_mif_capped_earned_income`, which applied a gross floor to gross earnings; use `uc_individual_earned_income`.


## [2.117.2] - 2026-10-04

### Fixed

- Give Council Tax Reduction to the household head's family, the liable resident, instead of the oldest adult's, so families tied for oldest no longer both get a full award.


## [2.117.1] - 2026-10-04

### Fixed

- - Disregard the earnings, whole income and whole capital of a Housing Benefit claimant on Universal Credit, as SI 2006/213 Schedule 4 paragraph 12, Schedule 5 paragraph 4 and Schedule 6 paragraph 5 (Northern Ireland: SR 2006/405 Schedule 5 paragraph 12, Schedule 6 paragraph 4 and Schedule 7 paragraph 5) require, so where Housing Benefit is paid alongside Universal Credit the means test gives the maximum. Being on Universal Credit means being entitled to it, whether it is in payment or not (regulation 2(3B)), which the model reads as Universal Credit above nil before the benefit cap and deductions. The limb applies from 28 October 2013 in Great Britain and 8 May 2018 in Northern Ireland (`gov.dwp.housing_benefit.means_test.universal_credit_passport`). Adds `housing_benefit_on_passporting_benefit`, which the three passports now read. No family receives both benefits in the model yet, so outputs on the Enhanced FRS do not change.


## [2.117.0] - 2026-10-04

### Added

- - Add `partners_care_for_same_severely_disabled_person` (benefit unit). Two people caring for the same severely disabled person cannot both be entitled to Carer's Allowance (SSCBA s.70(7ZA)) or Carer Support Payment (SSI 2023/302 reg 5(3)), so they get one carer premium. Unless it is supplied, partners are treated as caring for the same person unless both are entitled with an award, reported (`carers_allowance_reported`) or supplied directly as an allowance or entitlement that caring hours do not explain, since caring hours cannot show who is cared for.

### Fixed

- - Pay the legacy carer premium once for each claimant or partner entitled to Carer's Allowance or Carer Support Payment (IS Regs 1987 Sch 2 paras 14ZA(1) and 15(7), with the matching Housing Benefit and council tax reduction schedules), rather than one premium for the couple. A couple who both have Carer's Allowance awards get two premiums; a couple who care for the same severely disabled person, or who are both entitled on caring hours alone, get one. The premium enters the Income Support, Housing Benefit and council tax reduction applicable amounts.
  - Correct the 2025-26 carer premium to £46.40 a week.

### Removed

- - Remove the `gov.dwp.carer_premium.couple` parameter. It held the single rate, while the law pays the per-person amount (`gov.dwp.carer_premium.single`) once for each qualifying claimant and partner. Reforms should change `gov.dwp.carer_premium.single`.


## [2.116.1] - 2026-10-04

### Changed

- Document which Local Housing Allowance category and determination Housing Benefit and Universal Credit each read, and drop Universal Credit test inputs that the published rates no longer use.


## [2.116.0] - 2026-10-04

### Added

- - Add the working-age Housing Benefit earnings disregard for claimants in specified or temporary accommodation (SI 2006/213 Schedule 4 paragraph 18, from 5 October 2026, inserted by SI 2026/753 as substituted by SI 2026/978; Northern Ireland: SR 2006/405 Schedule 5 paragraph 18, inserted by SR 2026/157). Where the claimant or partner is an employed or self-employed earner, £61.41 a week for a single claimant or lone parent under 25 and £77.73 at 25 or over; for a couple, £97.33 where both are under 18, £61.53 where one is 18 or over but both are under 25, and £119.70 where one is 25 or over. It is added to the £5, £10 and £25 disregards, capped at net earnings, and counts in the £17.10 additional disregard's earnings test (paragraph 17(3)(a)). It reads the new `in_specified_or_temporary_accommodation` input, which defaults to false, so it changes no dataset result. The model reads 2026-27 at 30 April 2026, so it applies from 2027-28.


## [2.115.0] - 2026-10-04

### Added

- Added `state_pension_credit_qualifying_age` and `has_attained_state_pension_credit_qualifying_age`, the qualifying age for State Pension Credit from each person's date of birth, and `ni_class_4_liable`, Class 4 liability by age at the start of the tax year.

### Changed

- Winter Fuel Payment uses pensionable age from 2024-25 and the State Pension Credit qualifying age in earlier years, as the regulations in force in each year require.

### Fixed

- Class 4 National Insurance now stops from the first tax year that begins on or after the day State Pension age is reached (Social Security (Contributions) Regulations 2001 reg 91(a)): a person over State Pension age on 6 April is excepted, and one who reaches it during the year pays Class 4 for that whole year. Before, anyone over State Pension age on 6 October was excepted.
- Pension Credit, Universal Credit, Housing Benefit, Council Tax Reduction, Income Support, the benefit cap (which reaches only working-age Housing Benefit and Universal Credit) and Winter Fuel Payment now use the qualifying age for State Pension Credit (State Pension Credit Act 2002 s.1(6)) instead of each person's own State Pension age. For a man born before 6 December 1953 that is the State Pension age of a woman born on the same day, not 65, so these programmes change only in 2018-19 and earlier. National Insurance and State Pension keep using the person's own State Pension age; Class 4 now reads it at the start of the tax year (see the Class 4 entry). Housing Benefit and Council Tax Reduction choose their pension-age or working-age allowances, means tests and premium schedules with their own statutory tests (HB(SPC) Regs 2006 reg 5 and the CTR pensioner tests), which exclude families on Universal Credit, Income Support, income-based Jobseeker's Allowance or income-related Employment and Support Allowance; the pension-age severe disability premium follows the qualifying age. Income Support uses its own working-age premiums, and its age test applies to the claimant, who must also be the one in a prescribed category such as carer, so a mixed-age couple can claim it through the younger partner unless the couple is on Pension Credit (SSCBA 1992 s.124(1)(aa), (e) and (g)).


## [2.114.3] - 2026-10-04

### Fixed

- - Local Housing Allowance rates now come from the published determinations instead of the 30th percentile of the 2020 list of rents uprated by the private rent index. Sources: VOA, the Welsh and Scottish Governments, the NIHE, and monthly Universal Credit rates from DWP (Great Britain) and nidirect (Northern Ireland). Determinations from April 2020 are recomputed from the published 30th percentile rents with the national maxima, the anomalous-rate rule (Rent Officers Order Sch 3B para 3) and the March 2020 minimum (para 3A, which also applies to Northern Ireland's Universal Credit rates). This reproduces every published rate and stops rates falling with dwelling size. Universal Credit uses the monthly determination rather than 52 weeks of the weekly one.
- - Replaced the Scottish lists of rents, which were copies of English BRMAs' lists, with Rent Service Scotland's own lists released under FOI 202200303624, so percentile reforms scale Scottish LHA rates by Scotland's rent distributions.


## [2.114.2] - 2026-10-04

### Fixed

- - Care to Learn pays each qualifying child's childcare costs up to the weekly maximum per child, once per child, and only to young parents on a study programme (ESFA conditions of grant 2026-27).
  - The extended childcare entitlement requires a qualifying young child (SI 2022/1134 reg 13: aged three, two from April 2024, nine months from September 2024), and lets a parent or partner with limited capability for work or a specified benefit qualify without the work and income tests when the other meets them (regs 14(4) and 15(4)). The income test's boundaries now match regs 14(3)(c) and 18.
  - Maintenance loan household income treats students aged 25 or over as independent (Education (Student Support) Regulations 2011 Sch 4 para 2(1)(a)).
  - Tax-Free Childcare's caring and incapacity route uses the benefits in SI 2015/448 reg 13(1), not the Pension Credit child disability list, and treats a qualifying partner as meeting the minimum income (reg 13(2)(b)).


## [2.114.1] - 2026-10-04

### Fixed

- Use the Pension Credit assessment of income and capital, plus the savings credit payable, for Housing Benefit where the Pension Credit award is savings credit only (HB(SPC) Regs 2006 reg 27). For pensioners without earnings, while the award remains savings credit only, a rise in private pension no longer lowers net income (tested for council tenants in Great Britain); losing Pension Credit passports, such as the free TV licence at 75, still applies when savings credit ends.


## [2.114.0] - 2026-10-04

### Added

- - Add `cash_isa` and `stocks_and_shares_isa` Household wealth input variables for ISA balances.


## [2.113.6] - 2026-10-04

### Changed

- Document what `pension_credit_reported_capital` must contain (countable capital after the Schedule V disregards and reg. 19 valuation) and what it replaces, and restate its monotonicity property around the savings credit's intended exception.


## [2.113.5] - 2026-10-04

### Fixed

- - Corrected pension-age Housing Benefit and Council Tax Reduction premiums by removing adult disability and adult enhanced disability premiums absent from their statutory schedules and applying the severe disability premium's qualifying-benefit, couple, Housing Benefit non-dependant and shared carer-attribution conditions. The carer condition does not yet count Universal Credit carer-element awards (#2120).


## [2.113.4] - 2026-10-04

### Changed

- - Documented that policy changes must be mirrored in Axiom RuleSpec (rulespec-uk), and added a pull request template with the required `axiom:` line.


## [2.113.3] - 2026-10-04

### Fixed

- Split additional State Pension by each person's State Pension type in the year simulated, as basic and new State Pension already are, instead of their type in the data year. Survey ages are held fixed across projected years, so records that were on the basic State Pension in the data year stand for new State Pension cohorts later, and the part of their reported State Pension between the two flat rates was paid twice. Basic, new and additional State Pension now add up to the reported amount uprated by the flat rate.
- Council Tax Reduction income now counts Carer Support Payment, which Scottish carers receive in place of Carer's Allowance (Council Tax Reduction (Scotland) Regulations 2021 reg 57(1)(b)(iva); Council Tax Reduction (State Pension Credit) (Scotland) Regulations 2012 reg 27(1)(j)). The Scottish Carer Supplement stays out.


## [2.113.2] - 2026-10-04

### Fixed

- Deduct from each person's Universal Credit earnings only their own income tax and National Insurance on that employment or self-employment (UC Regs 2013 reg. 55(5)(b), reg. 57(2) step 3), not the whole benefit unit's tax on all income, so tax on pensions, State Pension, property, savings and dividends, the High Income Child Benefit Charge and voluntary Class 3 contributions no longer reduce earned income.


## [2.113.1] - 2026-10-04

### Changed

- - Documented that `afcs_reported` is FRS benefit code 8 (Armed Forces Compensation Scheme payments and war disablement pensions, not armed forces independence payment) and tested that AFCS payments never confer severe disability.


## [2.113.0] - 2026-10-04

### Added

- - Give joint tenants and other sharers their share of the household's rent, boarders and lodgers their own rent and private tenure, a Housing Benefit LHA category (with its own size criteria and shared-accommodation rule) beside the Universal Credit one, statutory non-dependant exclusions and apportionment, the Housing Benefit meals deduction, and Council Tax Reduction on the council tax divided among jointly liable people, each claim under its own family's scheme and exemption from non-dependant deductions.


## [2.112.1] - 2026-10-03

### Fixed

- The legacy severe disability premium and the Pension Credit severe disability addition now share one attribution of whom each carer benefit is paid for caring for (`is_cared_for_by_carer_benefit_recipient`), so a carer in another benefit unit of the household bars the legacy premium as it already barred the addition, even when that carer is ignored as a non-dependant.
- - Counted a trading loss for Class 4 NICs only in the year it is entered for, so a one-off `trading_loss` is relieved once and only its unrelieved part reduces later years' profits (new `ni_class_4_trading_loss`).
  - Isolated supplied-input provenance between simulation clones and removed it for deleted inputs, preventing Class 4 from relieving cached carry-over losses again.
  - Corrected the Class 4 property-test reference to use each year's trading allowance parameter, including the zero allowance in historical years.
- - Charged Class 4 NICs on the profits chargeable under ITTOIA 2005 Part 2 Chapter 2, after capital allowances and the trading allowance, less trading losses under SSCBA 1992 Sch. 2 para. 3 (new `ni_class_4_profits`). Losses reduce only trade profits for Class 4 and carry forward until used.


## [2.112.0] - 2026-10-03

### Added

- Add `months_since_last_birthday`, which places a person's date of birth within their year of age, and `months_since_state_pension_age`.

### Changed

- - Read Attendance Allowance from its dataset award category when supplied, retained an explicitly approximate amount fallback otherwise, and applied Northern Ireland's separate AFIP and PIP commencement dates to the legacy severe disability premium.

### Fixed

- - Apply the pensioner Council Tax Reduction earnings disregards in England (SI 2012/2885 Sch 4), Wales (WSI 2013/3029 Sch 3) and Scotland (SSI 2012/319 Sch 2). A pension-age family's net earnings are now reduced by £25 a week for a lone parent, £10 for a couple and £5 otherwise, capped at net earnings, plus the £17.10 additional earnings disregard where a work condition is met and net earnings cover it (£37.10 in Scotland from 6 April 2020 to 4 April 2021). These sums are fixed in law and are not uprated. Before, pensioner CTR disregarded no earnings.
- - Uprate Northern Ireland domestic rates when projecting datasets, by the growth in the combined regional and district rate poundage (Department of Finance poundages to 2026-27, weighted by council domestic rates paid; 4.33% a year from 2027-28). Previously every projected year kept the data year's bills.
- Gave the generated adults in the Universal Credit capital-income and State Pension property tests explicit claimant-or-partner roles, so an adult under 20 is no longer presumed to be the other adult's child.
- The legacy benefit severe disability premium now qualifies on the benefits the Regulations list (Attendance Allowance, the DLA care component at the middle or highest rate, the PIP daily living component at either rate, and Armed Forces Independence Payment), pays a couple only when both partners qualify or the other partner is blind, pays the single rate when a carer benefit is paid for one partner, and is barred by a non-dependant aged 18 or over or by a carer benefit paid for the claimant. The tax credit severe disability flag now counts higher-rate Attendance Allowance and Armed Forces Independence Payment instead of all Armed Forces Compensation Scheme payments.
- Set State Pension age from each person's date of birth under Pensions Act 1995 Schedule 4 paragraph 1, including the rise from 66 to 67 for people born on or after 6 April 1960 (Pensions Act 2014 s.26): 66-year-olds move below State Pension age through 2026-27 and 2027-28, and are all below it from 2028-29. The Savings Credit age test, the split between basic and new State Pension, and additional State Pension now follow each person's own State Pension age.
- - Removed NumPy's generic-timedelta deprecation warning from State Pension date arithmetic without changing calculated dates.
- - Household calculations default an unspecified birthday position to six months before 6 October, implying a 6 April birth date and making an entered age of 66 above State Pension age at that check in 2026-27 and below it in 2027-28, while fractional ages or `months_since_last_birthday` can specify a different inferred birth date even when other people supply birthday months.
- - Added replacement guidance for reforms, structural reforms, nested scenarios and saved API policies using the removed male and female State Pension age parameters, rejecting obsolete simulation changes before resetting existing policy.
- - A member at least 16 years younger than a claimant flagged as a parent is now presumed to be their child at any age, unless a member under 20 and at least 16 years younger already explains the flag. So a flagged lone parent living only with an adult son or daughter is no longer inferred as a couple. Without any parent flag the under-20 limit stays, because survey childless couples carry no flags.

### Removed

- Remove `gov.dwp.state_pension.age.male` and `gov.dwp.state_pension.age.female`, a single State Pension age for each year. The statutory timetable by date of birth replaces them: `gov.dwp.state_pension.age.age_by_birth_date` (the age, in months) and `day_by_birth_date` (the day), with `male.age` and `male.born_before` for men born before 6 December 1953. A reform to State Pension age now changes those rows, for example the ages for births from a given date; code that read a State Pension age should read `state_pension_age` or `is_SP_age`.


## [2.111.2] - 2026-10-03

### Fixed

- - Apply the State Pension Credit severe disability addition's residence and carer conditions (SPC Regs 2002 Sch I paras 1-2 and reg 6(5)): no other resident aged 18 or over, ignoring qualifying-benefit recipients, blind people and qualifying young persons; and a carer benefit reduces or removes the addition only when it is paid for caring for a qualifying claimant or partner, so a claimant's own Carer's Allowance no longer removes it. Pension-age Housing Benefit and Council Tax Reduction follow once their severe disability premium reads this variable.


## [2.111.1] - 2026-10-03

### Fixed

- - Take the Housing Benefit earnings disregards from net earnings only, as SI 2006/213 and SI 2006/214 Schedule 4 require. The £5, £10 and £25 weekly disregards are now capped at the claimant's and partner's net earnings instead of being deducted from any income, including the State Pension, and they are no longer uprated with CPI. The additional earnings disregard is £17.10 (it was £37.10, uprated), and it now needs its work conditions (one person aged at least 25 working 30 hours, or 16 hours for lone parents, couples with a child and disabled workers) and net earnings covering the other disregards, childcare charges and £17.10. A working-age claimant on Income Support, income-based Jobseeker's Allowance or income-related Employment and Support Allowance has all earnings disregarded.


## [2.111.0] - 2026-10-03

### Added

- - Add `uc_has_offer_of_paid_work_starting_by_end_of_next_assessment_period` (reg 32(1)(a)) and `uc_is_temporarily_absent_from_claimant_household` (reg 32(1)(b)(iii)) inputs, and `uc_childcare_treated_as_in_paid_work` and `uc_unable_to_provide_childcare` for the Universal Credit childcare work condition.

### Fixed

- - Apply the Universal Credit childcare work condition's partner exceptions and treated-as-working rules (UC Regs 2013 reg 32). A couple now meets it when one member is in paid work and the other is in paid work or unable to provide childcare because of limited capability for work, caring for a severely disabled person or temporary absence. A claimant receiving statutory sick, maternity or paternity pay or maternity allowance is treated as in paid work.


## [2.110.0] - 2026-10-03

### Added

- Add `carers_allowance_pre_overlap`, `carer_support_payment_pre_overlap`, their `*_overlapping_benefits` totals, `overlapping_state_pension` and `is_entitled_to_carer_benefit`. `carers_allowance` and `carer_support_payment` are now the amounts payable after the overlapping-benefit reduction.

### Fixed

- - Reduced Carer's Allowance and Carer Support Payment by overlapping benefits, required claimant or partner entitlement for Pension Credit carer additions and carer premiums, and required payment for the Universal Credit non-dependant carer exemption.


## [2.109.8] - 2026-10-03

### Changed

- Require policyengine-core 3.32.12 or later, whose simulation branches copy cached arrays only when they first read them, so marginal tax rates and labour supply responses use less memory with unchanged results.

### Fixed

- - `cliff_evaluated` no longer flags people under 18. It now flags exactly the adults whose marginal tax rate is simulated.
  - The Universal Credit two-child limit age exemption reform (`gov.contrib.two_child_limit.age_exemption.universal_credit`) now lifts the limit for exempt families. It no longer switches the higher first-child amount on or off.
  - `Simulation.apply_dynamics` now works under pandas 3. It gives zero rather than NaN FTE responses for people without employment income, and no longer changes employment income for people it excludes from labour supply responses. It now reads exclusions and elasticities in the year the dynamics apply to.
  - Replaced `policyengine_uk/tests/behavioral_responses/test_labour_supply_responses.yaml`, which never ran, with tests in `test_behavioral_responses.py` that run without survey data.
- Added the 1 April 2023 National Minimum Wage and National Living Wage rates (S.I. 2023/354); 2023 had used the April 2022 rates, for example £9.50 instead of £10.42 for workers aged 23 or over. Every minimum wage rate now cites the statutory instrument that set it.


## [2.109.7] - 2026-10-03

### Changed

- - Tighten the Housing Benefit passport tests: hold Guarantee Credit at nil in the contributory-benefit property control, and base the applicable-income arithmetic fixtures on earnings and working tax credit rather than Child Benefit.

### Fixed

- - Disregard the whole income and capital of a Housing Benefit claimant in receipt of Income Support, income-based Jobseeker's Allowance or income-related Employment and Support Allowance, as SI 2006/213 Schedule 5 paragraph 4 and Schedule 6 paragraph 5 (Northern Ireland: SR 2006/405 Schedule 6 paragraph 4 and Schedule 7 paragraph 5) require, so they get maximum Housing Benefit. These benefits were counted as income and tapered. The passport has no age condition, so it covers mixed-age couples whose younger member is on one of these benefits (SI 2006/213 regulation 5(1)(b)). Adds `in_receipt_of_income_support_jsa_ib_or_esa_ir`.


## [2.109.6] - 2026-10-03

### Fixed

- - Encode petrol and diesel fuel duty as its dated statutory schedule (52.95p to 31 December 2026, 55.95p from 1 January 2027, 57.95p from 1 March 2027 under SI 2026/164 as amended by SI 2026/555), day-weighted across each model year, with April RPI uprating from 2027 forecast from the OBR March 2026 RPI series. Model year 2027 is now 59.77p a litre rather than a calendar-year average of 59.25p. Move LPG and natural gas rate steps to 1 January and 1 March 2027, and drop the 2012 petrol and diesel rate that was never charged.


## [2.109.5] - 2026-10-03

### Changed

- Run the CI Test job on Linux arm64 with four pytest-xdist workers (pytest-xdist is now a dev dependency), cancel superseded pull request runs, and time the job out after 60 minutes.


## [2.109.4] - 2026-10-03

### Fixed

- - Date the Pension Credit exclusion of mixed-age couples (State Pension Credit Act 2002 s.4(1A)) from 15 May 2019, and model the SI 2019/37 article 4 saving. Before the change, mixed-age couples could claim Pension Credit and pension-age Housing Benefit, and now take that route rather than Universal Credit. Afterwards, a couple entitled to Pension Credit or pension-age Housing Benefit on 14 May 2019 keeps them while it stays entitled. The saving is a new input, `has_mixed_age_couple_pension_credit_saving`, which by default is inferred from reported Pension Credit or pension-age Housing Benefit without reported Universal Credit, where the older member was born by 1954. A family on the Pension Credit route is no longer eligible for Universal Credit.


## [2.109.3] - 2026-10-03

### Fixed

- - Pension Credit assessable capital now reads `is_claimant_or_partner` rather than the Universal Credit claimant flag to decide whose person-level capital counts, and the legacy and Pension Credit person-level capital parameter descriptions name that flag. The Lifetime ISA tests now set it on families the age presumption would otherwise treat as couples, and pin that Pension Credit ignores the Universal Credit flag.


## [2.109.2] - 2026-10-03

### Changed

- Since 2.106.0, `carer_support_payment` means the Carer Support Payment component only, as "carer support payment" does in the reserved-benefit regulations since SI 2026/246. The Scottish Carer Supplement is the separate `scottish_carer_supplement`; code that summed `carer_support_payment` for the total paid to a Scottish carer must add both.


## [2.109.1] - 2026-10-03

### Fixed

- Stop exempting mixed-age couples on Universal Credit from the benefit cap (UC Regs 2013 regs 79, 82 and 83 have no age exception), and stop treating them as pensioners for Council Tax Reduction (SI 2012/2885 reg 3, WSI 2013/3029 reg 3, SSI 2021/249 reg 3). The cap's age exemption now follows which Housing Benefit regulations apply (HB Regs 2006 reg 5), through the new `housing_benefit_pension_age_regulations_apply`; the CTR pensioner test is the new `council_tax_reduction_pensioner`. Both read the claimant and partner (`is_claimant_or_partner`), and a Universal Credit award counts only where one of them is under State Pension age, so a pensioner whose only younger member is an 18- or 19-year-old dependant keeps pensioner treatment, with or without `is_parent`. CTR amounts change only in England, where such couples move to the local working-age scheme; in Wales and Scotland CTR changes only through the capped Universal Credit counted as income. Outside the five English councils the model simulates (Newham, Merton, Kingston upon Thames, Westminster and Oxford), the working-age scheme uses reported CTR, so a household calculation for a mixed-age couple on Universal Credit in the rest of England now shows CTR of £0 unless a reported amount is entered.


## [2.109.0] - 2026-10-03

### Added

- Add an optional State Pension earnings-path guarantee (`gov.dwp.state_pension.triple_lock.earnings_path_guarantee`), so reforms that keep the pension in line with earnings over time, such as one reading of the plan announced in September 2026, can be modelled as parameter changes. Off under current law.

### Changed

- Computed the State Pension triple lock from September CPI and May-July AWE total pay growth used in each uprating review, followed by OBR September CPI and Q2 earnings forecasts and then calendar-year growth, with macro scenarios moving those forecasts and `active: false` leaving non-negative earnings growth; April 2027's 3.9% rise and projected £250.71 new State Pension weekly rate use the 15 September 2026 first earnings estimate and stay provisional until the October labour market release, the vintage the review uses.
- Changed `yoy_growth.triple_lock` to use the previous year's September CPI and May-July AWE inputs rounded to 0.1 percentage points before taking the maximum of the included elements and configured floor, including CPI forecast gaps for observation years 2026–2030 and earnings forecast gaps for 2027–2030, with April 2027 determined by the provisional 3.9% earnings input; `triple_lock.outturn` is null from 2012, the generated uprating series runs through April 2074 and follows rounded lagged calendar-year earnings from April 2035 under the stored baseline, and basic and new State Pension levels are about 0.48% higher in 2027–2034 than under the previous baseline, with a growing gap thereafter and the 2027-onward changes provisional until the October 2026 labour market release.


## [2.108.0] - 2026-10-02

### Fixed

- Universal Credit no longer counts actual savings interest, dividends or rent as unearned income: regulation 66(1) of the Universal Credit Regulations 2013 lists no description that covers them, so capital counts only through its assumed yield (tariff income).
- - Stopped the trading allowance being deducted on top of expenses already netted out of self-employment profit (ITTOIA 2005 Part 6A). It now gives full relief only where profit is within the allowance, and partial relief when the new optional `self_employment_gross_receipts` input shows that expenses and capital allowances fall short of it. The allowance now starts in 2017-18.

### Removed

- Removed the `gov.dwp.universal_credit.means_test.income_definitions.capital_derived` parameter, which gated the removal of interest, dividends and rent from Universal Credit unearned income.


## [2.107.0] - 2026-10-02

### Added

- - Added HBAI population variables (`is_hbai_dependent_child`, `is_hbai_adult`, `is_hbai_working_age_adult`, `is_hbai_pensioner`, `hbai_person_type`, and the equivalence-scale child bands) following the HBAI FYE 2025 glossary, `is_claimant_or_partner` for the single adult or couple a benefit unit is formed around, and programme-named child, young person and responsibility variables for Universal Credit, tax credits, the legacy means-tested benefits, the WTC childcare element and student support.

### Changed

- - Deprecated the generic age-18 variables (`is_child`, `is_adult`, `num_children`, `num_adults`, `family_type`, `child_index`, the eldest and youngest child and adult ages, `benunit_count_children`, `benunit_count_adults`, the disabled child and adult counts, `is_WA_adult`, `is_young_child`, `is_older_child`). They keep their formulas for downstream users, but no model rule reads them any more: each programme uses its own legal definition of a child or young person and of the claimant and partner.

### Fixed

- - Fixed benefit-unit structure: a lone parent living with an 18- or 19-year-old still at school is no longer treated as a (married) couple, a couple with such a dependant is no longer treated as single or a lone parent, and a 16- or 17-year-old heading their own benefit unit is a single claimant rather than a couple with themselves as the child. Lone parent, single claimant and couple are now mutually exclusive.
  - A benefit unit now has at most two claimants or partners: the head (the eldest adult head if more than one is given, or the eldest adult if the head is not an adult) and one partner (a member flagged as a parent if there is one, otherwise the eldest other adult). When the head is not flagged as a parent but two other members are, those two are the couple. Without relationship inputs, a member under 20 and at least 16 years younger than the head is presumed to be the head's child rather than their partner, so a lone parent with an 18-year-old at university stays single and a couple with one stays a couple of two. Datasets and users can supply `is_claimant_or_partner` directly.
  - Fixed Marriage Allowance and the CPS marriage reforms to transfer allowance and split income only between spouses or civil partners, never from a child in the benefit unit; the Tax-Free Childcare work condition to test the applicant and partner only; the WTC lone parent, couple, disability and childcare elements and eligibility routes to use the tax credit claimant and child definitions; and the DfE schemes (Care to Learn, Childcare Grant, Parents' Learning Allowance, extended childcare income test) to use each scheme's own definition of a child or of the parent and partner.
  - The HBAI equivalence scale now weights HBAI adults and dependent children, which changes factors only in households with no one aged 18 or over.
- - Updated legacy benefits to use claimant and partner roles and programme-specific child definitions for legacy benefit allowances, income disregards, capital allocation, disability premiums, Housing Benefit childcare charges, and Council Tax Reduction exemptions.
  - A child or young person placed with the family by a local authority is no longer counted as a member of the family for the legacy benefits (Income Support Regulations 1987 reg 16(4); Housing Benefit Regulations 2006 reg 21(3)).
  - Housing Benefit's pension-age route now tests the claimant and any partner (SI 2014/1230 reg 6A(4)), so a pensioner living with an 18- or 19-year-old dependant can make a new Housing Benefit claim.
- - Replaced age-18 child/adult flags in the LHA shared accommodation rate and the benefit-cap rates with claimant/partner status and responsibility for a child or young person. Because one LHA category and one benefit cap serve both Universal Credit and Housing Benefit, the family rates apply if either scheme's test is met (UC regs 4-5, including the reg 5(1)(a) route for 16-year-olds; HB reg 19), via the new `is_responsible_for_child_or_young_person_for_uc_or_housing_benefit`.
  - Renters under 35 receiving attendance allowance, the DLA care component at the middle or highest rate, or the PIP daily living component are now excepted from the shared accommodation rate (UC Regulations 2013 Sch 4 para 29(5)). The exception is UC's; the Housing Benefit "young individual" definition (HB Regulations 2006 reg 2(1)) has no disability exception, but the model uses one LHA category for both schemes. The other paragraph 29 exceptions and the conservative LHA non-dependant proxy remain as documented limits.
- - Universal Credit, Housing Benefit, Income Support, tax credit and Council Tax Reduction means tests now count only the income of the claimant, any partner and the programme's own children or young persons, the members the model already counted. The income of any other member of the benefit unit no longer counts: for example an 18- or 19-year-old who is presumed to be the claimant's child but is neither a partner nor a qualifying young person. The same applies to the hours behind the Housing Benefit worker disregard. The shared helper is `add_for_members`. The regulations count only the claimant's and partner's income (UC Regulations 2013 reg 22; HB Regulations 2006 reg 25; IS Regulations 1987 reg 23; Tax Credits Act 2002 s.7; Council Tax Reduction Schemes (Prescribed Requirements) (England) Regulations 2012 Sch 1 para 11). Dropping dependants' own income as well is left to a follow-up, because some survey records give children adult-level incomes.
- - Applied Pension Credit age conditions, income assessment and carer and severe disability additions to claimants and partners rather than dependent children and young people, and removed the severe disability addition's child veto.
  - The Pension Credit severe disability addition now follows SPC Regulations 2002 Sch I para 1(1) and reg 6(5): a claimant with a partner qualifies if both receive a qualifying disability benefit and a carer benefit is paid for at most one of them (double amount when none is paid, single amount when one is), or if one receives it, the other is blind and no carer benefit is paid for the first (single amount). The person cared for is not observed, so each carer benefit paid in the benefit unit is taken to be for a different claimant or partner, and never for its recipient (a qualifying claimant's own Carer's Allowance does not bar them). The household non-dependant residence test and the mixed-age transitional protection remain unmodelled.
  - Guarantee Credit is now paid only to benefit units eligible for Pension Credit, so it can no longer act as a passport (for example to targeted childcare) for families that do not qualify.
- - Apply Universal Credit age conditions, childcare work conditions, and household capital allocation to claimants and partners, with documented proxies for the observable minimum-age exceptions from age 16. Rename the capital allocation helper to `household_uc_unreported_claimants`.


## [2.106.1] - 2026-10-02

### Fixed

- - Hold the NICs primary threshold, upper earnings limit, secondary threshold and Class 4 lower and upper profits limits at their 2026-27 levels through 2030-31, as announced at Budget 2025, with a reference for each year. CPI uprating resumes in 2031-32; before this change the Class 4 limits were uprated from 2027-28 and the primary threshold and upper earnings limit from 2028-29. Also correct the 2025-26 lower earnings limit to £125 a week (SI 2025/288).


## [2.106.0] - 2026-10-02

### Added

- Add `scottish_carer_supplement`, the Scottish Carer Supplement paid with Carer Support Payment from 15 March 2026. `carer_support_payment` is now the Carer Support Payment component only, so totals summed by variable name need both variables.

### Fixed

- Count Carer's Allowance and Carer Support Payment as Pension Credit income (SPC Regs 2002 reg 15(1)), and split the Scottish Carer Supplement out of Carer Support Payment into its own variable so that Pension Credit and Housing Benefit leave it out (SI 2026/246).


## [2.105.1] - 2026-10-02

### Fixed

- Apply the Local Housing Allowance cap to the eligible rent before the Housing Benefit taper and non-dependant deductions, as SI 2006/213 regs 12D(2)(a), 70 and 71 (SI 2006/214 regs 12D, 50 and 51 at pension age) require, rather than capping the tapered rent.


## [2.105.0] - 2026-10-02

### Added

- Add `pension_credit_reported_capital`, a benefit-unit input that replaces the household proxy in Pension Credit assessable capital when a dataset records the claimant's and partner's own capital (default -1: no change).


## [2.104.8] - 2026-10-02

### Fixed

- Hold Northern Ireland households' council tax flat when a dataset is projected forward, instead of growing it by England's council tax forecast: the uprating code looked for the label `NORTHERN IRELAND` (with a space), so Northern Ireland fell through to England. Region labels outside the `Region` enum now raise rather than taking England's growth.


## [2.104.7] - 2026-10-02

### Fixed

- Count State Pension as Universal Credit unearned income (retirement pension income, UC Regs 2013 regs 66(1)(a) and 67). Mixed-age couples on UC were having their State Pension ignored.


## [2.104.6] - 2026-10-02

### Fixed

- Copy arrays read from the simulation before writing into them in the Universal Credit rebalancing and PIP phase-in scenario modifiers, so the cache changes only through `set_input`. Results are unchanged; a new code-health test fails on in-place writes into cached arrays.


## [2.104.5] - 2026-10-02

### Fixed

- Give households with an unknown region the UK-wide private rent index when uprating rent, so datasets containing `Region.UNKNOWN` (such as Survey of Personal Incomes records with an address abroad) can be simulated instead of raising `ParameterNotFoundError`.


## [2.104.4] - 2026-10-02

### Fixed

- - `Simulation(reform=...)` and `Microsimulation(reform=...)` accept structural `Reform` classes again, including classes built by `Reform.from_dict` and `set_parameter`, and tuples of reforms applied in order. Every one of these raised `TypeError` since the `Scenario` refactor, because `Scenario.from_reform` instantiated the class without the baseline system that policyengine-core's `Reform.__init__` requires. A reform class is now applied to the simulation's own tax-benefit system the way `Simulation.apply_reform` applies it. A `Reform` instance is rejected with a clear error, since its own state would be lost. Dict reforms are unchanged.


## [2.104.3] - 2026-10-02

### Fixed

- - Count contributory JSA once in `household_benefits`. `HOUSEHOLD_BENEFIT_VARIABLES` listed `jsa_contrib` twice, which overstated household benefits, net income and gross income by each household's contributory JSA. Also remove a duplicate `pension_credit` from the means-tested cost-of-living qualifying benefits (no output change), and test that no list of variable names repeats an entry.


## [2.104.2] - 2026-10-01

### Fixed

- Disregard the whole income and capital of Pension Credit guarantee credit recipients in the England pensioner, Wales and Scotland council tax reduction schemes, so they get the maximum reduction less non-dependant deductions whatever their income or savings (SI 2012/2885 Sch 1 para 13; WSI 2013/3029 Sch 1 para 7; SSI 2012/319 reg 24). For savings-credit-only recipients, use the Pension Credit assessment of income plus the savings credit paid, and of capital (para 14; para 8; reg 25). Their reduction can fall, because the savings credit counts as income and the capital limit applies to all the capital Pension Credit counts, not only savings.


## [2.104.1] - 2026-10-01

### Fixed

- Count contributory Employment and Support Allowance, Maternity Allowance, industrial injuries benefit and (from 19 November 2023) Scottish Carer Support Payment as Universal Credit unearned income, as UC Regs 2013 reg. 66(1)(b)(ii), (viii), (ix) and (iiia) require. Carer Support Payment counts only its carer support payment component (not the Scottish Carer Supplement) and only up to a year of Carer's Allowance.


## [2.104.0] - 2026-10-01

### Added

- - Added a capital gains realisation elasticity for gains qualifying for Business Asset Disposal Relief: while `gov.simulation.capital_gains_responses.separate_badr_elasticity` is on, those gains respond with `badr_elasticity` (1.4, the OBR's assumption for BADR gains) and the person's other gains with the main elasticity, both to the same share-weighted rate change. The switch is off by default, so existing results don't move.

### Fixed

- - Fixed marginal tax rates losing precision at large values: `marginal_tax_rate_on_capital_gains`, `marginal_tax_rate`, `marginal_tax_rate_wrt_employer_cost` and the labour supply derivative now add £1,000 or 0.1% of the value, whichever is larger, and divide by the step as stored in float32. A fixed £1,000 step had read the 24% main rate of capital gains tax as 24.8% at £185m of gains and 23.2% at £561m, and anywhere from -2.4% to 48.8% above £1bn, which fed straight into the capital gains realisation response. Below £1m the step is still £1,000, so readings there move only where float32 rounds the £1,000 step, and then by less than 0.01 percentage points.


## [2.103.0] - 2026-10-01

### Added

- - Added the Lifetime ISA holdings that microcosm datasets carry (`lifetime_isa_balance`, `has_lifetime_isa`, `household_lifetime_isa_balance`) and the Lifetime ISA withdrawal-charge parameters. Universal Credit, Housing Benefit, Income Support, income-based JSA, income-related ESA and Pension Credit now count a Lifetime ISA at its surrender value (75% of the balance under 60, the whole balance from 60) as capital of the holder's own benefit unit when the holder is its claimant or partner, and not before the Lifetime ISA existed (6 April 2017). Datasets without the columns are unaffected.


## [2.102.6] - 2026-09-30

### Fixed

- Charge secondary (employer) Class 1 National Insurance on employees over state pension age. SSCBA 1992 s.6(3) ends only primary (employee) contributions at pensionable age.


## [2.102.5] - 2026-09-30

### Fixed

- Let families in which every adult is over State Pension age make new Housing Benefit claims, as SI 2014/1230 reg 6A(4) allows. They no longer need a reported claim, and `would_claim_uc` no longer blocks them because Universal Credit is not available to them. Household calculations previously paid pension-age renters no Housing Benefit, and pension-age families in the Enhanced FRS who report Housing Benefit lost it whenever they drew `would_claim_uc`. Working-age and mixed-age families keep the existing continuing-award rule.


## [2.102.4] - 2026-09-30

### Changed

- - Require policyengine-core 3.32.9 or later, which sends `HUGGING_FACE_TOKEN` to public but gated Hugging Face repos such as policyengine-uk-data-private, and stop exporting `HF_TOKEN` in CI, the workaround that release makes unnecessary.


## [2.102.3] - 2026-09-28

### Changed

- - Rebase the absolute poverty line to HBAI's FYE 2025 reference year from FYE 2022 onward, as DWP has reported it since March 2026: 431.69 BHC / 373.89 AHC a week at FYE 2025. On the enhanced FRS in 2026-27, absolute poverty rises by about 4 points overall and about 7 points for children after housing costs.


## [2.102.2] - 2026-09-27

### Fixed

- - Fixed Class 4 National Insurance deducting employee Class 1 contributions from trading profits; Class 4 is now charged on the full profits, as SSCBA 1992 Schedule 2 requires, with the regulation 100 annual maximum still limiting combined liability.


## [2.102.1] - 2026-09-27

### Fixed

- - Fixed Class 4 National Insurance dropping the additional-rate band above the Upper Profits Limit when uprated thresholds are not round numbers. The regulation 100 annual maximum no longer leaves its Case 1 choice to float32 rounding. It applies only when primary Class 1 contributions (or, before 6 April 2024, Class 2 contributions) are also payable, and it ignores Class 2 from 6 April 2024 as SI 2024/377 requires. It also no longer returns NaN when a reform sets the main Class 4 rate to zero.


## [2.102.0] - 2026-09-25

### Added

- - Added household alcohol duty with strength bands, draught relief, and fiscal-year weighting.
- - Added household tobacco duty with cigarette minimum duty and fiscal-year weighting.
- - Added car vehicle excise duty using registration dates, emissions, fuel type, engine size and list price.
- - Added LPG and natural road fuel gas to fuel duty, including the 2026-27 staged increases.
  - Documented the gas-rate projection limits and different year bases in aggregate tax results.


## [2.101.0] - 2026-09-25

### Added

- Added `net_wealth` (total wealth net of mortgage, consumer, and student loan debt) and the `mortgage_debt` and `consumer_debt` household inputs. Unlike gross `total_wealth`, net wealth can be negative when a household's debts exceed its assets.


## [2.100.1] - 2026-09-23

### Fixed

- Stop projecting `domestic_energy_consumption`, `electricity_consumption` and `gas_consumption`. The data build calibrates them to NEED mean kWh at Ofgem Q2 2026 unit rates, so the stored values already carry FY26/27 price levels and projecting from the data year re-applied price changes that were already included. This reverses the direction of the fix in #1860, which resolved the #1859 inconsistency by uprating electricity and gas to match the aggregate rather than by removing all three. Modelled energy spending in projected years falls by about 8%.


## [2.100.0] - 2026-09-22

### Added

- - Add the six April 2023 unitary authorities (Cumberland, North Northamptonshire, North Yorkshire, Somerset, West Northamptonshire, Westmorland and Furness) to the `LocalAuthority` enum, so a dataset on the April 2023 local authority roster can supply `local_authority` for every household.


## [2.99.2] - 2026-09-21

### Fixed

- - Fixed `in_relative_poverty_bhc` and `in_relative_poverty_ahc` to take the 60% line from the median over individuals (household weight times household size), as DWP's HBAI series does, instead of the median over households. This is a definition change, not a data change, and it moves measured relative poverty: on the enhanced FRS 2024/25 (version 1.57.3) the BHC flag goes from 18.3% to 19.7% of individuals at 2024 and from 17.4% to 19.3% at 2026, the AHC flag from 22.3% to 23.7% and from 21.0% to 23.3%. Also corrected the BHC flag's label, added `poverty_threshold_ahc` as the AHC twin of `poverty_threshold_bhc` and documented the absolute-versus-relative pair on each flag; the absolute flags are unchanged.


## [2.99.1] - 2026-09-18

No significant changes.


## [2.99.0] - 2026-09-18

### Added

- - Add three person-level inputs, `capital_gains_badr`, `capital_gains_residential_property` and `capital_gains_carried_interest`, as components of `capital_gains`, and charge each at its own schedule in `capital_gains_tax`: new parameters `gov.hmrc.cgt.badr.rate` and `.lifetime_limit`, `gov.hmrc.cgt.residential_property.{basic,higher,additional}_rate` and `gov.hmrc.cgt.carried_interest.{basic,higher,additional}_rate`. The annual exempt amount goes to the highest-rate schedule first, relief gains take the unused basic rate band before other gains (TCGA 1992 s. 1I(4)-(6)), and the remaining band goes where it saves most. With the inputs absent or zero the liability is unchanged. A reform that changes only `gov.hmrc.cgt.{basic,higher,additional}_rate` no longer reaches residential property, carried interest or relief gains; to tax every gain at income tax rates, set the `residential_property` and `carried_interest` rates too and set `gov.hmrc.cgt.badr.lifetime_limit` to zero.

### Fixed

- - Open dataset H5 files read-only when loading. huggingface_hub 1.32.0 stores cached downloads as read-only blobs, and the default append mode refused them, so every dataset-backed simulation failed with a PermissionError.


## [2.98.0] - 2026-09-16

### Added

- - Add `would_claim_carers_allowance` (person) and `would_claim_uc_childcare` (benefit unit) take-up inputs, both defaulting to true, and recognise 35 or more weekly care hours in `is_carer_for_benefits` so a dataset can qualify carers for the Universal Credit carer element and the legacy carer premiums from reported hours without paying Carer's Allowance to every carer.


## [2.97.2] - 2026-09-10

### Fixed

- - Removed the Scottish Child Payment baby bonus from the baseline. The £40/week rate for under-1s was announced in the Scottish Budget 2026-27 but is not in legislation (SSI 2026/170 reg 8 sets a single flat rate with no under-1 tier), so from 2027 an eligible under-1 in Scotland was scored £2,080.00 against the statutory £1,500.20, overstating household net income by £579.80. It is now off in the baseline and only applies when a reform sets `gov.contrib.scotland.scottish_child_payment.in_effect`.


## [2.97.1] - 2026-09-10

### Fixed

- - Fixed the lagged CPI and lagged average earnings series ending at a hardcoded 2029, which froze lagged average earnings at its 2028 growth rate and left the index around 14% low by 2039.


## [2.97.0] - 2026-09-08

### Added

- - Added the is_uc_claimant input to identify Universal Credit claimants and partners from recorded benefit-unit relationships.

### Fixed

- - Fixed Universal Credit claimant classification and work allowances for families with qualifying young people, and excluded claimants from their own ordinary and disability child elements and two-child-limit counts.


## [2.96.1] - 2026-09-07

### Changed

- - Updated the private rent index to the ONS Price Index of Private Rents, which runs to July 2026 and raises Local Housing Allowance rates from 2024.


## [2.96.0] - 2026-09-06

### Added

- - Added the national maximum Local Housing Allowance, which caps the Broad Rental Market Area percentile and binds in central London.

### Fixed

- - Fixed frozen LHA rates being re-based to the first year of the freeze rather than held at the level last determined, and read the percentile and national maximum at that determination year so a later change cannot move a frozen rate.
- - Fixed the Universal Credit housing costs element using the weekly Housing Benefit maximum LHA annualised by 52, rather than the statutory monthly maximum.


## [2.95.0] - 2026-09-01

### Removed

- - Removed the obsolete UK release action that silently attempted to run deleted downstream dependency-update scripts.


## [2.94.0] - 2026-08-30

### Changed

- - Added shared AI contributor instructions that route tool-specific guidance into common engineering documentation.

### Removed

- - Removed Python 3.9 and 3.10 support; supported versions are now Python 3.11–3.14.


## [2.93.1] - 2026-08-28

### Fixed

- Place earnings quintiles against thresholds taken from the observed earnings distribution of working adults, rather than ranking the whole population on actual earnings. Ranking everyone, children included, left the bottom two quintiles entirely without earners, placed every potential labour-market entrant at the steep end of the OBR Table A1 elasticities, and left those quintiles with no employed donors — so `impute_wages_for_nonworkers` returned a wage of zero for them, which silently bars entry into employment. Wage donors are now grouped by sex and age band, which also breaks the circular dependency between the two functions.

  Non-workers are placed on the quintile table at full-time-equivalent income. This is an assumption beyond the cited sources, and it is material: unscaled 18.8-hour placement moves entrants to quintile 1 and roughly doubles the elasticity they draw. Documented in the module with the bound and how to reproduce it.


## [2.93.0] - 2026-08-28

### Added

- - Add `tax_free_childcare_spend_routed_share`, a per-child input for the share of childcare spending paid through a Tax-Free Childcare account. Only routed spending attracts the top-up, and `childcare_expenses` is annual. The share is measured across the eligible period, not the whole year, because `tax_free_childcare` already prorates annual spending by the eligible fraction and a whole-year share would discount the same months twice. Defaults to 1 — a neutral all-spend-routed assumption rather than a statutory requirement — and is clipped to 0-1, so no household calculation changes. The dataset build may supply an HMRC-derived account-activity duration proxy rather than an observed routed-expenditure share; see policyengine-uk-data.


## [2.92.2] - 2026-08-28

### Fixed

- - Apply the Tax-Free Childcare rate to the total paid to the provider rather than grossing it up as if it were the parent's deposit. The parameter is 20% of household and government contributions combined, and its reference is the section of the Childcare Payments Act that defines the gross-side rate, so dividing by `(1 - rate)` applied deposit-side arithmetic to a gross-side rate. Modelled spending on the Enhanced FRS falls 14.5%, less than the 20% the rate change implies, because the per-child cap binds for many recipients. Also pro-rate the top-up by the share of the year a family is eligible rather than only its cap, which changes nothing on a built dataset today because `tax_free_childcare_eligible_declaration_periods` is binary by construction.


## [2.92.1] - 2026-08-28

No significant changes.


## [2.92.0] - 2026-08-26

### Added

- Added `private_pension_wealth` (Household, imputed from the Wealth and Assets Survey) as an explicit capital disregard: it is not a capital source in any means test, `corporate_wealth` no longer describes private pensions, `total_wealth` includes it, and a new `corporate_sector_wealth` (corporate plus private pension wealth) is the allocation key for shareholding, corporate land value and the employer NI capital response so those keys do not move when the data splits pension wealth out of corporate wealth (policyengine-uk-data#452).


## [2.91.0] - 2026-08-17

### Added

- - Added an auxiliary capital gains realisation elasticity with respect to the marginal tax rate, alongside the existing retention-rate elasticity.


## [2.90.3] - 2026-08-14

### Changed

- UC deductions documentation: promote the aggregate caveat - reform aggregates (poverty counts, floor-reform costs) run roughly 40% low because the model's UC caseload falls short of administrative counts (policyengine-uk-data#452 tracks the calibration fix; #450 tracks moving deduction imputation to the dataset build); per-household statistics are the validated, quotable layer. Also note the rate distribution is national (regional factors scale incidence only, so regional composition differences are not modeled) and that annual per-household amounts are upper bounds for spell-limited deduction types.


## [2.90.2] - 2026-08-13

No significant changes.


## [2.90.1] - 2026-08-12

No significant changes.


## [2.90.0] - 2026-08-12

### Added

- Universal Credit deductions: latent deduction demand assigned from DWP deductions statistics (incidence by region, rate distribution, type combinations), the deductions cap including the 2025 Fair Repayment Rate, last resort deductions exempt from the cap, reform switches to abolish advance, third party or government debt deductions, and a protected minimum floor lever limiting combined deductions and benefit cap reductions (JRF-style floor reforms). Per-household statistics are validated against the DWP deductions statistics; weighted aggregates (deducting households, total deducted, the cost of floor reforms) run low in proportion to the model's UC caseload shortfall (policyengine-uk-data#452) and should not be quoted without that caveat - see the deductions validation page in the documentation for the limitations that bound reform estimates.


## [2.89.4] - 2026-07-27

### Fixed

- Lower Northern Ireland's regional land intensity from 0.673 to 0.44, interpolating from price-similar regions consistently with Scotland and Wales.


## [2.89.3] - 2026-07-23

No significant changes.


## [2.89.2] - 2026-06-18

No significant changes.


## [2.89.1] - 2026-06-17

No significant changes.


## [2.89.0] - 2026-06-11

### Added

- - Added direct `gs://` dataset loading for UK simulations, including support for GCS generations and PolicyEngine data-version metadata.


## [2.88.65] - 2026-06-07

No significant changes.


## [2.88.64] - 2026-06-07

No significant changes.


## [2.88.63] - 2026-06-07

No significant changes.


## [2.88.62] - 2026-06-07

No significant changes.


## [2.88.61] - 2026-06-07

No significant changes.


## [2.88.60] - 2026-06-07

No significant changes.


## [2.88.59] - 2026-06-06

No significant changes.


## [2.88.58] - 2026-06-06

No significant changes.


## [2.88.57] - 2026-06-06

No significant changes.


## [2.88.56] - 2026-06-06

No significant changes.


## [2.88.55] - 2026-06-06

No significant changes.


## [2.88.54] - 2026-06-06

No significant changes.


## [2.88.53] - 2026-06-05

### Fixed

- - Fixed Carer Support Payment and Scottish Carer Supplement 2026 parameter dates.


## [2.88.52] - 2026-06-05

No significant changes.


## [2.88.51] - 2026-06-05

No significant changes.


## [2.88.50] - 2026-06-05

No significant changes.


## [2.88.49] - 2026-06-05

No significant changes.


## [2.88.48] - 2026-06-05

No significant changes.


## [2.88.47] - 2026-06-05

No significant changes.


## [2.88.46] - 2026-06-05

No significant changes.


## [2.88.45] - 2026-06-05

No significant changes.


## [2.88.44] - 2026-06-05

No significant changes.


## [2.88.43] - 2026-06-04

No significant changes.


## [2.88.42] - 2026-06-04

No significant changes.


## [2.88.41] - 2026-06-04

### Fixed

- Fix property_purchased default from True to False so households are not charged stamp duty on their entire property wealth unless they explicitly purchased this year. The True default charged every household in population datasets full SDLT/LBTT/LTT on its home value, inflating the first income decile's effective tax rate to 251% and breaking the data pipeline.


## [2.88.40] - 2026-06-02

No significant changes.


## [2.88.39] - 2026-06-01

No significant changes.


## [2.88.38] - 2026-06-01

No significant changes.


## [2.88.37] - 2026-06-01

No significant changes.


## [2.88.36] - 2026-06-01

No significant changes.


## [2.88.35] - 2026-06-01

No significant changes.


## [2.88.34] - 2026-06-01

No significant changes.


## [2.88.33] - 2026-06-01

No significant changes.


## [2.88.32] - 2026-06-01

No significant changes.


## [2.88.31] - 2026-06-01

No significant changes.


## [2.88.30] - 2026-06-01

No significant changes.


## [2.88.29] - 2026-06-01

No significant changes.


## [2.88.28] - 2026-06-01

No significant changes.


## [2.88.27] - 2026-06-01

No significant changes.


## [2.88.26] - 2026-06-01

No significant changes.


## [2.88.25] - 2026-06-01

No significant changes.


## [2.88.24] - 2026-06-01

No significant changes.


## [2.88.23] - 2026-05-23

No significant changes.


## [2.88.22] - 2026-05-23

No significant changes.


## [2.88.21] - 2026-05-23

No significant changes.


## [2.88.20] - 2026-05-20

No significant changes.


## [2.88.19] - 2026-05-20

No significant changes.


## [2.88.18] - 2026-05-17

### Changed

- Remove redundant uprating metadata and class-level aggregation metadata from variables that already define their computation explicitly.


## [2.88.17] - 2026-05-17

### Changed

- Make the CPS expanded Marriage Allowance reform use the explicit `would_claim_marriage_allowance` input instead of formula-time randomness.


## [2.88.16] - 2026-05-15

No significant changes.


## [2.88.15] - 2026-05-11

### Fixed

- - Include `council_tax_benefit` in `household_benefits`, `gov_spending`, `hbai_household_net_income`, and `pre_budget_change_household_benefits`. Previously CTR was absent from these aggregates, so abolishing council tax via `gov.contrib.abolish_council_tax` refunded the gross billed amount to households (and removed gross revenue from the government balance) rather than the net out-of-pocket amount, overstating household savings by about £4 billion in aggregate.


## [2.88.14] - 2026-05-09

No significant changes.


## [2.88.13] - 2026-05-05

### Changed

- Added runtime metadata with installed policyengine-core identity for bundle validation.


## [2.88.12] - 2026-05-02

No significant changes.


## [2.88.11] - 2026-05-01

No significant changes.


## [2.88.10] - 2026-04-29

No significant changes.


## [2.88.9] - 2026-04-20

No significant changes.


## [2.88.8] - 2026-04-20

### Fixed

- - Fix `gov.dwp.tax_credits.min_benefit` parameter unit from `currency-USD` to `currency-GBP` — the parameter is a UK statutory threshold in pounds.
  - Correct `benunit_weekly_hours` label from "Average weekly hours worked by adults in the benefit unit" to "Total weekly hours worked by adults in the benefit unit" — the formula is `adds = ["weekly_hours"]`, which sums rather than averages.


## [2.88.7] - 2026-04-20

No significant changes.


## [2.88.6] - 2026-04-19

### Fixed

- Replace `new_state_pension`'s flat-max payout with a `min(reported, max) / max * period_max` formula mirroring `basic_state_pension`, and extend `additional_state_pension` to NEW-type retirees so any pre-2016 SERPS/S2P Protected Payment flows through as an add-on instead of being silently dropped. Partial-NI-record retirees now receive their actual pro-rated rate rather than the full flat max. Closes part of the ~£12 bn residual state-pension gap vs the OBR target tracked in #1632.


## [2.88.5] - 2026-04-18

### Fixed

- Zero out Income Support and income-based Jobseeker's Allowance after DWP managed migration completed on 31 March 2026. New parameters `gov.dwp.income_support.active` and `gov.dwp.JSA.income.active` flip to `false` from 2026-04-01, matching the Tax Credits treatment. Contribution-based JSA remains active.


## [2.88.4] - 2026-04-18

### Fixed

- Bump `policyengine-core` minimum to `>=3.25.0` to pick up the cache-invalidation and `set_input` preservation fixes (PolicyEngine/policyengine-core#475). The 3.24.0–3.24.3 cascade left UK model tests returning zero for income_tax, UC, and other formula-driven variables when a reform is applied during simulation construction; 3.25.0 includes the regression fix.


## [2.88.3] - 2026-04-17

### Fixed

- Migrate versioning workflow to GitHub App token (POLICYENGINE_GITHUB PAT expired).


## [2.88.2] - 2026-04-17

No significant changes.


## [2.88.1] - 2026-04-17

### Changed

- - Update `.github/CONTRIBUTING.md` to document the towncrier `changelog.d/` workflow. The old `changelog_entry.yaml` + `make changelog` flow was deprecated some time ago; the CONTRIBUTING guide still instructed new contributors to use it, causing CI round-trips on PRs that created a `changelog_entry.yaml` no fragment step was looking for.


## [2.88.0] - 2026-04-17

### Added

- Support Python 3.9 and 3.10 (in addition to 3.11–3.14). On Python 3.9/3.10, pip resolves `policyengine-core` to a version that has been relaxed to support older Python (3.24.0+); on 3.11+ behavior is unchanged.


## [2.87.1] - 2026-04-17

### Fixed

- - Fix `state_pension_type` incorrectly classifying every pensioner as receiving the pre-2016 basic State Pension. The formula used `values_list[0]` to find when the New State Pension activated, but policyengine-core auto-extrapolates the parameter into the far future, so `[0]` was returning a 2040s entry instead of the 2016 activation date. Walks the list oldest-first to find the real activation instant, so post-2016 retirees are now correctly classified as `NEW`. Raises the modelled 2025 state pension aggregate from about £116bn to about £127bn.
- - Fix Working Tax Credit and Child Tax Credit continuing to pay out from the 2025-26 tax year onward. Working Tax Credit and Child Tax Credit ended on 5 April 2025 (HMRC/DWP). Adds a `gov.dwp.tax_credits.active` parameter that flips to `false` on 2025-04-06 and gates `tax_credits` on it. Removes about £1.9bn of phantom Tax Credit spending per year from 2025-26 onward while preserving the legitimate 2024-25 baseline.


## [2.87.0] - 2026-04-17

### Added

- - Add a microsimulation smoke test suite that runs against the unpinned latest enhanced FRS dataset and asserts plausibility bounds for UK population, UC aggregate, `is_parent` population, core benefit totals, and extended childcare eligibility. Catches silent model/data skew at the point the dataset is republished, not after a release.


## [2.86.13] - 2026-04-17

No significant changes.


## [2.86.12] - 2026-04-15

No significant changes.


## [2.86.11] - 2026-04-15

No significant changes.


## [2.86.10] - 2026-04-15

No significant changes.


## [2.86.9] - 2026-04-15

No significant changes.


## [2.86.8] - 2026-04-15

No significant changes.


## [2.86.7] - 2026-04-15

No significant changes.


## [2.86.6] - 2026-04-15

No significant changes.


## [2.86.5] - 2026-04-15

No significant changes.


## [2.86.4] - 2026-04-15

No significant changes.


## [2.86.3] - 2026-04-15

No significant changes.


## [2.86.2] - 2026-04-15

No significant changes.


## [2.86.1] - 2026-04-15

No significant changes.


## [2.86.0] - 2026-04-15

### Added

- Add a first-pass Disabled Students' Allowance model for England higher-education students.


## [2.85.0] - 2026-04-15

### Added

- Add a first-pass Travel Grant model.


## [2.84.0] - 2026-04-15

### Added

- Add a first-pass Adult Dependants' Grant model.
- Add a first-pass Parents' Learning Allowance model.


## [2.83.0] - 2026-04-14

### Added

- Add a first-pass 16 to 19 Bursary Fund model for vulnerable groups.


## [2.82.0] - 2026-04-14

### Added

- - Add a first-pass Childcare Grant model for England full-time undergraduates.


## [2.81.0] - 2026-04-14

### Added

- - Add an approximate England full-time maintenance loan model, with explicit override inputs for living arrangement and assessed household income.

### Fixed

- Fix maintenance loan proxy logic to require explicit higher-education evidence and improve sponsor-income assessment.


## [2.80.0] - 2026-04-13

### Added

- - Add an approximate England full-time maintenance loan model, with explicit override inputs for living arrangement and assessed household income.


## [2.79.3] - 2026-04-13

### Fixed

- Use modelled student loan repayments in aggregates and cap them by outstanding balance when available.


## [2.79.2] - 2026-04-12

### Fixed

- Fixed `corporate_land_value` to allocate aggregate corporate land using the current weighted distribution of `corporate_wealth`, and refreshed the aggregate land parameters to the 2024 ONS land totals used by `policyengine-uk-data`.


## [2.79.1] - 2026-04-12

### Changed

- Expose build metadata helpers for UK data artifacts, including a stable data-build fingerprint and build provenance metadata.


## [2.79.0] - 2026-04-12

### Added

- Add named economic-assumption parameters for the local-authority ONS income target uprating factors used by `policyengine-uk-data`.

### Fixed

- Corrected Universal Credit rebalancing so existing health-element claimants keep their combined standard allowance and health element award CPI-protected.


## [2.78.0] - 2026-04-07

### Added

- Added the England-only High Value Council Tax Surcharge from April 2028, including its 2026-price valuation bands and CPI uprating from 2029-30 onward.


## [2.77.5] - 2026-04-07

### Fixed

- Prevent labor supply response formulas and progression dynamics from
  flipping sign when baseline employment income is negative.


## [2.77.4] - 2026-04-07

### Fixed

- Add regression coverage to keep income decile outputs in `-1` or `1..10`.


## [2.77.3] - 2026-04-07

### Fixed

- Fixed `gov.contrib.cec.state_pension_increase` so state pension reforms affect microsimulation outputs and budget impacts.


## [2.77.2] - 2026-04-07

### Fixed

- Documented how to request access to restricted UK datasets before setting `HUGGING_FACE_TOKEN`.


## [2.77.1] - 2026-04-07

### Fixed

- Tax-Free Childcare now requires childcare expenses to be paid to a qualifying provider when that input is supplied.


## [2.77.0] - 2026-04-07

### Added

- Added an `abolish_benefit_cap` scenario for benefit-cap removal analysis.


## [2.76.0] - 2026-04-07

### Added

- Added an OBR detailed forecast table importer script for updating economic forecast values in `yoy_growth.yaml`.


## [2.75.4] - 2026-04-05

### Fixed

- - Ensure `uprate_rent` passes a NumPy array into vectorial parameter lookup for regional private rent growth.


## [2.75.3] - 2026-03-26

### Changed

- Replace flat national land intensity ratio (0.673) with region-specific ratios from MHCLG 2023 land value estimates, so household_land_value reflects the much higher land share in London (0.85) vs the North East (0.42).


## [2.75.2] - 2026-03-17

### Changed

- Replaced personal PAT with `GITHUB_TOKEN` in versioning workflow. Publish now runs as a sequential job instead of requiring a re-triggered workflow, removing the dependency on a personal access token for same-repo operations.

### Fixed

- Fixed `hbai_household_net_income` to respect `abolish_council_tax` parameter and include LVT in subtracts, so that poverty statistics correctly respond to council tax abolition and land value tax reforms.
- Fixed invalid `secrets` reference in versioning workflow step condition that prevented the workflow from running.


## [2.75.1] - 2026-03-10

### Changed

- Added `copy` parameter to `apply_uprating` (default `True`); `extend_single_year_dataset` now passes `copy=False` to skip the redundant deep copy of the multi-year dataset since each year is already copied individually.


## [2.75.0] - 2026-03-08

### Added

- Add separate `electricity_consumption` and `gas_consumption` input variables, surfacing the NEED 2023-calibrated imputations from policyengine-uk-data 1.41.0.
- Added ruff check linting configuration with E and F rules to catch common Python errors.

### Changed

- Replace modelled_policies.yaml with structured programs.yaml containing rich metadata for all 37 modelled programs.
- Migrated from changelog_entry.yaml to towncrier fragments to eliminate merge conflicts.
- Switch from black to ruff format.
- Update OBR economic forecasts to March 2026 EFO.
- Update remaining OBR economic forecasts to March 2026 EFO detailed tables (CPIH, rent, mortgage interest, council tax, non-labour income, mixed income, household interest income, CPI AHC).
- Add Python 3.14 classifier and remove upper bound on requires-python.

### Fixed

- Fix verified_years in programs.yaml based on parameter and test audit.


# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), 
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.74.0] - 2026-02-23 13:44:25

### Fixed

- Include employer pension contributions and salary sacrifice in the Annual Allowance tax charge calculation, per Finance Act 2004 s.233.

## [2.73.2] - 2026-02-23 13:07:05

### Fixed

- Enum columns now decode to string labels when accessing .person/.benunit/.household on datasets loaded via non-URL paths (e.g. UKSingleYearDataset or UKMultiYearDataset passed directly)

## [2.73.1] - 2026-02-19 17:57:15

### Fixed

- Skip student loan uprating if column doesn't exist yet during dataset creation.

## [2.73.0] - 2026-02-19 17:30:26

### Added

- {'Student loan plan uprating in economic assumptions': 're-labels Plan 1/2/5 each year based on cohort start year, writes off loans after 29 years, and samples new Plan 5 entrants for England using empirical age/income take-up probabilities.'}

## [2.72.4] - 2026-02-18 10:18:43

### Changed

- Vectorised BRMA LHA rate lookup for ~3s speedup on calculate calls.

## [2.72.3] - 2026-01-25 14:13:02

### Changed

- Bumped policyengine-core minimum version to 3.23.5 for pandas 3.0 compatibility

## [2.72.2] - 2026-01-21 11:55:12

### Fixed

- Scottish top rate (48%) threshold corrected from 125,140 to 112,570 (above personal allowance). The threshold was incorrectly stored as the total income value instead of the amount above PA, causing the top rate to effectively start at 137,710 instead of 125,140.

## [2.72.1] - 2026-01-20 12:44:50

### Fixed

- Add 2026-27 Scottish income tax threshold freeze to baseline (higher, advanced, and top rates) per Scottish Budget 2025-26.

## [2.72.0] - 2026-01-20 12:32:14

### Added

- Scottish Child Payment rates from 2026-27 to 2030-31 per Scottish Fiscal Commission forecasts.
- Scottish Child Payment baby boost under-1 total from 2027-28 to 2030-31 per SFC forecasts.
- CPI uprating for SCP parameters for projections beyond 2030-31.

## [2.71.1] - 2026-01-17 18:54:27

### Fixed

- Reverted premature SCP 2026-27 rate increase (not yet law).
- Refactored SCP baby bonus reform to use £40/week total as the policy parameter instead of a fixed bonus amount.

## [2.71.0] - 2026-01-17 18:39:20

### Added

- Scottish Child Payment increased to 28.20/week for 2026-27, per Scottish Budget 2026-27.

## [2.70.7] - 2026-01-17 18:37:47

### Fixed

- Skip behavioral response tests when HUGGING_FACE_TOKEN is not available (enables Dependabot PRs to pass CI).

## [2.70.6] - 2026-01-17 18:33:41

### Fixed

- Fixed Scottish Child Payment baby bonus reform to use Person-level variable structure, matching the refactored base variable. The reform now correctly uses parameterized baby bonus rates instead of hardcoded values.
- Fixed SCP baby bonus effective date to 2027-04-01 (fiscal year 2027-28) per Scottish Budget 2026-27.

## [2.70.5] - 2026-01-17 18:05:46

### Fixed

- CI workflows now handle missing HUGGING_FACE_TOKEN gracefully, allowing Dependabot PRs to run tests without failing on empty Bearer token errors.

## [2.70.4] - 2026-01-17 17:45:51

### Changed

- Standardized all parameter labels to use sentence case, while preserving proper names (e.g., "Bank of England", "Child Benefit") and acronyms (e.g., "HMRC", "VAT", "NHS")

## [2.70.3] - 2026-01-17 17:42:23

### Fixed

- Extended childcare entitlement hours expansion date corrected from 2026-01-01 to 2025-09-01 for children aged 9 months to 2 years, implementing the September 2025 policy change that doubled free childcare from 15 to 30 hours per week for working parents.

## [2.70.2] - 2026-01-17 17:37:48

### Added

- Per-value legislative references for income tax allowances and minimum wage rates

## [2.70.1] - 2026-01-17 17:17:54

### Fixed

- CI now runs on dependency updates (pyproject.toml, uv.lock changes)
- Fixed Scottish Child Payment test format to use array notation for person-level output

## [2.70.0] - 2026-01-17 04:45:58

### Changed

- Remove randomness from country package by moving stochastic variable generation to data package. Variables now read pre-computed values from datasets for deterministic, reproducible calculations.

## [2.69.0] - 2026-01-15 15:17:19

### Added

- Scottish Child Payment baby bonus reform.

## [2.68.1] - 2026-01-13 17:13:11

### Fixed

- Dataset uprating bug where region values weren't converted to strings for rent indexing
- Salary sacrifice default behavior to be static (0) instead of fully optimized (1.0)

## [2.68.0] - 2026-01-13 15:46:23

### Added

- 2025-26 Scottish income tax rates.

## [2.67.0] - 2026-01-13 14:23:42

### Added

- Scottish Child Payment - a benefit provided by Social Security Scotland for eligible children under 16 in low-income families receiving qualifying benefits (UC, tax credits, etc.).

## [2.66.0] - 2026-01-12 16:12:34

### Fixed

- LHA freeze parameter.

## [2.65.9] - 2025-12-09 16:16:37

### Fixed

- Refactor variables with redundant adds/subtracts and formula definitions to prevent sync issues

## [2.65.8] - 2025-12-09 10:09:16

### Added

- Legislative references for marriage allowance take-up rate (Income Tax Act 2007 s. 55B)
- Legislative references for married couple's allowance deduction rate (Income Tax Act 2007 s. 46)
- Legislative references for income tax additions and subtractions (Income Tax Act 2007 s. 23)
- Labels for 11 HMRC income tax parameters including annual allowance, personal savings allowance, and savings starter rate parameters

### Changed

- All HMRC income tax parameters now have proper labels and legislative references

## [2.65.7] - 2025-12-09 09:47:39

### Added

- Add savings, net_financial_wealth, gross_financial_wealth, and shareholding to total_wealth calculation

## [2.65.6] - 2025-12-09 08:44:22

### Fixed

- Fixed employer_ni_fixed_employer_cost_change variable returning impacts in baseline scenarios by correcting baseline parameter access.

## [2.65.5] - 2025-12-08 22:13:29

### Fixed

- Correct 2025-26 benefit cap rates (were incorrectly showing uprated values; benefit cap has been frozen since 2023)
- Update UC parameter legislation references to point to exact regulation sections on legislation.gov.uk
- Add missing 2025-26 Universal Credit non-dependent deduction amount (GBP 93.02)

## [2.65.4] - 2025-12-08 21:37:03

### Fixed

- Basic state pension calculation.

## [2.65.3] - 2025-12-08 10:54:42

### Added

- Salary sacrifice pension cap reform (GBP 2,000 cap from April 2029) with broad-base employer response modeling.

## [2.65.2] - 2025-12-05 16:29:26

### Fixed

- Fix fuel duty rates to use OBR November 2025 RPI forecasts.

## [2.65.1] - 2025-12-04 14:45:58

### Changed

- Bump policyengine-core to 3.23.0 (adds strict enum validation).

## [2.65.0] - 2025-12-03 16:17:09

### Fixed

- Extend fiscal year parameter conversion to cover 2015-2040, fixing issues where policies changing on April 6 (UK fiscal year start) were not reflected in simulations for years 2026+.

## [2.64.1] - 2025-12-03 12:45:46

### Fixed

- Print statement.

## [2.64.0] - 2025-12-03 11:59:49

### Added

- Two child limit repeal from April 2026 (Autumn Budget 2025) - sets UC and Tax Credits child element limit to infinity
- Salary sacrifice pension cap of �2,000 from April 2029 (Autumn Budget 2025)
- Move inflation adjustment AHC back to BHC inflation.

## [2.63.0] - 2025-12-02 16:24:40

### Added

- Added gift_aid_grossed_up variable that computes Gift Aid grossed up by basic rate per ITA 2007 s.58.
- Added comprehensive Gift Aid tests covering basic rate relief, higher rate relief, and PA taper interaction.

### Changed

- Added legislation references (legislation.gov.uk) to gift_aid and personal_allowance variables.

### Fixed

- Fixed Personal Allowance taper calculation to deduct grossed-up Gift Aid from ANI per ITA 2007 s.58. Previously, Gift Aid donations did not reduce ANI for PA taper purposes, causing high earners (GBP 100k-125k) to receive less tax relief than legally entitled.

## [2.62.1] - 2025-12-02 14:16:53

### Added

- Add upper interest threshold freeze for Plan 2 student loans (Budget 2025)

## [2.62.0] - 2025-12-02 09:19:36

### Added

- Add owns vehicle variable

## [2.61.4] - 2025-12-01 11:11:26

### Changed

- Vectorised BRMA LHA rate lookup for ~3s speedup on calculate calls.

## [2.61.3] - 2025-12-01 03:34:34

### Added

- Add 2026 Plan 2 student loan interest rate thresholds (lower £29,385, upper £52,885) and freeze lower threshold 2027-2029 per Budget 2025

## [2.61.2] - 2025-11-28 14:58:06

### Fixed

- Fix fuel duty rates to use calendar year averages instead of incorrectly selecting first rate of each year in reform calculations. Updates 2026-2029 rates to weighted averages (53.45p, 59.02p, 61.11p, 62.90p) with detailed documentation of actual source values and calculation methodology.

## [2.61.1] - 2025-11-28 13:48:04

### Fixed

- Update HH net income calculation.

## [2.61.0] - 2025-11-28 11:59:37

### Added

- Add student loan repayment modelling with parameters for Plan 1, 2, 4, 5 and postgraduate loans, including thresholds and repayment rates.

## [2.60.0] - 2025-11-27 16:24:25

### Added

- November 2025 Autumn Budget parameter updates. Extends income tax threshold freeze (personal allowance GBP 12,570, higher rate GBP 50,270, additional rate GBP 125,140) and NICs secondary threshold freeze (GBP 96/week) to April 2031. Updates fuel duty schedule with freeze until September 2026, staggered 5p cut reversal, and RPI uprating from April 2027.

## [2.59.0] - 2025-11-27 09:29:34

### Added

- Implement November 2025 Autumn Budget income source tax rate increases. Dividends +2pp basic/higher from April 2026, savings +2pp from April 2027, property +2pp from April 2027.

## [2.58.0] - 2025-11-26 19:23:28

### Changed

- Update economic projections to OBR November 2025 Economic and Fiscal Outlook forecasts (CPI, RPI, CPIH, average earnings, house prices, rents, mortgage interest)

## [2.57.1] - 2025-11-26 18:40:43

### Fixed

- Correct OBR March 2025 economic projections to match detailed forecast tables

## [2.57.0] - 2025-11-21 14:59:20

### Changed

- Salary sacrifice pension contributions above the cap are now redirected to employee pension contributions (which receive income tax relief but pay NI) instead of returning only to regular employment income. This better reflects the behavioral assumption that individuals prioritize retirement savings.

## [2.56.1] - 2025-11-20 14:51:58

### Changed

- Updated microsimulation test expected values to reflect salary sacrifice calculation improvements.

### Fixed

- Salary sacrifice returned to income now cannot be negative.
- Adjusted salary sacrifice pension contributions now cannot go below zero.

## [2.56.0] - 2025-11-20 12:24:29

### Added

- Salary sacrifice pension cap policy modeling (2,000 GBP cap on NI-exempt contributions)

## [2.55.3] - 2025-10-22 10:03:42

### Added

- Scenario now supports `applied_before_data_load` flag to control when parameter changes and simulation modifiers are applied relative to data loading.

## [2.55.2] - 2025-10-21 12:08:26

### Fixed

- Bug fix for decomp analysis.

## [2.55.1] - 2025-10-20 12:51:40

### Fixed

- Bug fix in state pension scripts.

## [2.55.0] - 2025-10-20 12:43:40

### Fixed

- Bug in state pension formulae causing issues when using datasets with year != 2023.

## [2.54.2] - 2025-10-17 15:01:31

### Fixed

- Fix bug where changes to economic assumption parameters would not change uprating behaviour.

## [2.54.1] - 2025-10-15 12:18:22

### Fixed

- Fixed randomness between runs caused by UC reform.

## [2.54.0] - 2025-09-30 14:40:31

### Added

- Dataset filter function to extract single households for analysis.

### Changed

- Default target variable for labour supply calculations to HBAI household net income.
- Default adult count for labour supply calculations to 2.

### Fixed

- Labour supply response calculation issues by removing inappropriate clipping of marginal rates.
- Potential bug in labour supply response variable initialization order.

## [2.53.1] - 2025-09-29 12:26:51

### Fixed

- Temporarily disabled OBR participation responses.

## [2.53.0] - 2025-09-25 09:22:41

### Fixed

- Bugs in the benefit cap exemption list.

## [2.52.1] - 2025-09-24 15:33:18

### Fixed

- Updated carbon emissions data to latest available figures

## [2.52.0] - 2025-09-24 12:24:39

### Fixed

- Bugs in the benefit cap exemption list.

## [2.51.0] - 2025-09-10 09:28:56

### Fixed

- Update reduced vat expenditure share from OBR

## [2.50.0] - 2025-09-03 09:15:47

### Fixed

- Add real_hbai_household_net_income_ahc variable for convenience.

## [2.49.5] - 2025-09-02 13:00:40

### Fixed

- Removed bug-causing high income tax change variable.

## [2.49.4] - 2025-09-01 13:02:52

### Fixed

- Fix behavioral response calculations returning zero FTE impacts due to simulation state corruption
- Fix NaN values in wage relative change calculations during labor supply responses
- Fix income effect calculations by properly handling household_net_income timing

## [2.49.3] - 2025-09-01 09:09:46

### Fixed

- Bug causing some households to claim both CTC and UC.

## [2.49.2] - 2025-08-29 13:54:13

### Fixed

- Fix bug in capital/consumer incidence.

## [2.49.1] - 2025-08-29 10:32:06

### Fixed

- Re-enabled employer NI dynamics.

## [2.49.0] - 2025-08-28 13:08:00

### Fixed

- Baseline simulation created before simulation modifier is applied.

## [2.48.0] - 2025-08-27 20:32:42

### Fixed

- Fuel duty is 52.95p per litre until 2026 where the temporary 5p cut is reversed, and then risen with RPI

## [2.47.4] - 2025-08-14 16:30:16

### Fixed

- Issue causing capital gains elasticities to not take effect.

## [2.47.3] - 2025-08-13 08:14:33

### Fixed

- Scenario class now supports all Reform object types and maintains backwards compatibility.

## [2.47.2] - 2025-08-12 14:17:09

### Fixed

- Moved `Scenario` in top-level import.

## [2.47.1] - 2025-08-12 09:48:46

### Fixed

- Bug in multi year datasets.

## [2.47.0] - 2025-08-12 09:29:55

### Fixed

- Dropped support for <3.13.

## [2.46.3] - 2025-08-09 09:01:58

### Fixed

- Minor bug in comparison function.

## [2.46.2] - 2025-08-08 15:09:27

### Changed

- Updated script to open automated API update PRs

## [2.46.1] - 2025-08-08 11:42:38

### Fixed

- Forecast window extended to 2030-31.

## [2.46.0] - 2025-08-08 11:34:55

### Changed

- Long-term OBR economic growfactors for 2030-10 and onwards.

## [2.45.5] - 2025-08-08 10:46:25

### Added

- Utility function for comparing simulations added to `policyengine_uk.utils.compare`.

## [2.45.4] - 2025-08-04 14:23:45

### Changed

- Dropped direct jupyter book dependency.

## [2.45.3] - 2025-08-04 12:54:43

### Fixed

- Moved rent uprating to warning from error if before 2022.

## [2.45.2] - 2025-08-01 09:00:11

### Fixed

- Bug in NI rates.

## [2.45.1] - 2025-07-31 13:39:16

### Fixed

- Bug caused by not resetting parameter caches.

## [2.45.0] - 2025-07-30 14:17:20

### Added

- Docs upgraded to jupyter book 2.
- Model baseline page added.
- Capital gains tax baseline updated.

## [2.44.1] - 2025-07-29 15:40:04

### Changed

- HBAI benefits included at top level.

## [2.44.0] - 2025-07-29 14:15:32

### Added

- UC rebalancing reforms.

## [2.43.5] - 2025-07-28 22:20:17

### Fixed

- Minor missing variable attributes.

## [2.43.4] - 2025-07-28 12:35:29

### Fixed

- WFP reforms active.
- Growthfactors extended to 2040.

## [2.43.3] - 2025-07-28 10:01:47

### Changed

- Separated out system.py to avoid bloat.

## [2.43.2] - 2025-07-26 20:54:03

### Added

- Add pydantic dependency to fix missing import in scenario utilities

## [2.43.1] - 2025-07-26 14:10:57

### Changed

- Add Python 3.13 support and update CI workflows
- Updated policyengine-core dependency to >=3.19.0 for Python 3.13 support
- Updated GitHub Actions to latest versions (checkout@v4, setup-python@v5) for Python 3.13 compatibility
- Set all workflows to use Python 3.13

## [2.43.0] - 2025-07-26 11:31:02

### Added

- Scenario class for reforms.
- Documentation of Scenario and Simulation.
- Standardisation of uprating behaviour.

## [2.42.0] - 2025-07-25 08:57:23

### Changed

- Add after housing costs deflator

## [2.41.4] - 2025-07-24 14:41:02

### Fixed

- Parameterize age 35 threshold in LHA shared accommodation rules

## [2.41.3] - 2025-07-24 13:53:51

### Fixed

- change LHA param name

## [2.41.2] - 2025-07-24 10:30:43

### Fixed

- debug LHA lowercase

## [2.41.1] - 2025-07-22 20:55:35

### Changed

- Update microdf_python dependency to >=1.0.0.

## [2.41.0] - 2025-07-22 19:49:35

### Changed

- Standardize decimals in parameters.

## [2.40.2] - 2025-07-22 09:37:07

### Fixed

- Bug in uprating.

## [2.40.1] - 2025-07-21 15:37:49

### Fixed

- Bug in handling downloads of UKMultiYearDataset from HuggingFace.

## [2.40.0] - 2025-07-21 13:23:31

### Added

- UKMultiYearDataset class to handle multiple fiscal years.
- Uprating of datasets using the `uprate` method.

## [2.39.3] - 2025-07-17 12:45:26

### Fixed

- NI domestic rates taken as reported.

## [2.39.2] - 2025-07-17 10:41:08

### Fixed

- Use outturn data for council tax growth in England, Scotland, and Wales for 2023-2025.

## [2.39.1] - 2025-07-16 11:08:29

### Fixed

- Improved water bills projections.

## [2.39.0] - 2025-07-15 11:58:59

### Added

- Codecov coverage.
- Expanded .gitignore.

## [2.38.2] - 2025-07-15 08:50:48

### Fixed

- Temporarily suspended employer_ni_fixed_cost_change as it returns impacts in the baseline.

## [2.38.1] - 2025-07-14 15:03:33

### Fixed

- Lag CPI correctly for benefit uprating.

## [2.38.0] - 2025-07-14 14:10:31

### Fixed

- Uprating for rent split by private and social rented sectors.

## [2.37.0] - 2025-07-14 10:36:08

### Added

- Water bills projections.

## [2.36.1] - 2025-07-13 19:47:46

### Fixed

- Bug in loading entity tables.

## [2.36.0] - 2025-07-13 13:11:45

### Added

- Documentation on growth factors.
- Cleaned up non-standard uprating factors for wealth variables.
- Added triple lock uprating detail and reform switches.
- Added ability to download entity datasets from HuggingFace.

## [2.35.1] - 2025-07-11 14:15:07

### Fixed

- Private pension income index set to RPI<=5%

## [2.35.0] - 2025-07-11 13:43:26

### Changed

- Earnings uprated with OBR average earnings rather than per-capita employment income.

## [2.34.5] - 2025-07-10 16:14:53

### Fixed

- HBAI documentation updated to include Healthy Start vouchers and external child payments.

## [2.34.4] - 2025-07-10 16:12:40

### Added

- Missing HBAI variables.

## [2.34.3] - 2025-07-10 15:42:46

### Fixed

- Bug in private pension income uprating.

## [2.34.2] - 2025-07-10 14:28:02

### Fixed

- Documentation improved for HBAI income concept.
- Restructured HBAI income variables to better match the official definition.

## [2.34.1] - 2025-07-10 12:10:52

### Fixed

- Triple lock uses the average earnings index from the OBR.

## [2.34.0] - 2025-07-10 10:02:17

### Fixed

- Statutory maternity, paternity, and sick pay variables now use the `gov.obr.consumer_price_index` for uprating.
- SSMG no longer is uprated by inflation.

## [2.33.0] - 2025-07-09 12:34:06

### Added

- Growth factor documentation.

## [2.32.4] - 2025-06-30 11:28:06

### Fixed

- Abolish Council Tax has no budgetary impact.

## [2.32.3] - 2025-06-17 12:37:38

### Fixed

- Update UK parameters.

## [2.32.2] - 2025-06-12 12:42:27

### Fixed

- Bug with BRMA variable name.

## [2.32.1] - 2025-06-11 13:52:32

### Added

- Add test suite for abolition parameters functionality.

## [2.32.0] - 2025-06-11 08:59:43

### Added

- Winter Fuel Allowance means-testing reform.

## [2.31.0] - 2025-06-09 15:26:19

### Added

- ONS household population data from 2001-2043.
- Council tax per household projections from OBR data.

### Changed

- Updated employer National Insurance contribution rate to 15% from April 6, 2025.

## [2.30.0] - 2025-06-09 11:32:22

### Changed

- Updated employer National Insurance contribution rate to 15% from April 6, 2025.

## [2.29.0] - 2025-06-09 09:54:52

### Added

- Council tax projection parameters from OBR data.

## [2.28.3] - 2025-06-06 16:15:25

### Changed

- Refactored all Variable files to follow single-responsibility principle with one Variable class per file.
- Split approximately 70 multi-Variable Python files into individual files, improving code organization and maintainability.

## [2.28.2] - 2025-05-28 09:03:21

### Fixed

- Bug in employer NI incidence parameters.

## [2.28.1] - 2025-05-27 10:44:15

### Fixed

- Removed duplicate parameters in Pension Credit.

## [2.28.0] - 2025-05-22 13:19:28

### Fixed

- Pension Credit income sources.

## [2.27.0] - 2025-05-22 11:22:00

### Fixed

- Pension Credit income sources.

## [2.26.1] - 2025-05-22 11:07:31

### Fixed

- Backdated parameters to 2015 for safety.

## [2.26.0] - 2025-05-22 11:02:05

### Fixed

- Implemented 2016 Savings Credit eligibility restriction in Pension Credit.

## [2.25.0] - 2025-05-21 09:46:26

### Added

- Public service spending variables.

## [2.24.2] - 2025-05-08 12:42:28

### Added

- Added variable to represent partial usage of extended childcare entitlement hours
- Updated extended childcare entitlement calculation to account for partial hours usage

## [2.24.1] - 2025-05-06 15:36:49

### Fixed

- Delete redundant weeks_per_year file from extended childcare.

## [2.24.0] - 2025-04-16 13:04:31

### Added

- Child eligible variables for childcare programs.

## [2.23.2] - 2025-04-15 14:14:21

### Fixed

- Corrected the is_parent variable to properly identify parents.
- Fixed logic in childcare programs to ensure accurate calculations.

## [2.23.1] - 2025-04-15 08:32:54

### Fixed

- Removed uk-data as a dependency from the package.

## [2.23.0] - 2025-04-07 09:00:36

### Added

- Rename 'study childcare entitlement' to 'care to learn'

## [2.22.8] - 2025-04-03 11:26:35

### Fixed

- Bug in UC child limit calculation.

## [2.22.7] - 2025-04-03 11:12:35

### Fixed

- Uprating that fails on ubuntu.

## [2.22.6] - 2025-03-26 17:50:04

### Changed

- Updated with OBR forecast

## [2.22.5] - 2025-03-26 14:42:25

### Fixed

- Bug causing UK API impacts to fail.

## [2.22.4] - 2025-03-25 11:47:32

### Fixed

- Baseline microsimulations break with no reform.

## [2.22.3] - 2025-03-25 11:03:07

### Fixed

- OBR forecast parameters now affect other parameters.

## [2.22.2] - 2025-03-23 23:09:48

### Fixed

- PRs now run tests fully.

## [2.22.1] - 2025-03-19 20:33:18

### Fixed

- Bug in higher rate threshold timing.

## [2.22.0] - 2025-03-03 12:11:29

### Added

- Separate reforms to exempt parents of under [x] from the UC child limit and from CTC child limit.

## [2.21.0] - 2025-02-28 16:39:12

### Added

- Two-child limit age exemption reform for Child Tax Credit.

## [2.20.0] - 2025-02-28 15:38:29

### Added

- Two-child limit reform proposal.

## [2.19.4] - 2025-02-27 14:23:28

### Fixed

- Bug in universal childcare entitlement.

## [2.19.3] - 2025-02-25 16:13:06

### Fixed

- Capital gains LSRs bug.

## [2.19.2] - 2025-02-25 14:33:57

### Fixed

- Bug in LSRs.

## [2.19.1] - 2025-02-18 16:22:32

### Fixed

- Bug causing non-default datasets to not execute.

## [2.19.0] - 2025-02-11 11:14:35

## [2.18.0] - 2024-12-05 12:43:06

### Added

- Scottish Winter Fuel Payment equivalent.

## [2.17.0] - 2024-12-04 16:48:42

### Fixed

- Scottish baseline matched with Scottish Fiscal Commission.

## [2.16.0] - 2024-11-28 16:54:41

### Changed

- Pinned UK data to 1.9.0.

## [2.15.1] - 2024-11-05 14:05:53

### Fixed

- Bug in budget change reforms.

## [2.15.0] - 2024-10-30 17:24:57

### Added

- OBR Autumn 2024 EFO economic factors.

## [2.14.1] - 2024-10-30 14:02:58

### Fixed

- NI threshold in 2027.

## [2.14.0] - 2024-10-28 12:09:01

### Fixed

- Bugs affecting household app calculations.

## [2.13.2] - 2024-10-28 10:46:29

### Fixed

- Threshold freeze for ST extended to 2027.

## [2.13.1] - 2024-10-24 13:24:27

### Fixed

- Bug causing capital gains responses to be calculated for every reform simulation.

## [2.13.0] - 2024-10-24 11:42:25

### Fixed

- Bug causing household app crashes.
- Metadat for OBR parameters.

## [2.12.0] - 2024-10-23 14:47:21

### Added

- Capital Gains Tax elasticities.

## [2.11.0] - 2024-10-23 10:15:26

### Added

- Benefit uprating for 2025/26.

## [2.10.0] - 2024-10-22 11:24:42

### Changed

- Data bumped to 1.9.0.

## [2.9.0] - 2024-10-22 08:36:24

### Changed

- UK data updated to 1.8.0.

## [2.8.0] - 2024-10-21 13:04:20

### Fixed

- Adjusted private school attendance factor to 0.85.

## [2.7.0] - 2024-10-21 10:09:01

### Added

- Automatic allocation of post-employee-incidence employee to households (consumers/capital).

## [2.6.0] - 2024-10-19 19:58:09

### Fixed

- Bug in budget change reforms.

## [2.5.0] - 2024-10-19 09:27:21

### Changed

- UK data package bumped to 1.6.

## [2.4.0] - 2024-10-17 21:43:42

### Added

- Employee incidence percentage for employer NICs.

## [2.3.0] - 2024-10-17 10:47:06

### Changed

- UK-data bumped to 1.5.

## [2.2.0] - 2024-10-16 11:52:07

### Fixed

- Add employer NI incidence.

## [2.1.1] - 2024-09-18 11:12:23

## [2.1.0] - 2024-09-18 11:04:12

### Fixed

- Add back recursive-include.

## [2.0.0] - 2024-09-18 10:53:42

### Changed

- Dataset handling outsourced to policyengine-uk-data.

## [1.8.0] - 2024-09-16 11:41:10

### Fixed

- Missing metadata in variables.
- Inflation uprating for some parameters.
- Inconsistent variable capitalisation.

## [1.7.4] - 2024-09-16 09:32:28

### Fixed

- Ensure rent index is tracking CPI.

## [1.7.3] - 2024-09-03 22:35:35

### Changed

- Update policyengine-core.
- Apply new approach to determine if in a microsimulation.

## [1.7.2] - 2024-08-28 23:37:22

### Added

- Test suite for private_school_vat
- Test suite for attends_private_school

## [1.7.1] - 2024-08-22 20:35:09

### Added

- Mask applied to private_school_vat to prevent calculation error when household weights aren't provided

## [1.7.0] - 2024-08-15 11:36:14

### Added

- CPI category forecasts.

## [1.6.0] - 2024-08-15 11:09:56

### Fixed

- Updated inflation uprating for COICOP categories.

## [1.5.1] - 2024-08-12 22:11:31

### Changed

- Corrected spelling on SPI validation documentation entry
- Corrected argparse version

## [1.5.0] - 2024-08-08 15:33:05

### Added

- Docs page about SPI 2020/21 validation

### Fixed

- Correct Scottish income tax rates for 2020/21

## [1.4.0] - 2024-07-30 13:05:05

### Added

- Winter Fuel Payment to household benefits.

## [1.3.0] - 2024-07-29 16:47:34

### Added

- Winter Fuel Allowance.

## [1.2.0] - 2024-07-27 10:02:38

### Added

- Tax on excess pension contributions

### Fixed

- Include Scottish income tax calculation within overall UK income tax calculation
- Apply allowances to all types of income
- Prevent negative income tax output
- Update Dividend Allowance values
- Correct Starter Rate for Savings taper structure
- Prevent calculation errors due to empty extra dividend bracket with conflicting rates

## [1.1.0] - 2024-07-26 08:35:13

### Changed

- Simplified uprating indices by moving OBR parameters to gov folder.

## [1.0.0] - 2024-07-19 09:43:03

### Changed

- Fiscal years are years by default.

## [0.86.6] - 2024-07-17 16:23:18

### Fixed

- Ensure household API version script bumps UK version

## [0.86.5] - 2024-07-17 15:26:43

### Added

- References to many income tax provisions.

### Fixed

- Folder distribution and formatting for income tax-related variables.
- pays_scottish_income_tax now returns a Boolean value.

## [0.86.4] - 2024-07-15 12:12:25

### Changed

- Refactor the Housing Benefit parameter, variable and test files.

## [0.86.3] - 2024-07-11 14:58:53

### Changed

- Refactor the Universal Credit parameter, variable and test files.

## [0.86.2] - 2024-07-10 20:08:36

### Added

- Auto-updating of the household API when this package is updated

## [0.86.1] - 2024-07-10 18:58:10

### Added

- Tests to income-related variables

## [0.86.0] - 2024-07-10 18:29:49

### Added

- 2022-23 FRS.

## [0.85.0] - 2024-06-28 19:59:31

### Added

- High-income budget switch.

## [0.84.0] - 2024-06-28 16:35:47

### Added

- Non-dom status switch.

## [0.83.2] - 2024-06-28 00:49:27

### Added

- Private school VAT calculation

## [0.83.1] - 2024-06-17 16:09:43

### Changed

- Uprated PIP, DLA, and Accessibility Account
- Re-enabled PIP and DLA within webapp
- Corrected mistakes in PIP

## [0.83.0] - 2024-06-11 15:49:29

### Fixed

- Property sale rates at 4.5%.

## [0.82.0] - 2024-06-11 07:51:23

### Added

- Budgetary change distributional impact parameters.

## [0.81.0] - 2024-06-10 12:42:45

### Added

- Conservative manifesto policy to move CB HITC to household based.

## [0.80.0] - 2024-06-07 08:22:24

### Added

- Recent reforms to Income Tax and NI.

## [0.79.0] - 2024-05-28 11:46:47

### Added

- Improvements to State Pension handling.
- Basic/additional State Pension splitting.

## [0.78.0] - 2024-05-27 22:27:48

### Added

- Pensioner personal allowance

## [0.77.0] - 2024-05-23 17:20:21

### Added

- Abolition switch for State Pension payments.
- Freeze switch for Pension Credit payments.

### Fixed

- New benefit claimants are now accounted for in reforms.

## [0.76.0] - 2024-05-02 11:47:45

### Added

- U.S. progress on labour supply responses.

## [0.75.0] - 2024-05-01 16:32:07

### Added

- State Pension Age reforms.

## [0.74.1] - 2024-04-30 18:10:23

### Fixed

- Update BRMAs.

## [0.74.0] - 2024-04-30 17:53:26

### Fixed

- Capital gains tax improvements.

## [0.73.1] - 2024-04-16 13:18:46

### Fixed

- Bug causing frs_2021 simulations to error.
- Unnecessary system initialisation code.

## [0.73.0] - 2024-04-12 17:36:36

### Changed

- OBR forecast update.

## [0.72.0] - 2024-03-07 16:04:57

### Added

- add Income Tax Integration Test

## [0.71.0] - 2024-03-05 17:37:39

### Added

- Fuel duty revenue projections

## [0.70.0] - 2024-03-05 11:48:27

### Fixed

- Carbon tax intensities for 2024.
- UK NI rate for 2024.

## [0.69.1] - 2024-03-04 18:45:44

### Changed

- Lowered rates for Class 1 and Class 4 NICs, pursuant to the Autumn Statement 2023
- Set Class 2 NIC rate to 0%, pursuant to the Autumn Statement 2023

## [0.69.0] - 2024-02-19 22:26:55

### Added

- Docker image deployment for streamlit documentation.

## [0.68.0] - 2024-02-19 22:00:58

### Added

- Initial version of capital gains imputations and logic.

## [0.67.0] - 2024-02-17 21:35:30

### Added

- Household wealth decile.

### Changed

- Assign decile of -1 to households with negative income.

## [0.66.0] - 2024-02-01 16:02:50

### Added

- Add Income Tax test.

## [0.65.0] - 2024-01-28 17:39:54

### Changed

- Calibration routine to include benefit cap statistics.

### Fixed

- Benefit cap UC bug.

## [0.64.0] - 2024-01-04 16:18:59

### Added

- Update PIP documentation

## [0.63.2] - 2024-01-04 16:08:24

### Added

- Added tests for fuel duty.

## [0.63.1] - 2023-12-17 10:18:46

### Fixed

- Bump policyengine-core to capture simulation randomness bug fixes.

## [0.63.0] - 2023-12-15 14:54:47

### Changed

- Validated and standardised National Insurance variables.

## [0.62.2] - 2023-12-15 14:32:51

### Added

- Missing uprating parameters for 2018.

## [0.62.1] - 2023-12-14 16:07:36

### Added

- Test cases for TV Licence.

## [0.62.0] - 2023-12-05 12:45:18

### Added

- Enhanced FRS version for December 2023.

## [0.61.3] - 2023-11-26 14:29:46

### Fixed

- Added missing label for benefit uprating.

## [0.61.2] - 2023-11-24 10:49:06

### Fixed

- Added missing label for benefit uprating.

## [0.61.1] - 2023-11-23 18:03:37

## [0.61.0] - 2023-11-23 16:22:19

### Added

- Update National Insurance documentation
- Update Income Tax documentation

## [0.60.0] - 2023-11-22 15:17:21

### Added

- HM Treasury baseline for CPI uprating benefits.

## [0.59.0] - 2023-11-22 12:04:13

### Added

- Switch for benefit uprating.

## [0.58.2] - 2023-11-16 16:32:22

### Added

- Documentation for Land and Buildings Transaction Tax.
- Documentation for Land Transaction Tax.

### Fixed

- Updated LBTT rate increase for non-primary residences.
- Fixed SDLT description.

## [0.58.1] - 2023-10-27 20:42:43

### Fixed

- Bug causing child minimum basic income ages to function incorrectly when the adult UBI is nonzero.

## [0.58.0] - 2023-10-19 15:46:33

### Added

- Pension Credit documentation page.

## [0.57.0] - 2023-10-17 14:55:07

### Added

- Child minimum age for basic income.

## [0.56.4] - 2023-10-12 15:11:13

### Added

- Documentation for Stamp Duty Land Tax.

## [0.56.3] - 2023-10-09 19:01:07

## [0.56.2] - 2023-09-14 16:06:31

### Fixed

- Small issues on the NI page.

## [0.56.1] - 2023-09-14 15:35:12

### Added

- Documentation for TV licence.

## [0.56.0] - 2023-09-14 15:31:01

### Added

- Update Universal Credit documentation

## [0.55.4] - 2023-09-14 15:25:24

### Fixed

- TOC entry for NI documentation.

## [0.55.3] - 2023-09-14 13:53:16

### Added

- Documentation example.

## [0.55.2] - 2023-08-24 14:59:45

### Added

- Documentation for fuel duty.

## [0.55.1] - 2023-08-12 17:36:09

### Fixed

- Temporarily remove PIP, DLA and minimum wage parameters from the app.

## [0.55.0] - 2023-08-07 16:52:20

### Added

- Updates values for universal credit from 2016 to 2023

## [0.54.0] - 2023-07-21 12:20:43

### Changed

- Calibration updated with new DWP statistics.

## [0.53.0] - 2023-07-17 17:10:23

### Fixed

- Bug affecting the two-child limit (1% of households)

## [0.52.0] - 2023-07-09 19:21:46

### Added

- Updates to calibration statistics from 2023 benefits and tax sources.

## [0.51.1] - 2023-06-20 19:19:13

### Fixed

- A bug in the income-splitting logic that caused taxable incomes to be too low.

## [0.51.0] - 2023-06-18 09:17:08

### Added

- Marriage tax-related reforms.

## [0.50.1] - 2023-05-28 02:23:58

### Fixed

- Household basic income phase-out rate unit.

## [0.50.0] - 2023-05-27 15:52:33

### Added

- Python 3.10 support.

## [0.49.1] - 2023-05-23 12:04:57

### Added

- Missing labels for parameters.

## [0.49.0] - 2023-05-09 17:02:36

### Added

- Savings variable from the WAS.

### Fixed

- Added logging for targets in imputations for completeness.

## [0.48.0] - 2023-04-24 14:04:39

### Added

- 2023 tax rates for UK and Scotland

## [0.47.0] - 2023-04-24 14:03:45

### Added

- Spring Budget 2023 policy changes.

## [0.46.0] - 2023-04-24 12:16:00

### Added

- Extra tax bands for the UK and Scotland.

## [0.45.1] - 2023-04-10 13:36:29

### Added

- Speed improvements
- Parameter metadata fixes

## [0.45.0] - 2023-04-01 09:38:48

### Added

- Improvements to calibration routines.

## [0.44.3] - 2023-03-30 14:03:15

### Fixed

- Marriage Allowance previously didn't have an economic impact.

## [0.44.2] - 2023-03-26 00:21:18

### Fixed

- Import errors due to survey-enhance.

## [0.44.1] - 2023-03-25 23:53:14

### Fixed

- Made Survey-Enhance a dev dependency.

## [0.44.0] - 2023-03-23 08:45:05

### Changed

- PolicyEngine Core data updates accounted for.

## [0.43.0] - 2023-03-15 11:40:17

### Changed

- Fuel duty incidence assumed to be 100% on consumers.

## [0.42.1] - 2023-03-14 18:22:37

### Fixed

- Bugs relating to private pension contributions.

## [0.42.0] - 2023-03-03 16:23:13

### Added

- State Pension uprating parameter.

### Fixed

- Corporate wealth for pensioners capped to ensure consistency with pension income in some cases.
- EBC end date is before 2023.

## [0.41.11] - 2023-03-02 11:57:32

### Fixed

- Parameter updates for the CoL payments.
- Metadata for the CEC wealth tax.

## [0.41.10] - 2023-02-27 17:19:33

### Fixed

- EPG test used the wrong variable name.

## [0.41.9] - 2023-02-27 16:53:13

### Fixed

- EPG properly included in net income.

## [0.41.8] - 2023-02-27 16:01:50

### Fixed

- Properly exclude primary residence values from the CEC wealth tax.

## [0.41.7] - 2023-02-27 15:37:16

### Added

- Seasonality to EPG modelling (simple).
- EPG documentation updates.

## [0.41.6] - 2023-02-27 15:06:37

### Fixed

- Energy Price Guarantee implementation.

## [0.41.5] - 2023-02-27 13:23:51

### Fixed

- Bug causing pension contributions to not be correctly deducted from taxable income.

## [0.41.4] - 2023-02-01 03:38:40

### Changed

- Increased default age from 30 to 40.

## [0.41.3] - 2023-02-01 00:43:08

### Changed

- Raised default age from 18 to 30.

## [0.41.2] - 2023-01-27 13:02:28

### Changed

- VAT adjusted to hit administrative targets.

## [0.41.1] - 2023-01-27 09:21:35

### Changed

- MTR calculation limited to one person for speed improvement.
- Benefit cap implementation refactored to share code between UC and HB.

### Fixed

- Property income reduces UC as unearned income.

## [0.41.0] - 2023-01-26 20:09:59

### Added

- Wealth tax brackets.
- Intermediate benefit uprating (multiplies by a percentage).

## [0.40.0] - 2023-01-25 21:14:21

### Added

- VAT imputation and implementation.

## [0.39.0] - 2023-01-19 22:59:56

### Added

- Monthly NI calculations.

## [0.38.6] - 2023-01-10 17:31:54

### Changed

- Use `adds` and `subtracts` everywhere.
- Replace `aggr` with `add`.
- Apply `defined_for`.
- Use `default` arg to `select` rather than dummy `True` condition.

## [0.38.5] - 2023-01-06 10:07:28

### Added

- Metadata on modelled policies.

## [0.38.4] - 2023-01-03 23:39:07

### Changed

- PolicyEngine Core version widened.

## [0.38.3] - 2023-01-03 20:32:56

### Added

- Missing label in inputs.

## [0.38.2] - 2022-12-30 17:05:40

### Changed

- Reorganised variables in the input tree.

## [0.38.1] - 2022-12-28 17:28:42

### Fixed

- Bug causing UC housing entitlements to be too low for single people with children.

## [0.38.0] - 2022-12-27 13:53:34

### Added

- Normalised poverty and deep poverty variables.

## [0.37.6] - 2022-12-20 14:11:35

### Added

- Token for GitHub PR filing (deployment of the API).

## [0.37.5] - 2022-12-20 11:41:05

### Added

- ENV token for the deployment action.

## [0.37.4] - 2022-12-20 10:59:01

### Added

- Variable metadata for disability variables.
- Auto-update for the API.

## [0.37.3] - 2022-12-15 16:10:43

### Changed

- Bumped PolicyEngine-Core.

## [0.37.2] - 2022-12-14 16:33:27

### Added

- Metadata for PolicyEngine.

## [0.37.1] - 2022-12-13 20:20:48

### Added

- Metadata for contrib parameters.

## [0.37.0] - 2022-12-11 18:29:22

### Added

- LVT
- Carbon tax
- NI BRMAs
- NI domestic rates by local authority

## [0.36.2] - 2022-12-07 13:50:34

### Fixed

- Incorporated Core fix.

## [0.36.1] - 2022-12-07 13:31:54

### Fixed

- PolicyEngine-Core pinned to a minor version.

## [0.36.0] - 2022-12-06 12:00:54

### Changed

- Roles to 'member'.

## [0.35.0] - 2022-10-22 18:22:07

### Changed

- Moved to PolicyEngine Core.

## [0.34.1] - 2022-10-04 11:02:45

### Fixed

- UC amount for single, under-25s after the last uprating.

## [0.34.0] - 2022-09-27 15:37:07

### Added

- Flat basic income amount.

## [0.33.0] - 2022-09-21 11:06:49

### Added

- Metadata for SDLT, LTT and LBTT parameters.

## [0.32.0] - 2022-09-17 16:24:23

### Added

- Wealth tax.

## [0.31.1] - 2022-09-15 13:40:02

### Fixed

- Validation page.

## [0.31.0] - 2022-09-14 19:32:06

### Added

- Energy Price Guarantee parametric reform.

## [0.30.1] - 2022-09-11 15:04:15

### Added

- New monthly CPI values until July.

## [0.30.0] - 2022-09-07 12:15:01

### Added

- Ofgem energy price cap subsidy parameters.

## [0.29.0] - 2022-08-28 14:45:36

## [0.28.1] - 2022-08-25 17:36:23

### Fixed

- Round marriage allowance.

## [0.28.0] - 2022-07-27 10:14:59

### Added

- TV licence fee.

## [0.27.0] - 2022-07-25 11:14:58

### Added

- Dashboard tool for the calibration procedure.
- Loss components for aggregates in demographic targets.

### Fixed

- A bug causing Pension Credit to under-react to increases in Income Tax.

## [0.26.1] - 2022-06-05 20:28:29

### Added

- References for some tax and UC parameters.

## [0.26.0] - 2022-05-26 16:16:50

### Added

- Disability benefits to COL support measures.

## [0.25.0] - 2022-05-26 13:04:11

### Added

- UK Government cost-of-living support measures.

## [0.24.0] - 2022-05-26 10:46:43

### Added

- Miscellaneous benefit payment.

## [0.23.3] - 2022-05-22 15:27:50

### Fixed

- Baseline variables are now generated before calibration (fixes a bug causing overestimation of benefit caseloads).

## [0.23.2] - 2022-05-21 16:01:32

### Changed

- Reorganize documentation and variables.

## [0.23.1] - 2022-05-19 14:58:06

### Fixed

- National Insurance thresholds pre-July, post-Spring Statement (inflation adjustments).

## [0.23.0] - 2022-05-16 14:02:26

### Added

- Household-level phase-outs for basic income.

## [0.22.0] - 2022-04-29 09:29:26

### Changed

- Calibration process improved with country-level targets.

## [0.21.0] - 2022-04-26 12:10:51

### Changed

- Pension Credit code quality improvements.

### Fixed

- Pension Credit missing disability elements.

## [0.20.4] - 2022-04-22 21:26:10

### Fixed

- Land and carbon are calculated based off UK-wide statistics, not in-model statistics.

## [0.20.3] - 2022-04-14 13:10:26

### Fixed

- MANIFEST.in file re-added (caused previous two issues).

## [0.20.2] - 2022-04-14 12:48:06

### Fixed

- Failed imports of reform tools.

## [0.20.1] - 2022-04-14 12:36:43

### Fixed

- Failed import of policyengine_uk.tools

## [0.20.0] - 2022-04-14 11:46:45

### Added

- Dataset generation.

## [0.19.5] - 2022-04-08 10:35:59

### Fixed

- Chart on carbon intensities.

## [0.19.4] - 2022-04-07 10:36:03

### Added

- Carbon emissions (production-based) by industry.

## [0.19.3] - 2022-04-07 09:51:58

### Fixed

- A bug preventing the Synthetic FRS from loading.

## [0.19.2] - 2022-04-05 14:23:50

### Added

- Carbon tax model page added.

## [0.19.1] - 2022-04-05 12:28:40

### Fixed

- Spring Statement Class 4 NI change correctly follows 2022/23 adjustment.

## [0.19.0] - 2022-04-05 09:41:35

### Added

- Total wealth variable.

## [0.18.0] - 2022-04-03 19:28:24

### Fixed

- Synthetic FRS now successfully loads.
- Incorporates better calibration and imputations.

## [0.17.0] - 2022-03-27 14:13:20

### Added

- Tax and benefit changes announced in the 2022 Spring Statement.
- Inflation and real disposable income.
- Parameters for PIP, DLA, SDA, AA and Carer's Allowance.

### Changed

- Added calibration make.

## [0.16.2] - 2022-03-24 03:05:39

### Fixed

- Bugs related to uprating parameters.

## [0.16.1] - 2022-03-24 03:05:39

### Fixed

- Pull request merge action didn't correctly update the repo.

## [0.16.0] - 2022-03-24 00:22:00

### Added

- Forecasting to 2027: new and improved household weights.

## [0.15.0] - 2022-03-23 00:00:00

### Added

- Forecasting to 2027: new and improved household weights.

## [0.14.4] - 2022-03-08 00:00:01

## [0.14.3] - 2022-03-08 00:00:00

### Fixed

- Basic income means-test inclusion previously didn't work correctly (when turned off) for Housing Benefit and Pension Credit.

## [0.14.2] - 2022-03-04 00:00:01

### Changed

- Re-weighting procedure improved with consolidated categories and added income source targeting.

## [0.14.1] - 2022-03-04 00:00:00

### Added

- Added a production-based carbon emissions parameter.

## [0.14.0] - 2022-02-28 00:00:01

### Changed

- Re-weighting procedure formalised with cross-validation and logging.

## [0.13.0] - 2022-02-28 00:00:00

### Added

- Pensioner exemption switch for Income Tax rate and threshold reforms.

## [0.12.4] - 2022-02-25 00:00:00

### Added

- Historical carbon emissions parameter.

## [0.12.3] - 2022-02-14 00:00:02

### Changed

- Set basic income phaseout threshold default to 0.

## [0.12.2] - 2022-02-14 00:00:01

### Added

- Basic income parameters and logic.

## [0.12.1] - 2022-02-14 00:00:00

### Changed

- OpenFisca-Tools bumped to v0.3

## [0.12.0] - 2022-02-06 00:00:00

### Added

- The Energy Bills Rebate scheme.

## [0.11.0] - 2022-02-04 00:00:00

### Added

- Re-weighting routine for the Family Resources Survey, matching aggregates, participation and populations.

## [0.10.10] - 2022-01-22 00:00:01

### Added

- Unit test for benefit unit rent.

### Changed

- OpenFisca-Tools dependency patch increased.

## [0.10.9] - 2022-01-22 00:00:00

### Fixed

- Baseline HBAI-excluded income variable now uses the Synthetic FRS when the enhanced FRS is not available.

## [0.10.8] - 2022-01-18 00:00:00

### Added

- Metadata (period, unit, name, label) for all Universal Credit parameters.

## [0.10.7] - 2022-01-17 00:00:01

### Fixed

- Household gross income calculated directly from household benefits and market income.
- Savings allowance was previously set to zero erroneously for households in Scotland at the starter or intermediate bands.

## [0.10.6] - 2022-01-17 00:00:00

### Added

- Stocks/flows metadata for PolicyEngine-facing variables.

## [0.10.5] - 2022-01-16 00:00:00

### Added

- When datasets are not available, a prompt is displayed to download them or use synthetic data.
- CLI interface trigger changed from `openfisca-uk-setup` to `openfisca-uk` and default years updated.

## [0.10.4] - 2022-01-14 00:00:00

### Changed

- PolicyEngine-UK-Data version increased to 0.7.0.

## [0.10.3] - 2022-01-12 00:00:00

### Added

- Sure Start Maternity Grant (reported).

### Changed

- Education benefits summed in a formula.

### Fixed

- Some maternity benefits (SSMG, SMP) and WFA not included in benefits.

## [0.10.2] - 2022-01-08 00:00:01

### Changed

- Removes the `u` prefix from all variable label strings.

## [0.10.1] - 2022-01-08 00:00:00

### Changed

- Label metadata for tax variables.

## [0.10.0] - 2022-01-07 00:00:01

### Added

- Parameter representing the Child Tax Credit's child limit.

### Changed

- Renamed parameter representing Universal Credit's child limit.

## [0.9.2] - 2022-01-07 00:00:00

### Added

- Metadata for the Dividend, Property and Trading Allowances.

## [0.9.1] - 2021-12-29 00:00:02

### Added

- Microsimulation tests and YAML data for Child Benefit, Tax Credits and Council Tax.
- Documentation page for Tax Credits.
- Simplified dataset usage to enhanced FRS only.

## [0.9.0] - 2021-12-29 00:00:01

### Added

- Minimum tax credit benefit amount.

## [0.8.1] - 2021-12-29 00:00:00

## [0.8.0] - 2021-12-27 00:00:00

### Added

- Historical Working Tax Credit parameters since 2002 (previously since 2016).
- Legislative references for Working Tax Credit parameters.

### Changed

- Working Tax Credit child care parameters represent the maximum amount, prior to the share covered.

### Fixed

- Apply Working Tax Credit old-age provision to 60-year-olds.
- Qualify people working 30 hours for the Working Tax Credit.
- Point afcs to afcs_reported instead of AA_reported.
- Fix units on some variables.

## [0.7.17] - 2021-12-23 00:00:00

### Added

- Units for some variables.

### Changed

- Code refactoring.

## [0.7.16] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.15] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.14] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.13] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.12] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.11] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.10] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.9] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.8] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.7] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.6] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.5] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.4] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.3] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.2] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.1] - 2021-07-05 00:00:00

### Changed

- Patch update

## [0.7.0] - 2021-07-05 00:00:00

### Changed

- Minor update

## [0.6.0] - 2021-07-05 00:00:00

### Changed

- Minor update

## [0.5.0] - 2021-07-05 00:00:00

### Changed

- Minor update

## [0.4.0] - 2021-07-05 00:00:00

### Added

- Tests for variable naming conventions.
- Postcode lookup optional features available.
- LHA rates for all BRMA areas added.

### Changed

- PolicyEngine-UK now runs from the official OpenFisca-Core.

## [0.3.0] - 2021-07-04 00:00:00

### Added

- New interface for microsimulation.
- Sources in tax logic.
- Tests.

### Changed

- Microdata now generated and loaded in-model.
- Variable time periods made more consistent.
- Derivative calculations made more efficient and have more options.

## [0.2.3] - 2021-04-21 00:00:00

### Changed

- MicroDataFrame and MicroSeries returned by default.

### Fixed

- Bugs.

## [0.2.2] - 2021-04-20 00:00:00

### Added

- Jupyter-Book documentation.
- More detailed disability variables.

### Fixed

- IndividualSim reform handling.

## [0.2.1] - 2021-04-19 00:00:00

### Changed

- Improved documentation of parameters.
- Tests now occur in 2021 to ensure FY20-21 parameters are used.

### Fixed

- Bug in CB-HITC that caused overestimation.

## [0.2.0] - 2020-12-05 00:00:00

### Changed

- Time periods now appropriate, using an implementation of WEEK for most benefits.
- MTRs handled properly and include a breakdown.
- Simulation tools are improved and included in a class.

## [0.1.0] - 2020-11-08 00:00:00

### Added

- Income Tax and National Insurance.
- All benefits are at least taken from survey reporting (can be switched on-off).
- Child Benefit is modelled, others such as Income Support, JSA (both types), Tax Credits can be simulated/reformed but require more reviewing in how to account for discrepancies caused by take-up rates.
- Four budget-neutral UBI reforms are implemented.
- 15 test cases (unit and integration) testing benefits and taxes.
- Simulation helper tools.



[2.74.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.73.2...2.74.0
[2.73.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.73.1...2.73.2
[2.73.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.73.0...2.73.1
[2.73.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.72.4...2.73.0
[2.72.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.72.3...2.72.4
[2.72.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.72.2...2.72.3
[2.72.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.72.1...2.72.2
[2.72.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.72.0...2.72.1
[2.72.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.71.1...2.72.0
[2.71.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.71.0...2.71.1
[2.71.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.7...2.71.0
[2.70.7]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.6...2.70.7
[2.70.6]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.5...2.70.6
[2.70.5]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.4...2.70.5
[2.70.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.3...2.70.4
[2.70.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.2...2.70.3
[2.70.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.1...2.70.2
[2.70.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.70.0...2.70.1
[2.70.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.69.0...2.70.0
[2.69.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.68.1...2.69.0
[2.68.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.68.0...2.68.1
[2.68.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.67.0...2.68.0
[2.67.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.66.0...2.67.0
[2.66.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.9...2.66.0
[2.65.9]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.8...2.65.9
[2.65.8]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.7...2.65.8
[2.65.7]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.6...2.65.7
[2.65.6]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.5...2.65.6
[2.65.5]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.4...2.65.5
[2.65.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.3...2.65.4
[2.65.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.2...2.65.3
[2.65.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.1...2.65.2
[2.65.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.65.0...2.65.1
[2.65.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.64.1...2.65.0
[2.64.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.64.0...2.64.1
[2.64.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.63.0...2.64.0
[2.63.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.62.1...2.63.0
[2.62.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.62.0...2.62.1
[2.62.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.61.4...2.62.0
[2.61.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.61.3...2.61.4
[2.61.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.61.2...2.61.3
[2.61.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.61.1...2.61.2
[2.61.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.61.0...2.61.1
[2.61.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.60.0...2.61.0
[2.60.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.59.0...2.60.0
[2.59.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.58.0...2.59.0
[2.58.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.57.1...2.58.0
[2.57.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.57.0...2.57.1
[2.57.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.56.1...2.57.0
[2.56.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.56.0...2.56.1
[2.56.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.55.3...2.56.0
[2.55.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.55.2...2.55.3
[2.55.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.55.1...2.55.2
[2.55.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.55.0...2.55.1
[2.55.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.54.2...2.55.0
[2.54.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.54.1...2.54.2
[2.54.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.54.0...2.54.1
[2.54.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.53.1...2.54.0
[2.53.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.53.0...2.53.1
[2.53.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.52.1...2.53.0
[2.52.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.52.0...2.52.1
[2.52.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.51.0...2.52.0
[2.51.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.50.0...2.51.0
[2.50.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.49.5...2.50.0
[2.49.5]: https://github.com/PolicyEngine/openfisca-uk/compare/2.49.4...2.49.5
[2.49.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.49.3...2.49.4
[2.49.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.49.2...2.49.3
[2.49.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.49.1...2.49.2
[2.49.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.49.0...2.49.1
[2.49.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.48.0...2.49.0
[2.48.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.47.4...2.48.0
[2.47.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.47.3...2.47.4
[2.47.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.47.2...2.47.3
[2.47.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.47.1...2.47.2
[2.47.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.47.0...2.47.1
[2.47.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.46.3...2.47.0
[2.46.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.46.2...2.46.3
[2.46.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.46.1...2.46.2
[2.46.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.46.0...2.46.1
[2.46.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.45.5...2.46.0
[2.45.5]: https://github.com/PolicyEngine/openfisca-uk/compare/2.45.4...2.45.5
[2.45.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.45.3...2.45.4
[2.45.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.45.2...2.45.3
[2.45.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.45.1...2.45.2
[2.45.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.45.0...2.45.1
[2.45.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.44.1...2.45.0
[2.44.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.44.0...2.44.1
[2.44.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.43.5...2.44.0
[2.43.5]: https://github.com/PolicyEngine/openfisca-uk/compare/2.43.4...2.43.5
[2.43.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.43.3...2.43.4
[2.43.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.43.2...2.43.3
[2.43.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.43.1...2.43.2
[2.43.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.43.0...2.43.1
[2.43.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.42.0...2.43.0
[2.42.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.41.4...2.42.0
[2.41.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.41.3...2.41.4
[2.41.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.41.2...2.41.3
[2.41.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.41.1...2.41.2
[2.41.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.41.0...2.41.1
[2.41.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.40.2...2.41.0
[2.40.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.40.1...2.40.2
[2.40.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.40.0...2.40.1
[2.40.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.39.3...2.40.0
[2.39.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.39.2...2.39.3
[2.39.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.39.1...2.39.2
[2.39.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.39.0...2.39.1
[2.39.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.38.2...2.39.0
[2.38.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.38.1...2.38.2
[2.38.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.38.0...2.38.1
[2.38.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.37.0...2.38.0
[2.37.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.36.1...2.37.0
[2.36.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.36.0...2.36.1
[2.36.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.35.1...2.36.0
[2.35.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.35.0...2.35.1
[2.35.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.34.5...2.35.0
[2.34.5]: https://github.com/PolicyEngine/openfisca-uk/compare/2.34.4...2.34.5
[2.34.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.34.3...2.34.4
[2.34.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.34.2...2.34.3
[2.34.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.34.1...2.34.2
[2.34.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.34.0...2.34.1
[2.34.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.33.0...2.34.0
[2.33.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.32.4...2.33.0
[2.32.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.32.3...2.32.4
[2.32.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.32.2...2.32.3
[2.32.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.32.1...2.32.2
[2.32.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.32.0...2.32.1
[2.32.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.31.0...2.32.0
[2.31.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.30.0...2.31.0
[2.30.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.29.0...2.30.0
[2.29.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.28.3...2.29.0
[2.28.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.28.2...2.28.3
[2.28.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.28.1...2.28.2
[2.28.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.28.0...2.28.1
[2.28.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.27.0...2.28.0
[2.27.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.26.1...2.27.0
[2.26.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.26.0...2.26.1
[2.26.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.25.0...2.26.0
[2.25.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.24.2...2.25.0
[2.24.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.24.1...2.24.2
[2.24.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.24.0...2.24.1
[2.24.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.23.2...2.24.0
[2.23.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.23.1...2.23.2
[2.23.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.23.0...2.23.1
[2.23.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.8...2.23.0
[2.22.8]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.7...2.22.8
[2.22.7]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.6...2.22.7
[2.22.6]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.5...2.22.6
[2.22.5]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.4...2.22.5
[2.22.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.3...2.22.4
[2.22.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.2...2.22.3
[2.22.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.1...2.22.2
[2.22.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.22.0...2.22.1
[2.22.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.21.0...2.22.0
[2.21.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.20.0...2.21.0
[2.20.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.19.4...2.20.0
[2.19.4]: https://github.com/PolicyEngine/openfisca-uk/compare/2.19.3...2.19.4
[2.19.3]: https://github.com/PolicyEngine/openfisca-uk/compare/2.19.2...2.19.3
[2.19.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.19.1...2.19.2
[2.19.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.19.0...2.19.1
[2.19.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.18.0...2.19.0
[2.18.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.17.0...2.18.0
[2.17.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.16.0...2.17.0
[2.16.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.15.1...2.16.0
[2.15.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.15.0...2.15.1
[2.15.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.14.1...2.15.0
[2.14.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.14.0...2.14.1
[2.14.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.13.2...2.14.0
[2.13.2]: https://github.com/PolicyEngine/openfisca-uk/compare/2.13.1...2.13.2
[2.13.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.13.0...2.13.1
[2.13.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.12.0...2.13.0
[2.12.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.11.0...2.12.0
[2.11.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.10.0...2.11.0
[2.10.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.9.0...2.10.0
[2.9.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.8.0...2.9.0
[2.8.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.7.0...2.8.0
[2.7.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.6.0...2.7.0
[2.6.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.5.0...2.6.0
[2.5.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.4.0...2.5.0
[2.4.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.3.0...2.4.0
[2.3.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.2.0...2.3.0
[2.2.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.1.1...2.2.0
[2.1.1]: https://github.com/PolicyEngine/openfisca-uk/compare/2.1.0...2.1.1
[2.1.0]: https://github.com/PolicyEngine/openfisca-uk/compare/2.0.0...2.1.0
[2.0.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.8.0...2.0.0
[1.8.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.7.4...1.8.0
[1.7.4]: https://github.com/PolicyEngine/openfisca-uk/compare/1.7.3...1.7.4
[1.7.3]: https://github.com/PolicyEngine/openfisca-uk/compare/1.7.2...1.7.3
[1.7.2]: https://github.com/PolicyEngine/openfisca-uk/compare/1.7.1...1.7.2
[1.7.1]: https://github.com/PolicyEngine/openfisca-uk/compare/1.7.0...1.7.1
[1.7.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.6.0...1.7.0
[1.6.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.5.1...1.6.0
[1.5.1]: https://github.com/PolicyEngine/openfisca-uk/compare/1.5.0...1.5.1
[1.5.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.4.0...1.5.0
[1.4.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.3.0...1.4.0
[1.3.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.2.0...1.3.0
[1.2.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.1.0...1.2.0
[1.1.0]: https://github.com/PolicyEngine/openfisca-uk/compare/1.0.0...1.1.0
[1.0.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.86.6...1.0.0
[0.86.6]: https://github.com/PolicyEngine/openfisca-uk/compare/0.86.5...0.86.6
[0.86.5]: https://github.com/PolicyEngine/openfisca-uk/compare/0.86.4...0.86.5
[0.86.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.86.3...0.86.4
[0.86.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.86.2...0.86.3
[0.86.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.86.1...0.86.2
[0.86.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.86.0...0.86.1
[0.86.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.85.0...0.86.0
[0.85.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.84.0...0.85.0
[0.84.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.83.2...0.84.0
[0.83.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.83.1...0.83.2
[0.83.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.83.0...0.83.1
[0.83.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.82.0...0.83.0
[0.82.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.81.0...0.82.0
[0.81.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.80.0...0.81.0
[0.80.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.79.0...0.80.0
[0.79.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.78.0...0.79.0
[0.78.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.77.0...0.78.0
[0.77.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.76.0...0.77.0
[0.76.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.75.0...0.76.0
[0.75.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.74.1...0.75.0
[0.74.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.74.0...0.74.1
[0.74.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.73.1...0.74.0
[0.73.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.73.0...0.73.1
[0.73.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.72.0...0.73.0
[0.72.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.71.0...0.72.0
[0.71.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.70.0...0.71.0
[0.70.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.69.1...0.70.0
[0.69.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.69.0...0.69.1
[0.69.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.68.0...0.69.0
[0.68.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.67.0...0.68.0
[0.67.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.66.0...0.67.0
[0.66.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.65.0...0.66.0
[0.65.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.64.0...0.65.0
[0.64.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.63.2...0.64.0
[0.63.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.63.1...0.63.2
[0.63.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.63.0...0.63.1
[0.63.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.62.2...0.63.0
[0.62.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.62.1...0.62.2
[0.62.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.62.0...0.62.1
[0.62.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.61.3...0.62.0
[0.61.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.61.2...0.61.3
[0.61.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.61.1...0.61.2
[0.61.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.61.0...0.61.1
[0.61.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.60.0...0.61.0
[0.60.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.59.0...0.60.0
[0.59.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.58.2...0.59.0
[0.58.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.58.1...0.58.2
[0.58.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.58.0...0.58.1
[0.58.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.57.0...0.58.0
[0.57.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.56.4...0.57.0
[0.56.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.56.3...0.56.4
[0.56.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.56.2...0.56.3
[0.56.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.56.1...0.56.2
[0.56.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.56.0...0.56.1
[0.56.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.55.4...0.56.0
[0.55.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.55.3...0.55.4
[0.55.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.55.2...0.55.3
[0.55.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.55.1...0.55.2
[0.55.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.55.0...0.55.1
[0.55.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.54.0...0.55.0
[0.54.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.53.0...0.54.0
[0.53.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.52.0...0.53.0
[0.52.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.51.1...0.52.0
[0.51.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.51.0...0.51.1
[0.51.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.50.1...0.51.0
[0.50.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.50.0...0.50.1
[0.50.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.49.1...0.50.0
[0.49.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.49.0...0.49.1
[0.49.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.48.0...0.49.0
[0.48.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.47.0...0.48.0
[0.47.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.46.0...0.47.0
[0.46.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.45.1...0.46.0
[0.45.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.45.0...0.45.1
[0.45.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.44.3...0.45.0
[0.44.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.44.2...0.44.3
[0.44.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.44.1...0.44.2
[0.44.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.44.0...0.44.1
[0.44.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.43.0...0.44.0
[0.43.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.42.1...0.43.0
[0.42.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.42.0...0.42.1
[0.42.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.11...0.42.0
[0.41.11]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.10...0.41.11
[0.41.10]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.9...0.41.10
[0.41.9]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.8...0.41.9
[0.41.8]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.7...0.41.8
[0.41.7]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.6...0.41.7
[0.41.6]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.5...0.41.6
[0.41.5]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.4...0.41.5
[0.41.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.3...0.41.4
[0.41.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.2...0.41.3
[0.41.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.1...0.41.2
[0.41.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.41.0...0.41.1
[0.41.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.40.0...0.41.0
[0.40.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.39.0...0.40.0
[0.39.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.38.6...0.39.0
[0.38.6]: https://github.com/PolicyEngine/openfisca-uk/compare/0.38.5...0.38.6
[0.38.5]: https://github.com/PolicyEngine/openfisca-uk/compare/0.38.4...0.38.5
[0.38.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.38.3...0.38.4
[0.38.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.38.2...0.38.3
[0.38.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.38.1...0.38.2
[0.38.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.38.0...0.38.1
[0.38.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.37.6...0.38.0
[0.37.6]: https://github.com/PolicyEngine/openfisca-uk/compare/0.37.5...0.37.6
[0.37.5]: https://github.com/PolicyEngine/openfisca-uk/compare/0.37.4...0.37.5
[0.37.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.37.3...0.37.4
[0.37.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.37.2...0.37.3
[0.37.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.37.1...0.37.2
[0.37.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.37.0...0.37.1
[0.37.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.36.2...0.37.0
[0.36.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.36.1...0.36.2
[0.36.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.36.0...0.36.1
[0.36.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.35.0...0.36.0
[0.35.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.34.1...0.35.0
[0.34.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.34.0...0.34.1
[0.34.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.33.0...0.34.0
[0.33.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.32.0...0.33.0
[0.32.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.31.1...0.32.0
[0.31.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.31.0...0.31.1
[0.31.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.30.1...0.31.0
[0.30.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.30.0...0.30.1
[0.30.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.29.0...0.30.0
[0.29.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.28.1...0.29.0
[0.28.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.28.0...0.28.1
[0.28.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.27.0...0.28.0
[0.27.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.26.1...0.27.0
[0.26.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.26.0...0.26.1
[0.26.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.25.0...0.26.0
[0.25.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.24.0...0.25.0
[0.24.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.23.3...0.24.0
[0.23.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.23.2...0.23.3
[0.23.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.23.1...0.23.2
[0.23.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.23.0...0.23.1
[0.23.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.22.0...0.23.0
[0.22.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.21.0...0.22.0
[0.21.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.20.4...0.21.0
[0.20.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.20.3...0.20.4
[0.20.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.20.2...0.20.3
[0.20.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.20.1...0.20.2
[0.20.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.20.0...0.20.1
[0.20.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.19.5...0.20.0
[0.19.5]: https://github.com/PolicyEngine/openfisca-uk/compare/0.19.4...0.19.5
[0.19.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.19.3...0.19.4
[0.19.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.19.2...0.19.3
[0.19.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.19.1...0.19.2
[0.19.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.19.0...0.19.1
[0.19.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.18.0...0.19.0
[0.18.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.17.0...0.18.0
[0.17.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.16.2...0.17.0
[0.16.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.16.1...0.16.2
[0.16.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.16.0...0.16.1
[0.16.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.15.0...0.16.0
[0.15.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.14.4...0.15.0
[0.14.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.14.3...0.14.4
[0.14.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.14.2...0.14.3
[0.14.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.14.1...0.14.2
[0.14.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.14.0...0.14.1
[0.14.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.13.0...0.14.0
[0.13.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.12.4...0.13.0
[0.12.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.12.3...0.12.4
[0.12.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.12.2...0.12.3
[0.12.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.12.1...0.12.2
[0.12.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.12.0...0.12.1
[0.12.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.11.0...0.12.0
[0.11.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.10...0.11.0
[0.10.10]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.9...0.10.10
[0.10.9]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.8...0.10.9
[0.10.8]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.7...0.10.8
[0.10.7]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.6...0.10.7
[0.10.6]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.5...0.10.6
[0.10.5]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.4...0.10.5
[0.10.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.3...0.10.4
[0.10.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.2...0.10.3
[0.10.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.1...0.10.2
[0.10.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.10.0...0.10.1
[0.10.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.9.2...0.10.0
[0.9.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.9.1...0.9.2
[0.9.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.9.0...0.9.1
[0.9.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.8.1...0.9.0
[0.8.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.8.0...0.8.1
[0.8.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.17...0.8.0
[0.7.17]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.16...0.7.17
[0.7.16]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.15...0.7.16
[0.7.15]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.14...0.7.15
[0.7.14]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.13...0.7.14
[0.7.13]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.12...0.7.13
[0.7.12]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.11...0.7.12
[0.7.11]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.10...0.7.11
[0.7.10]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.9...0.7.10
[0.7.9]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.8...0.7.9
[0.7.8]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.7...0.7.8
[0.7.7]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.6...0.7.7
[0.7.6]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.5...0.7.6
[0.7.5]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.4...0.7.5
[0.7.4]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.3...0.7.4
[0.7.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.2...0.7.3
[0.7.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.1...0.7.2
[0.7.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.7.0...0.7.1
[0.7.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.6.0...0.7.0
[0.6.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.5.0...0.6.0
[0.5.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.4.0...0.5.0
[0.4.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.3.0...0.4.0
[0.3.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.2.3...0.3.0
[0.2.3]: https://github.com/PolicyEngine/openfisca-uk/compare/0.2.2...0.2.3
[0.2.2]: https://github.com/PolicyEngine/openfisca-uk/compare/0.2.1...0.2.2
[0.2.1]: https://github.com/PolicyEngine/openfisca-uk/compare/0.2.0...0.2.1
[0.2.0]: https://github.com/PolicyEngine/openfisca-uk/compare/0.1.0...0.2.0
