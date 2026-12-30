#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carer_trading_reform.py policyengine_uk/tests/test_carers_allowance_earnings_limit_properties.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_esa_permitted_work_exact_limit.py policyengine_uk/tests/test_ni_full_year_director_years.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_young_carer_grant.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
