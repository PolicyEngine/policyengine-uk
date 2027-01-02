#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_income_means_tests.py policyengine_uk/tests/test_child_disability_payment_exemption.py policyengine_uk/tests/test_council_tax_reduction_comparison_subset.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_ctr_comparison_reuse.py policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py policyengine_uk/tests/test_minimum_income_floor_2020.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_statutory_paternity_pay_income_tax_properties.py policyengine_uk/tests/test_uc_september_repair.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
