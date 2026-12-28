"""Throwaway: what two tests of test_adopted_populations_export.py notice.

Made-up people only. Not for merging.
"""

import importlib.util
import traceback
import types
from pathlib import Path

import numpy as np
import pytest

import policyengine_uk.simulation as uk_simulation
from policyengine_uk.utils import supplied_inputs

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

TESTS = Path(__file__).parent
SOURCE = (TESTS / "test_adopted_populations_export.py").read_text()
YEAR_READ = 2023
REPORT = "state_pension_reported"
AGE_TEST = "test_a_change_to_a_column_the_donor_reads_does_not_reach_the_other"
NAMES_TEST = "test_a_simulation_whose_reform_adds_a_variable_takes_other_populations"

OLD_AGE = """\
    donor.get_holder("age").get_array(DATA_YEAR)[0] = 40
"""
AGE = {
    "as it is": OLD_AGE,
    "set_input": """\
    ages = donor.get_holder("age").get_array(DATA_YEAR).copy()
    ages[0] = 40
    donor.set_input("age", DATA_YEAR, ages)
""",
    "shares_memory, holders read": """\
    assert not np.shares_memory(
        recipient.get_holder("age").get_array(DATA_YEAR),
        donor.get_holder("age").get_array(DATA_YEAR),
    )
""",
    "shares_memory, as stored": """\
    # The ages are whole numbers in the table, so the donor holds an array of its
    # own for them. Compare what each stores: reading it could make a copy.
    age = ("person", "age", f"default:{DATA_YEAR}")
    assert not np.shares_memory(arrays(recipient)[age], arrays(donor)[age])
""",
}

OLD_NAMES = """\
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient = pensioner(2, GDP_PER_HEAD, reform=AddVariable)
    assert "made_up_amount" in recipient.tax_benefit_system.variables
    recipient.build_from_populations(donor.populations)
    # The health element is the model's own (above).
    assert set(donor.input_variables) - set(recipient.input_variables) == {
        "uc_LCWRA_element"
    }
    assert set(recipient.input_variables) < set(donor.input_variables)
"""
NAMES = {
    "as it is": OLD_NAMES,
    "equal": """\
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient = pensioner(2, GDP_PER_HEAD, reform=AddVariable)
    assert "made_up_amount" in recipient.tax_benefit_system.variables
    recipient.build_from_populations(donor.populations)
    assert set(recipient.input_variables) == set(donor.input_variables)
""",
    "model's own": """\
    class StoreAmount(Reform):
        def apply(self):
            set_model_value(
                self.simulation, "adjusted_net_income", DATA_YEAR, [50_000]
            )

    donor = pensioner(
        1,
        OBR_SAVINGS_INCOME_2022_2025,
        reform=StoreAmount,
        state_pension_reported=5_967.0,
    )
    recipient = pensioner(2, GDP_PER_HEAD, reform=AddVariable)
    assert "made_up_amount" in recipient.tax_benefit_system.variables
    recipient.build_from_populations(donor.populations)
    # The donor also lists the amount its reform stored, which nobody entered.
    assert set(donor.input_variables) - set(recipient.input_variables) == {
        "adjusted_net_income"
    }
    assert set(recipient.input_variables) < set(donor.input_variables)
    assert recipient._user_input_keys == donor._user_input_keys
""",
}


def module(old="", new=""):
    """The existing test file, with one passage replaced, as a module."""
    assert not old or SOURCE.count(old) == 1
    made = types.ModuleType("adopted_populations_read")
    made.__file__ = str(TESTS / "test_adopted_populations_export.py")
    source = SOURCE.replace(old, new)
    made.lines = source.splitlines()
    exec(compile(source, made.__file__, "exec"), made.__dict__)
    return made


def outcome(function, *args, **kwargs):
    """Passes, or the source line of the assertion that failed."""
    try:
        function(*args, **kwargs)
    except Exception as error:
        lines = function.__globals__["lines"]
        *_, last = [
            entry
            for entry in traceback.extract_tb(error.__traceback__)
            if entry.filename == function.__globals__["__file__"]
        ]
        return f"{type(error).__name__} at: {lines[last.lineno - 1].strip()}"
    return "passes"


def share_age(patch, eager):
    own = supplied_inputs._own_arrays

    def planted(holder):
        if holder.variable.name != "age":
            own(holder)
        elif eager:
            holder._memory_storage.__dict__.pop("_shared", None)

    patch.setattr(supplied_inputs, "_own_arrays", planted)


def change_names(patch, change):
    names = uk_simulation.Simulation._adopted_input_names
    patch.setattr(
        uk_simulation.Simulation,
        "_adopted_input_names",
        lambda self, donor: change(names(self, donor)),
    )


def drop_name(patch):
    change_names(patch, lambda names: [n for n in names if n != REPORT])


