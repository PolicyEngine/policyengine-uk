#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cost_of_living_payment_february_2023_award.py policyengine_uk/tests/test_energy_bills_rebate_council_tax_reduction_properties.py policyengine_uk/tests/test_energy_dataset_projection.py policyengine_uk/tests/test_energy_price_indices.py policyengine_uk/tests/test_import_energy_prices.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_scottish_student_ctr.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
