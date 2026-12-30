#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_overlapping_benefits.yaml policyengine_uk/tests/policy/baseline/gov/dwp/income_support_overlaps_by_week.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/carer_support_payment_overlapping_benefits.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/scottish_carer_supplement_payable_weeks.yaml policyengine_uk/tests/policy/baseline/finance/benefit/personal/carer_support_payment.yaml policyengine_uk/tests/policy/baseline/finance/benefit/couple_carer_award.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap/housing_benefit_war_widows_pension.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_weekly_overlaps.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_war_widows_pension.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_carers_allowance_supplement.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
