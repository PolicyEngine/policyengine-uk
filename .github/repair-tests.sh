#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_benefit_charge_parents_only.py policyengine_uk/tests/test_child_benefit_foster_children.py policyengine_uk/tests/test_child_benefit_school_leaver_routes_properties.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_legacy_capital_tariff_properties.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
