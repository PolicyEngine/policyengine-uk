#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_parameter_descriptions.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_variable_units.py policyengine_uk/tests/test_variable_code_sharing.py policyengine_uk/tests/test_deterministic_variables.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
