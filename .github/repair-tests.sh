#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_look_3605.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
