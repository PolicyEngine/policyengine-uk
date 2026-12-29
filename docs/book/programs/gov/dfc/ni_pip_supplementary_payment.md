# Northern Ireland PIP supplementary payment

For a qualifying transfer under [Part 3 of SR 2016/250](https://www.legislation.gov.uk/nisr/2016/250/part/3),
enter the former weekly Disability Living Allowance (DLA) in
`pre_transfer_dla_weekly` and the original weekly Personal Independence Payment
(PIP) in `pip_at_reassessment_weekly`. Without the original award the supplement
is zero. Annual receipts can include a rate increase or only part of a year.

Each person keeps their latest award entries. Zero means missing for DLA.
For PIP, −1 means missing and zero records a nil award.

Enter `ni_pip_supplementary_payment_weeks` for each tax year. Count only
dates payable at the entered loss through 31 March 2028. The one-year clock
includes Part 2 appeal payments. Exclude those weeks, disqualifying absences,
institutional stays and custody. Stop when PIP ends or the loss drops below
£10. If a decision increases PIP, calculate weeks at the revised rate separately
using the new award. Keep both years together when exporting. A single
year can lose the earlier weeks and overstate the remaining entitlement.

Check the £10 minimum against DLA at transition without rounding. If it fails,
enter zero weeks. Use DLA immediately before termination for the amount.
For £150.95 DLA and £139.60 PIP,
75% of the £11.35 loss is £8.5125. Discarding the fraction of a penny gives
£8.51 a week, or £221.26 for 26 weeks.
