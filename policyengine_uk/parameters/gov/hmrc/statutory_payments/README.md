# Statutory payments

Rates and recovery rules for the statutory payments employers make: statutory sick pay (`ssp`), and the six
family payments (`family`): maternity, adoption, paternity, shared parental, parental bereavement and neonatal
care pay. `family.prescribed_rate` is the prescribed rate of maternity pay and `family.prescribed_rate_other` that of the other five: the amounts are the same, but in 2026 the other five changed a day later. `recovery` holds the share of family pay employers
recover from HMRC, and the small employers' relief. No statutory sick pay has been recoverable since
6 April 2014 (SI 2014/897), apart from the coronavirus rebate of 2020 to 2022, which is not modelled. The rules are those of
Great Britain, except that for a Northern Ireland firm neonatal care pay is off (`family.in_force.sncp_northern_ireland`) and parental bereavement pay is off before 6 April 2022 (`family.in_force.spbp_northern_ireland`); the Employment Rights Act 2025 ss.12 and 13 and SI 2026/201 reg 6 make matching changes for
Northern Ireland. Parental bereavement pay there has needed no minimum service since 6 April 2026 (SR 2026/74 reg 2). The rest of the Northern Ireland legislation was not checked. The rates start in 2015-16, the first year the firm model covers. After the last value, both rates rise each 6 April with the CPI growth the DWP rates use (`gov.benefit_uprating_cpi`).

These rates reach firm costs only. Household `statutory_sick_pay`, `statutory_maternity_pay` and `statutory_paternity_pay` are survey inputs uprated with CPI, and only firm variables read `gov.hmrc.statutory_payments`. A reform of `ssp.weekly_rate`, `family.prescribed_rate` or `family.prescribed_rate_other` changes firms' costs and leaves employees' incomes, taxes and benefits unchanged.
