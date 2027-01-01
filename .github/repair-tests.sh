#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_maternity_pay_paid_once.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_scottish_high_value_council_tax_thresholds.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_uc_responsible_carer_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
