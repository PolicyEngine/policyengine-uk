#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap_by_scheme.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_overlapping_benefits.yaml policyengine_uk/tests/policy/baseline/gov/dwp/widowed_parents_allowance.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/housing_benefit.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/claims_as_single_person.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_e.py policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_benefit_cap_reduction_applied_properties.py policyengine_uk/tests/code_health/test_benefit_cap_lists_unique.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
