# Capital Gains Tax

The main rates (`basic_rate`, `higher_rate`, `additional_rate`) apply to gains other than those below; their 2024-25
values are day-weighted across the 30 October 2024 change. `annual_exempt_amount` is deducted once across all of a
person's gains, in the order most beneficial to the taxpayer (TCGA 1992 s. 1K(5)).

- `badr/`: Business Asset Disposal Relief lifetime limit and the tax rate shared with Investors' Relief
  (TCGA 1992 ss. 169N and 169VC).
- `investors_relief/`: Investors' Relief lifetime limit (TCGA 1992 s. 169VK). Supply the combined qualifying gains in
  `capital_gains_badr` and set `capital_gains_investors_relief_share` to the proportion eligible for Investors' Relief.
  The share defaults to zero. Gains within the two limits use the unused basic rate band before other gains
  (TCGA 1992 s. 1I(4)–(6)).
- `residential_property/`: rates on UK residential property gains (TCGA 1992 ss. 1H-1I).
- `carried_interest/`: rates on carried interest gains. The CGT rate was 32% in 2025–26 (TCGA 1992 s. 1H(4B) as at
  6 April 2025). From 6 April 2026 the model uses 32% as a proxy for the Income Tax and Class 4 National Insurance
  regime (Finance Act 2026 s. 58 and Schedule 11).

The `additional_rate` files in the two schedule folders equal the higher rate in law and exist only so reforms can
mirror the income tax additional-rate band, as the main `additional_rate` does.
