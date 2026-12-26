#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_l.py policyengine_uk/tests/test_support_for_mortgage_interest_owners.py policyengine_uk/tests/test_support_for_mortgage_interest_non_dependants.py policyengine_uk/tests/test_support_for_mortgage_interest_pence.py policyengine_uk/tests/test_support_for_mortgage_interest_is_not_income.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/code_health/test_old_national_insurance_paths_unused.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_build_metadata.py policyengine_uk/tests/code_health/test_docs_toc.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
