#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_uc_award_length.py policyengine_uk/tests/test_uc_company_override_properties.py policyengine_uk/tests/test_uc_disabled_child_months.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_uc_september_findings.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py policyengine_uk/tests/test_uc_work_allowances_before_april_2016.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
