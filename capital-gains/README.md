# Capital gains tax: which file answers what

"TCGA" is the Taxation of Chargeable Gains Act 1992 (`ukpga-1992-12-section-N@DATE.txt`). The law was rewritten from 2019-20: use sections 1 to 1M from then, and sections 2 to 4BB before. For 2018-19 use the files dated 2017 or 2018: the rewrite was already printed by 5 April 2019, so later text for the old sections is empty. `INDEX.tsv` names the file for each date.

- Exempt amount: section 1K (from 2019-20), section 3 (before). £11,100 in 2015-16 (`ukpga-2014-26-section-9@enacted`) and 2016-17 (section 3@2016), £11,300 in 2017-18, £11,700 in 2018-19 (the two `uksi-...@made` orders), £12,000 in 2019-20, £12,300 from 2020-21 to 2022-23 (`uksi-2020-333@made`, `ukpga-2021-26-section-40@enacted`), £6,000 in 2023-24 and £3,000 from 2024-25 (`ukpga-2023-1-section-8@enacted`). That Act also ended the yearly rise with prices (section 1L), so £3,000 stays until Parliament changes it. The text of section 1K@2019 prints £12,000 for later years too: the orders carry the change.
- The exempt amount comes off after this year's losses and before losses brought forward (section 1K(4)), and goes where it saves most tax (1K(5)).
- Losses: sections 1E, 1F (used in the best way for the taxpayer), 16, 62 (carry-back at death).
- Rates: section 1H, and section 4 before 2019-20.
  - To 5 April 2016: 18% and 28%.
  - From 6 April 2016: 10% and 20%, with 18% and 28% for residential property and carried interest (`ukpga-2016-24-section-83@enacted`). The file for section 4@2016 still prints the old rates because the Act passed later that year; use section 4@2017 for 2016-17.
  - From 6 April 2024: residential property 18% and 24% (`ukpga-2024-12-section-6@enacted`; section 1H@2024-05-25, as 1H@2024-04-06 prints the old 28%).
  - For disposals from 30 October 2024: 18% and 24% for everything except carried interest (`ukpga-2025-8-section-7@enacted`). The file for section 1H@2024-10-30 still prints 10% and 20%, because the Act passed in March 2025. The file for 1H@2025-03-21 already prints the April 2025 rates (14% and 32%). So for 30 October 2024 to 5 April 2025 read the Act itself: 18% and 24%, carried interest still 18% and 28%, relief gains still 10%. Transitional rules: `ukpga-2025-8-schedule-2@enacted`.
- Basic rate band: section 1I. Relief gains use the unused band first (1I(4) to (6)); the taxpayer may give what is left to any other gains (1I(7)). The definition of the unused band is in section 1J.
- Business Asset Disposal Relief: sections 169H to 169S; rate and limit in 169N. Limit £10 million, then £1 million for disposals from 11 March 2020 (`ukpga-2020-14-schedule-3@enacted`). Rate 10%, 14% from 6 April 2025, 18% from 6 April 2026 (`ukpga-2025-8-section-8@enacted`).
- Investors' Relief: sections 169VA to 169VM; rate in 169VC (same rates and dates), limit in 169VK. It has its own limit: £10 million, then £1 million for disposals from 30 October 2024 (`ukpga-2025-8-section-10@enacted`).
- Carried interest: flat 32% where it arises from 6 April 2025 (`ukpga-2025-8-section-12@enacted`). **From 2026-27 it's no longer a capital gain.** Section 103KA@2026 treats the gain as not accruing, and section 1H(4B) is gone. It's taxed as trading income, with 72.5% of qualifying profits counted: `ukpga-2026-11-section-58@enacted`, schedule 11, and `ukpga-2005-5-section-23I@2026-04-06` and those after it.
- Announced for disposals from 6 April 2027, not yet law: Business Asset Disposal Relief limit cut to £500,000, and a new founders' relief at 10% up to £10 million (`capital-gains-tax-new-business-asset-...txt`, `capital-gains-tax-introduction-of-a-new-founders-relief.txt`, `budget-2026-annex-a-rates-and-allowances.txt`).
- Homes: sections 222 to 224. Spouses: section 58. Chattels: 262. Trustees' exempt amount: schedule 1C.
- `capital-gains-tax-rates-and-allowances.txt` is HMRC's table of rates and exempt amounts by year.

Missing: sections 4BA and 4BB before 2017 and 103KA to 103KH before 2016 have no text for those dates. HMRC manual pages on losses are archived and empty, so they aren't here; page CG18040 doesn't exist.
