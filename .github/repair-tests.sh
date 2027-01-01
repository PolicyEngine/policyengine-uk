#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_ni_pip_actual_rates.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_income_tax_limits_after_freeze.py policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_ni_parameter_scales.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
