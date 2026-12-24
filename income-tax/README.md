# Income tax: rates, bands, allowances and reliefs

`ITA` is `ukpga-2007-3-section-N`, `ITTOIA` is `ukpga-2005-5-section-N`. A file with no date is the text on 24 December 2026. The amounts below were read from these files.

**In other folders, not fetched again.** `limits`: ITA 10 and 35 (basic rate limit, personal allowance and taper) and 12B for each year. `child-benefit`: ITA 23 (the seven steps) for each year, and 30 (tax added at Step 7). `child-benefit` and `pension-tax`: ITA 58 (adjusted net income). `capital-gains`: the Budget 2026 overview, and Annex A with every rate and allowance for 2026-27 and 2027-28.

| Question | Files |
|---|---|
| Main rates (20/40/45% every year) | Finance Act for each year, `...@enacted`: 2015/11 s. 1, 2016/24 s. 1, 2017/10 s. 2, 2018/3 s. 3, 2019/1 s. 3, 2020/14 s. 2, 2021/26 s. 2, 2022/3 s. 2, 2023/30 s. 2, 2024/12 s. 2, 2025/8 s. 2, 2026/11 s. 2 |
| Basic rate limit and personal allowance | £31,785 and £10,600 (2015-16: 2014/26 s. 2, 2015/11 s. 3); £32,000 and £11,000 (2016-17: 2015/33 ss. 5, 6); £33,500 and £11,500 (2017-18: 2016/24 ss. 2, 3); £34,500 and £11,850 (2018-19: SI 2017/1184); £37,500 and £12,500 (2019-20, 2020-21: 2019/1 s. 5); £37,700 and £12,570 (from 2021-22: SI 2021/111; to 2030-31: 2021/26 s. 5, 2023/1 s. 5, 2026/11 s. 10) |
| Additional rate starts | £150,000; from 2023-24 twice the personal allowance plus £100,000, fixed at £125,140 to 2027-28 (2023/1 s. 6) |
| Dividends | Rates ITA 8 and 13: 10/32.5/37.5% with a one-ninth credit in 2015-16 (ITTOIA 397 to 399); 7.5/32.5/38.1% from 2016-17; 8.75/33.75/39.35% from 2022-23; 10.75/35.75/39.35% from 2026-27. Allowance ITA 13A: £5,000 from 2016-17, £2,000 from 2018-19, £1,000 in 2023-24, £500 from 2024-25 |
| Savings | Starting rate limit £5,000 in every year, to 2030-31 (ITA 12; 2026/11 s. 9). Savings allowance £1,000, £500 or nil from 2016-17 (ITA 12A, 12B) |
| Property and savings rates, 2027-28 | The Act has 22/42/47% (2026/11 ss. 5, 7). Budget 2026 announced 24/44/49%, for Finance Bill 2026-27 (overview and Annex A in `capital-gains`). New order: other income, property, savings, dividends; reliefs go against other income first (ITA 16A, 25(3A)). Worked example, at 22%: `change-to-tax-rates-...-technical-note.txt` |
| Blind person's and married couple's allowances | ITA 38, 43, 45, 46 by year, and the yearly order (`uksi-...@made`). 2026-27: £3,250; £11,700 at most, £4,530 at least, income limit £39,200. 2027-28, Annex A: £3,370; £12,110; £4,690; £40,600. The relief is 10% |
| Marriage Allowance | ITA 55A to 55E: £1,060 in 2015-16, then 10% of the allowance rounded up to £10. Claims go back four years (55D). From 2018-19 Scottish starter and intermediate rate payers qualify (SI 2018/459); Welsh rates: SI 2019/201. Claims after a death: 2018/3 s. 6 |
| Gift Aid | ITA 413 to 430. The gift raises the basic and higher limits, and for a Scottish taxpayer the basic limit and those above it (414). Grossed up at the UK basic rate (415). HMRC: `chapter-3-gift-aid.txt` |
| Landlords' finance costs | ITTOIA 272A: 75% deductible in 2017-18, 50%, 25%, then none from 2020-21. Tax reduction: 274A, 274AA; from 2027-28 at the property basic rate, with no Scottish or Welsh variant in 274AA(5). Partnerships: ITA 399A, 399B. Examples: `pim2054`, `pim2058` |
| Trading and property allowances | ITTOIA 783A to 783AR and 783B to 783BQ: £1,000 each from 2017-18. The trading allowance goes to £3,000 from 6 April 2027 (announced: `increasing-the-trading-allowance.txt`); property stays. Examples: `bim86...`, `pim44...` |
| Rent-a-room | ITTOIA 784 to 802: £4,250 to 2015-16, £7,500 from 2016-17 (SI 2015/1539), half if someone else also receives rent (789, 790) |
| Scotland | Power: Scotland Act 80C; taxpayers: 80D to 80F and `sttg...`; charge: ITA 11A. Bands: 2020-21 to 2022-23 in `rates-and-thresholds-for-employers-...`, 2023-24 to 2026-27 in `income-tax-rates-and-allowances-current-and-past.txt` |
| Wales | ITA 6B, 11B: the UK rate less 10 points plus the Senedd's rate, from 2019-20 (SI 2018/892). Power: Government of Wales Act 116A to 116K. `welsh-income-tax.txt` gives 20/40/45% for 2026-27 |
| Pension Tax Allowance, 2027-28 to 2029-30 (announced) | `pension-tax-allowance-explainer.txt`, `reduction-in-income-tax-for-eligible-pensioners.txt`; limits £13,037 and £13,319 for 2027-28 in Annex A |
| Order of reliefs and reductions | ITA 24, 24A (cap: £50,000 or 25%), 25 to 29, 31 |

