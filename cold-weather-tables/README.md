# Cold Weather Payment: the official tables for each winter

For checking the regional counts in pull request #3476. Read on 25 December 2026.

- `2015-16.txt` to `2026-27.txt`: DWP's Cold Weather Payment estimates, values as published, with the address of each file. They hold the triggers and the eligible people of each weather station, and the totals for each country.
- `northern-ireland.txt`: the awards from the Department for Communities' annual reports on the Social Fund.
- `comparison.txt`: each region's count worked out again from these tables, beside the pull request's count at commit 01271c29ed. 119 of 122 agree. Three differ by 0.01: East of England 2022-23 is 2.30, South East 2022-23 is 1.52 and South East 2024-25 is 0.23.

Method: a region's count is payments divided by eligible people. A station's eligible people are divided between regions by the share of 2021 Census output areas in its postcode districts, as DWP lists them for that winter. DWP publishes no regional figures, so the split between English regions can't be checked against an official one.
