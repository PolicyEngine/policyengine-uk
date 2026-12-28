#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_council_tax_reduction_maintenance_wpa.py policyengine_uk/tests/test_capital_valuation_properties.py policyengine_uk/tests/test_childcare_funding_rates.py policyengine_uk/tests/test_entered_directly_lifecycle.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_isa_balances.py policyengine_uk/tests/test_legacy_closure_scope.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_pension_credit_young_person_income_support.py policyengine_uk/tests/test_removed_unread_benefit_disregard_parameters.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
