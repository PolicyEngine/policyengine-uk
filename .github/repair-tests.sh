#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_council_tax_discount_derivation.py policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/test_pension_age_projection_invariants.py policyengine_uk/tests/test_road_fuel_volume_uprating.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_unused_annual_allowance_projection.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
