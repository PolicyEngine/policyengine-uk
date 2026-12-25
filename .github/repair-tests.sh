#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/test_contributory_esa_assessed_award.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
