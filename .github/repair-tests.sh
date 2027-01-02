#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/income_support -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_ni.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_income_support_mixed_payments.py policyengine_uk/tests/test_income_support_mixed_age_income.py policyengine_uk/tests/test_income_support_premiums_and_spells.py policyengine_uk/tests/test_income_support_pensioner_premium.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_weekly_overlaps.py policyengine_uk/tests/test_carer_part_year.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
