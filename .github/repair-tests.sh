#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_overlap_weeks.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_carer_trading_reform.py policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
