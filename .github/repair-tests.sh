#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contracted_out_ni.py policyengine_uk/tests/test_esa_permitted_work_exact_limit.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_director_birthday.py policyengine_uk/tests/test_disable_simulated_benefits_esa_holder.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_esa_takeup_benchmark.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
