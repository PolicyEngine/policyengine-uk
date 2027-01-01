#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_energy_payment_liability.py policyengine_uk/tests/test_council_tax_benefit_moved_by_reform.py policyengine_uk/tests/test_council_tax_exempt_dwellings.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_council_tax_uprating.py policyengine_uk/tests/test_high_value_council_tax_surcharge_additional_home.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_owner_liable_homes.py policyengine_uk/tests/test_scottish_council_tax_no_resident_discount.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
