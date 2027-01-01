#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_child_benefit_after_leaving_ends.py policyengine_uk/tests/test_child_benefit_foster_children.py policyengine_uk/tests/test_council_tax_reduction_child_benefit_properties.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_employer_ni_zero_rates.py policyengine_uk/tests/test_ni_class_2.py policyengine_uk/tests/test_ni_class_4_properties.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_ni_rent_claims.py policyengine_uk/tests/test_ni_tenant_counts.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
