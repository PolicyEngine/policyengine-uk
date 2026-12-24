#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax/high_value_council_tax_surcharge.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax/high_value_council_tax_surcharge_additional_home.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax/high_value_council_tax_surcharge_deferral.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/excise_integration.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/gambling_duty/integration.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/private_school_vat.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_high_value_council_tax_surcharge_additional_home.py policyengine_uk/tests/test_zz_look.py policyengine_uk/tests/test_high_value_council_tax_surcharge_deferral.py policyengine_uk/tests/test_high_value_council_tax_surcharge_liability.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_partition.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
