#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty/corporate_sdlt.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_probe.py policyengine_uk/tests/test_council_tax_uprating.py policyengine_uk/tests/test_energy_dataset_projection.py policyengine_uk/tests/test_corporate_receipts_statistics.py policyengine_uk/tests/test_corporate_land_value.py policyengine_uk/tests/test_sdlt_counted_once_properties.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_weighted_incidence.py policyengine_uk/tests/test_childcare_grant_projection.py policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/test_variable_units.py policyengine_uk/tests/test_excise_quantity_projection.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
