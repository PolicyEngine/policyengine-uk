#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction policyengine_uk/tests/policy/baseline/gov/local_authorities/oxford/council_tax_reduction policyengine_uk/tests/policy/baseline/gov/treasury/energy_bills_rebate policyengine_uk/tests/policy/baseline/gov/treasury/household_energy_payment policyengine_uk/tests/policy/baseline/consumption/council_tax_less_benefit.yaml policyengine_uk/tests/policy/reforms/scottish_high_value_council_tax policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability_joint_tenants_and_lodgers.yaml policyengine_uk/tests/policy/baseline/consumption/rent/householder_rent_facts.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_benefit_sources.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_english_council_tax_joint_liability.py policyengine_uk/tests/test_energy_bills_rebate_council_tax_reduction_properties.py policyengine_uk/tests/test_household_energy_payment_income_measures.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_bsp_calculated.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/code_health/test_changelog_fragments.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