**Traps in the dates**
- ITA 10 and 35 dated 6 April 2016 and 2017 still print the 2015-16 amounts. Use the Finance Acts in the table.
- ITA 8 dated 6 April 2016 prints the 2015-16 dividend rates: the change passed on 15 September 2016 and reached back. The savings and dividend allowances start in the files `@2016-09-15`; the trading and property allowances, `@2017-11-16`, cover all of 2017-18.
- Texts dated 6 April 2026 already contain words that apply only from 2027-28 (ITA 6, 10, 25; ITTOIA 274AA "property basic rate"). The notes under each text say so.
- HMRC's table says "Over £125,141"; the law says above £125,140. The tables show income after the allowance; `scottish-income-tax.txt` adds the allowance.

**Leads against the model** (its code read, not run)
- From 2031-32 the model raises the personal allowance and basic rate limit with prices but leaves the additional rate at £125,140. ITA 10(5A) makes it twice the allowance plus £100,000, so it should rise too. The dividend scale has its own limits (£37,700 and £125,140), and these aren't raised either.
- 2016-17, Scotland: the law used UK rates less 10 points plus one Scottish rate (ITA 6A) and the UK limit of £32,000. The model applies the 2017-18 Scottish bands (£31,500); a comment in its code says so.
- 2015-16: people born before 6 April 1938 could have £10,660, tapered above £27,700 (ITA 37). Not found in the model.
- 2027-28, Wales: the Senedd now sets Welsh property rates (SI 2026/1023, in force 16 September 2026). The model gives Welsh taxpayers 24/44/49%, which holds only if the Senedd sets 10%. Scotland may set its own too; the model adds nothing.
- The model takes the blind person's and married couple's allowances as inputs and holds no amounts for them.
- The model's 2015-16 dividend tax isn't the law's; its own README says so.

**Missing.** The Scottish and Welsh rate resolutions themselves (parliament.scot, senedd.wales) are on neither site, so no file here gives Scottish bands for 2017-18 to 2019-20, the Scottish rate for 2016-17 or the Welsh rates for 2019-20. HMRC's page of rates holds 2023-24 onwards only; its statistics pages for older years hold tables only as files. ITA 7A, 9A and 11D have no text for 2016-17. No order for the blind person's or married couple's allowance was found for 2016-17: the amounts in ITA 38 and 45 don't change that year.
