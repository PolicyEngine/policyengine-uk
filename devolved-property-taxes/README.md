# Scottish and Welsh property purchase taxes: which file answers what

File names are the legislation.gov.uk path with dashes, then `@date` (in force that day) or `@made`. Dates in between with the same text are in `law/INDEX.tsv`.

## Scotland: Land and Buildings Transaction Tax
- **Start.** 1 April 2015: `ssi-2015-108`, `ukpga-2012-11-section-28`. Older contracts: `ssi-2014-377`, `ssi-2015-71`.
- **Bands and rates.** `ssi-2015-126@made` and dated versions. Table A, homes: 0% to £145,000, 2% to £250,000, 5% to £325,000, 10% to £750,000, 12% above; not changed since 2015 except from 15 July 2020 to 31 March 2021, when the nil band was £250,000 (`ssi-2020-215`). Table B, non-residential, changed on 25 January 2019 (`ssi-2018-372`): 1% from £150,000 and 5% from £250,000.
- **Leases.** `asp-2013-11-schedule-19`; Table C is 1% above £150,000, and 2% above £2 million from 7 February 2020 (`ssi-2020-24`). Ordinary residential leases are exempt: `asp-2013-11-schedule-1`, paragraph 3.
- **Additional Dwelling Supplement.** `asp-2013-11-schedule-2A`, eight dates. Rate in paragraph 4(2), on the whole price: 3% from 1 April 2016 (`asp-2016-11`), 4% from 25 January 2019 (`ssi-2018-372`), 6% from 16 December 2022 (`ssi-2022-375`), 8% from 5 December 2024 (`ssi-2024-367`). Contracts signed before each change keep the old rate; the cut-off for the 2019 rise was 12 December 2018. It applies from a price of £40,000. The time to replace a main home rose from 18 to 36 months on 1 April 2024 (`ssi-2024-104`), which also added reliefs for separated couples and people who inherit. Couples' relief: `ssi-2017-233`, `asp-2018-11`.
- **First-time buyer relief.** `asp-2013-11-schedule-4A` and `ssi-2018-221`: no tax on the first £175,000, for purchases from 30 June 2018 with contracts from 9 February 2018. It can't be claimed where the supplement applies.
- **Multiple dwellings relief.** `asp-2013-11-schedule-5`.

## Wales: Land Transaction Tax
- **Start.** 1 April 2018: `wsi-2018-34`, `ukpga-2014-29-section-16`. Older contracts: `wsi-2018-126`, `wsi-2018-401`, and the gov.uk transitional guidance.
- **Bands and rates.** `wsi-2018-128@made` and dated versions. Table 1, main homes: nil band £180,000, then £225,000 with 6% to £400,000 from 10 October 2022 (`wsi-2022-1027`). From 27 July 2020 to 30 June 2021 the nil band was £250,000 (`wsi-2020-794`, `wsi-2021-238`).
- **Higher rates.** Table 2: 3% to 15% from 2018, 4% to 16% from 22 December 2020 (`wsi-2020-1618`), 5% to 17% from 11 December 2024 (`wsi-2024-1311`). Who pays them: `anaw-2017-1-schedule-5`, from a price of £40,000; changed on 12 July 2024 (`wsi-2024-791`) and 13 February 2026 (`wsi-2026-42`, homes then leased to a council).
- **Non-residential and leases.** Tables 3 and 4: the nil band rose from £150,000 to £225,000 on 22 December 2020. `anaw-2017-1-schedule-6`: no tax on rent under a residential lease (paragraph 27). Relevant rent is £9,000 (`wsi-2018-133`), then £13,500 from February 2021 (`wsi-2021-119`).
- **Multiple dwellings relief.** `anaw-2017-1-schedule-13`; minimum tax 1% of the price, 3% from 13 February 2026 (`wsi-2026-40`).
- Wales has no first-time buyer relief in any of these texts.

## Missing or to watch
- Revenue Scotland's and the Welsh Revenue Authority's guidance and tables are on other sites, so they are not here. HMRC's transitional guidance for Scotland is only a PDF.
- **The model's first-time buyer table starts too early.** `first_time_buyer_rate.yaml` puts the £175,000 threshold at 1 April 2015. The relief began on 30 June 2018, so the thresholds before that date should be the ordinary £145,000. Because the model reads rates at 30 April, 2018 is affected too.
- Every other rate, threshold and start date in the model's Scottish and Welsh tables matches these texts.
