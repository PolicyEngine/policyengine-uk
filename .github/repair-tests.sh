#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_lodger_child_extended_benefit_unit_properties.py policyengine_uk/tests/test_uc_resident_parent.py policyengine_uk/tests/test_uc_uplift_deductions.py policyengine_uk/tests/test_council_tax_reduction_child_benefit_properties.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_tax_credit_boundaries.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
