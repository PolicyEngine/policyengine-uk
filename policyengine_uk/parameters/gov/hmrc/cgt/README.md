# Capital Gains Tax

The main rates (`basic_rate`, `higher_rate`, `additional_rate`) apply to ordinary gains, including gains above the
remaining relief limits. For gains from disposals on one date, enter the effective `capital_gains_disposal_date`
for the tax year. The calculation uses that date for the main rates and both limits. Use the date that applies
under the transitional rules, including any statutory deeming. Without a date in the tax year, the model uses
the 30 April values for the limits and day-weights the 2024–25 main rates across the 30 October 2024 change.
[Finance Act 2025 ss. 7 and 10 and Schedule 2](https://www.legislation.gov.uk/ukpga/2025/8/contents/enacted)

The calculation deducts `annual_exempt_amount` once across all of a person's gains in the order most beneficial
to the taxpayer. [TCGA 1992 s. 1K(5)](https://www.legislation.gov.uk/ukpga/1992/12/section/1K)

- `badr/`: Business Asset Disposal Relief lifetime limit and the tax rate shared with Investors' Relief
  (TCGA 1992 ss. 169N and 169VC).
- `investors_relief/`: Investors' Relief lifetime limit (TCGA 1992 s. 169VK). Supply the combined qualifying gains in
  `capital_gains_badr` and set `capital_gains_investors_relief_share` to the proportion eligible for Investors' Relief.
  An omitted share treats all combined qualifying gains as BADR. Existing Investors' Relief inputs must supply 1
  for Investors' Relief only or the actual proportion for mixed gains. From 2027–28, omission applies the forecast
  £500,000 BADR limit.
- `residential_property/`: rates on UK residential property gains (TCGA 1992 ss. 1H-1I).
- `carried_interest/`: rates on carried interest gains. The CGT rate was 32% in 2025–26 (TCGA 1992 s. 1H(4B) as at
  6 April 2025). From 6 April 2026 the model uses 32% as a proxy for the Income Tax and Class 4 National Insurance
  regime (Finance Act 2026 s. 58 and Schedule 11).

Enter earlier gains that used each lifetime limit in `capital_gains_badr_previously_relieved` and
`capital_gains_investors_relief_previously_relieved`. Both inputs default to zero. Gains within the two remaining
limits use the unused basic rate band before other gains. [TCGA 1992 s. 1I(4)–(6)](https://www.legislation.gov.uk/ukpga/1992/12/section/1I)

The additional rates equal the higher rates in the baseline. Reforms can set separate additional rates.
