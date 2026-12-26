#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dft/vehicle_excise_duty policyengine_uk/tests/policy/baseline/gov/hmrc/excise_integration.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_u.py policyengine_uk/tests/test_vehicle_excise_duty_from_2015.py policyengine_uk/tests/test_vehicle_excise_duty_from_april_2027.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/code_health/test_old_national_insurance_paths_unused.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
