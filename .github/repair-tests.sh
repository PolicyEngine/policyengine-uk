#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/UC_maximum_amount.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/claims_as_single_person.yaml policyengine_uk/tests/policy/baseline/gov/dfe/extended_childcare_entitlement/extended_childcare_entitlement_work_condition.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_cared_for_person.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_overlapping_benefits.yaml policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/uc_initial_transitional_element.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/oxford/council_tax_reduction/oxford_council_tax_reduction_2025_26.yaml policyengine_uk/tests/policy/baseline/household/demographic/uc_carer_element_carer_test.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_uc_carer_element_order.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
