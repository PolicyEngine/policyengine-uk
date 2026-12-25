#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/welsh_government policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers/wales_childcare_offer.yaml policyengine_uk/tests/policy/baseline/finance/income/apprentice_minimum_wage.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_j1.py policyengine_uk/tests/test_wales_childcare_offer_exact_limit.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
