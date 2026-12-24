#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty policyengine_uk/tests/policy/baseline/gov/revenue_scotland policyengine_uk/tests/policy/baseline/gov/wra -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_lbtt_ltt_lease_rent_properties.py policyengine_uk/tests/test_ltt_lbtt_expected_properties.py policyengine_uk/tests/test_sdlt_statutory_commencement_properties.py policyengine_uk/tests/test_sdlt_counted_once_properties.py policyengine_uk/tests/test_sdlt_purchase_schedules.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_sdlt_dated_schedule_properties.py policyengine_uk/tests/test_sdlt_pre_2014_properties.py policyengine_uk/tests/test_main_residence_expected_sdlt_properties.py policyengine_uk/tests/test_lbtt_additional_dwelling_rate.py policyengine_uk/tests/test_welsh_residential_ltt_rates.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/code_health/test_uprating_declarations.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
