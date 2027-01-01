#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_september_repair.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_pension_tax_allowance_universal_credit.py policyengine_uk/tests/test_uc_advance_repayment_properties.py policyengine_uk/tests/test_uc_company_owner_axiom_parity.py policyengine_uk/tests/test_uc_earnings_thresholds.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_lodger_child_extended_benefit_unit_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py policyengine_uk/tests/test_uc_work_allowances_before_april_2016.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
