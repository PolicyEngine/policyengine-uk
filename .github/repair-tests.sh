#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_car_ved_reduction.py policyengine_uk/tests/test_vehicle_excise_duty_from_2015.py -k 'higher_rate_lasts or motor_caravan or without_a_figure or gets_a_figure or every_award_entry or without_an_amount or tenth_from or after_a_transfer or after_an_enhanced or earlier_year or judged_alone or electric_cars' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
