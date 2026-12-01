# Savings starter rate

The annual starting-rate limit is £5,000 from 2015–16 through 2030–31.
Finance Act 2026 section 9 fixes it for the final five years. From 2031–32,
Income Tax Act 2007 section 21(3A) increases the preceding rounded limit by
the positive September CPI rise and rounds the
full amount upward to a multiple of £10. Zero or negative CPI leaves the
limit unchanged. `create_threshold_indexation.py` generates these annual
values through the economic-assumptions horizon; future CPI inputs are
forecasts or scenario assumptions.

The historical entries give the statutory limits from 2010–11 to 2014–15
under the corresponding annual model labels. Historical coverage is limited
to the amount of savings in the band. The statutory starting rate was 10%
in these years.
