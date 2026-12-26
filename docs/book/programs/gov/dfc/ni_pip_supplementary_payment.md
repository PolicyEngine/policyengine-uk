# Northern Ireland PIP supplementary payment

For a qualifying transfer under [Part 3 of SR 2016/250](https://www.legislation.gov.uk/nisr/2016/250/part/3),
enter the former weekly Disability Living Allowance (DLA) in
`pre_transfer_dla_weekly` and the original weekly Personal Independence Payment
(PIP) in `pip_at_reassessment_weekly`. Without the original award the supplement
is zero. Annual receipts can include a rate increase or only part of a year.

Each person keeps their latest award entries. Zero means missing for DLA.
For PIP, −1 means missing and zero records a nil award.

Enter `ni_pip_supplementary_payment_weeks` for each tax year. Count only
qualifying dates within one year, including any time already used under Part 2,
and through 31 March 2028. Keep both years together when exporting. A single
year can lose the earlier weeks and overstate the remaining entitlement.

A weekly loss of at least £10 qualifies. For £150.95 DLA and £139.60 PIP,
75% of the £11.35 loss is £8.5125. Discarding the fraction of a penny gives
£8.51 a week, or £221.26 for 26 weeks.
