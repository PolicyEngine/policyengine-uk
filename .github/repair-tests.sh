#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_specified_benefits_properties.py policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_council_tax_benefit_moved_by_reform.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_uc_health_element_after_freeze.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
