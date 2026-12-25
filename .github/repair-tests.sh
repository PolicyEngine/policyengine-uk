#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/foster_spare_bedroom.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/work_related_requirements/uc_work_related_group.yaml policyengine_uk/tests/policy/baseline/finance/income/minimum_wage_category_birthdays.yaml policyengine_uk/tests/policy/baseline/finance/income/working_age_birthdays.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/disability_award_part_year.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_uc_earnings_thresholds.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
