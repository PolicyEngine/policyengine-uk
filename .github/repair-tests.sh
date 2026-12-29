#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_company_owner_axiom_parity.py policyengine_uk/tests/test_uc_income_from_capital_properties.py policyengine_uk/tests/test_uc_legacy_closure_properties.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_property_capital_mock.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_uc_transitional_protection.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_zero_tariff_income_step.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
