#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/london_working_age_childcare_charges.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_family_premium_protected.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_local_working_age_child_amounts.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/london_working_age_earnings_disregard.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/pension_contribution_deduction_rate.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_devolved_working_age.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_f1_cases.py policyengine_uk/tests/test_london_ctr_earnings_disregard.py policyengine_uk/tests/test_council_tax_reduction_pensioner_children_tariff_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_pension_contribution_deduction_rate_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