def gain_name(patch):
    change_names(patch, lambda names: [*names, "hours_worked"])


def drop_value(patch):
    copy = uk_simulation.copy_other_populations

    def planted(simulation, populations):
        result, adopted = copy(simulation, populations)
        if adopted:
            result["person"]._holders.pop(REPORT, None)
            adopted = [a for a in adopted if a[0].variable.name != REPORT]
        return result, adopted

    patch.setattr(uk_simulation, "copy_other_populations", planted)


def gain_value(patch):
    adopt = uk_simulation.Simulation._adopt_data_records

    def planted(self, donor):
        adopt(self, donor)
        self.set_input("hours_worked", YEAR_READ, [520])

    patch.setattr(uk_simulation.Simulation, "_adopt_data_records", planted)


def model_values_listed(patch):
    names = uk_simulation.Simulation._adopted_input_names

    def planted(self, donor):
        kept, self._model_values = self._model_values, {}
        try:
            return names(self, donor)
        finally:
            self._model_values = kept

    patch.setattr(uk_simulation.Simulation, "_adopted_input_names", planted)


AGE_PLANTS = {
    "none": lambda patch: None,
    "age shared until read": lambda patch: share_age(patch, False),
    "age shared for good": lambda patch: share_age(patch, True),
}
NAME_PLANTS = {
    "none": lambda patch: None,
    "drops a name": drop_name,
    "gains a name": gain_name,
    "drops a value": drop_value,
    "gains a value": gain_value,
    "lists model values": model_values_listed,
}


def matrix(old, versions, test, plants):
    found = {}
    for version, new in versions.items():
        for plant, apply in plants.items():
            with pytest.MonkeyPatch.context() as patch:
                apply(patch)
                found[version, plant] = outcome(getattr(module(old, new), test))
    return found


def show(title, lines):
    pytest.fail("\n".join([f"REPORT {title}", *lines]), pytrace=False)


def caught(found, version):
    return {
        plant
        for (name, plant), result in found.items()
        if name == version and result != "passes"
    }


def test_age_versions():
    found = matrix(OLD_AGE, AGE, AGE_TEST, AGE_PLANTS)
    both = {"age shared until read", "age shared for good"}
    if (
        caught(found, "as it is") != both
        or caught(found, "set_input")
        or caught(found, "shares_memory, holders read") != {"age shared for good"}
        or caught(found, "shares_memory, as stored") != both
    ):
        show("age", [f"{key}: {result}" for key, result in found.items()])


def test_names_versions():
    found = matrix(OLD_NAMES, NAMES, NAMES_TEST, NAME_PLANTS)
    faults = set(NAME_PLANTS) - {"none"}
    if (
        caught(found, "as it is") != set(NAME_PLANTS)
        or caught(found, "equal") != faults - {"gains a value", "lists model values"}
        or caught(found, "model's own") != faults
    ):
        show("names", [f"{key}: {result}" for key, result in found.items()])


def test_report_lines():
    """The line of each proposal that catches each planted fault."""
    found = {
        **matrix(
            OLD_AGE, {"age": AGE["shares_memory, as stored"]}, AGE_TEST, AGE_PLANTS
        ),
        **matrix(OLD_NAMES, {"names": NAMES["model's own"]}, NAMES_TEST, NAME_PLANTS),
    }
    show("lines", [f"{key}: {result}" for key, result in found.items()])


def test_the_health_element_of_the_people_taken():
    """Both simulations work out the same element, and list it only if entered."""
    kit = module()
    for entered in (False, True):
        columns = {"uc_limited_capability_for_WRA": True, "age": 40}
        donor = kit.pensioner(1, kit.OBR_SAVINGS_INCOME_2022_2025, **columns)
        if entered:
            dataset = donor.dataset[YEAR_READ].copy()
            dataset.benunit["uc_LCWRA_element"] = 1_200.0
            donor = uk_simulation.Simulation(dataset=dataset)
        recipient = kit.pensioner(2, kit.GDP_PER_HEAD)
        recipient.build_from_populations(donor.populations)
        for each in (donor, recipient):
            assert ("uc_LCWRA_element" in each.input_variables) == entered
        amounts = [
            kit.value(each, "uc_LCWRA_element", 2026) for each in (donor, recipient)
        ]
        assert amounts[0] == amounts[1] > 0


def test_the_rule_on_cached_arrays_allows_the_new_lines():
    path = TESTS / "code_health" / "test_cached_arrays_not_written_in_place.py"
    spec = importlib.util.spec_from_file_location("cached_arrays_rule", path)
    rule = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rule)
    assert len(rule.scan_source(SOURCE)) == 1
    for new in AGE.values():
        found = rule.scan_source(SOURCE.replace(OLD_AGE, new))
        assert len(found) == (new == OLD_AGE)
