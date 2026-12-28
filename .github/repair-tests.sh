#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/shard_durations.toml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_childcare_critical_worker_income_limit.py policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_council_tax_reduction_prescribed_benefits_properties.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_disability_awards_open_other_rules.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_foster_children_free_hours.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_latest_data_smoke.py policyengine_uk/tests/test_social_under_occupancy.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
