#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/uc_shared_non_dependant_claim.yaml policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_memberless_group_flags.py policyengine_uk/tests/test_uc_shared_non_dependant_claim_properties.py policyengine_uk/tests/test_uc_housing_18_to_21.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_boarder_lodger_rent_properties.py policyengine_uk/tests/test_contributed_rent_increase.py policyengine_uk/tests/test_householder_rent_facts_data.py policyengine_uk/tests/test_housing_benefit_foster_gap_migration.py policyengine_uk/tests/test_housing_benefit_lha_bedroom_dates.py policyengine_uk/tests/test_housing_benefit_unused_bedrooms.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_warning_filters.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
