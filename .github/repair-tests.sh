#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family policyengine_uk/tests/policy/integration policyengine_uk/tests/policy/baseline/consumption/rent policyengine_uk/tests/policy/baseline/household/demographic policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_shared_non_dependant_claim_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_council_tax_reduction_claimant_family_scheme_properties.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_lha_bedroom_young_people_properties.py policyengine_uk/tests/test_memberless_group_flags.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_uc_lodger_child_extended_benefit_unit_properties.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_social_under_occupancy.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
