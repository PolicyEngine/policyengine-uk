#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_scottish_carer_spells.py policyengine_uk/tests/test_carer_trading_reform.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_scottish_high_value_council_tax_thresholds.py policyengine_uk/tests/test_tax_band_scottish_properties.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
