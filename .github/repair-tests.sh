#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_independent_students_at_parents_home.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_uc_company_owner_axiom_parity.py policyengine_uk/tests/test_uc_lcw_element.py policyengine_uk/tests/test_uc_september_findings.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
