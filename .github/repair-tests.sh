#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty policyengine_uk/tests/policy/baseline/gov/revenue_scotland policyengine_uk/tests/policy/baseline/gov/wra -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_lbtt_ltt_lease_rent_properties.py policyengine_uk/tests/test_ltt_lbtt_expected_properties.py policyengine_uk/tests/test_sdlt_dated_schedule_properties.py policyengine_uk/tests/test_sdlt_statutory_commencement_properties.py policyengine_uk/tests/test_sdlt_purchase_schedules.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_sdlt_counted_once_properties.py policyengine_uk/tests/code_health/test_changelog_fragments.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
