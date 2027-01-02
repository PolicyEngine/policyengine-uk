#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_esa_income_abolition_properties.py policyengine_uk/tests/test_guardians_allowance_part_year.py policyengine_uk/tests/test_housing_benefit_segment_masks.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_tax_credit_childcare_disability.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_uc_deduction_flag_properties.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_winter_heating_payment_properties.py policyengine_uk/tests/test_wtc_disabled_worker.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
