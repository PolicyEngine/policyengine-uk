#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_half_penny.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_no_economic_assumptions.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_state_pension_rate_rounding.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
