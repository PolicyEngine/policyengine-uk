# Statutory payments

Rates and recovery rules for the statutory payments employers make: statutory sick pay (`ssp`), and the six
family payments (`family`): maternity, adoption, paternity, shared parental, parental bereavement and neonatal
care pay. One prescribed rate serves all six family payments. `recovery` holds the share of family pay employers
recover from HMRC, and the small employers' relief. No statutory sick pay has been recoverable since
6 April 2014 (SI 2014/897), apart from the coronavirus rebate of 2020 to 2022, which is not modelled. The rules are those of
Great Britain; the Employment Rights Act 2025 ss.12 and 13 and SI 2026/201 reg 6 make matching changes for
Northern Ireland, and the rest of the Northern Ireland legislation was not checked. Values before 2020-21 are not verified: the engine extends the first value backwards. After the last value, both rates rise each 6 April with the CPI growth the DWP rates use (`gov.benefit_uprating_cpi`).

These rates reach firm costs only. Household `statutory_sick_pay`, `statutory_maternity_pay` and `statutory_paternity_pay` are survey inputs uprated with CPI, and only firm variables read `gov.hmrc.statutory_payments`. A reform of `ssp.weekly_rate` or `family.prescribed_rate` changes firms' costs and leaves employees' incomes, taxes and benefits unchanged.
