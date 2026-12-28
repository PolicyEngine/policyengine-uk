"""Throwaway: what two tests of test_adopted_populations_export.py notice.

Made-up people only. Not for merging.
"""

import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pytest
from policyengine_core.periods import YEAR
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

import policyengine_uk.simulation as uk_simulation
from policyengine_uk.entities import Person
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
    exec(compile(SOURCE.replace(old, new), made.__file__, "exec"), made.__dict__)
    return made


def outcome(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except AssertionError as error:
        return "FAILS " + " ".join(str(error).split())[:90]
    except Exception as error:
        return f"FAILS {type(error).__name__} {error}"[:90]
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


def test_report_age_versions():
    found = matrix(OLD_AGE, AGE, AGE_TEST, AGE_PLANTS)
    show("age", [f"{key}: {result}" for key, result in found.items()])


def test_report_names_versions():
    found = matrix(OLD_NAMES, NAMES, NAMES_TEST, NAME_PLANTS)
    show("names", [f"{key}: {result}" for key, result in found.items()])


def test_report_inputs(monkeypatch):
    """Each name that the donor and the recipient list, and what stored it."""
    stored = {}
    set_input = uk_simulation.Simulation.set_input

    def recorded(self, name, period, value):
        frame = sys._getframe(1)
        while frame.f_code.co_name in ("set_input", "recorded", "set_model_value"):
            frame = frame.f_back
        where = f"{Path(frame.f_code.co_filename).name}:{frame.f_code.co_name}"
        stored.setdefault(id(self), {}).setdefault(name, set()).add(where)
        return set_input(self, name, period, value)

    monkeypatch.setattr(uk_simulation.Simulation, "set_input", recorded)
    kit = module()

    class made_up_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Made-up amount"

    class AddVariable(Reform):
        def apply(self):
            self.add_variable(made_up_amount)

    rule = kit.OBR_SAVINGS_INCOME_2022_2025
    donor = kit.pensioner(1, rule, state_pension_reported=5_967.0)
    recipient = kit.pensioner(2, kit.GDP_PER_HEAD, reform=AddVariable)
    own = set(recipient.input_variables)
    recipient.build_from_populations(donor.populations)
    models = {key[0] for key in getattr(donor, "_model_values", None) or {}}
    keyed = {key[0] for key in donor._user_input_keys}
    lines = [
        f"recipient before adoption, not donor: {own - set(donor.input_variables)}"
    ]
    for name in sorted(set(donor.input_variables) | set(recipient.input_variables)):
        holder = donor.get_holder(name)
        years = [str(period) for period in holder.get_known_periods()]
        lines.append(
            f"{name} | donor {name in donor.input_variables} | recipient "
            f"{name in recipient.input_variables} | "
            f"{'model value' if name in models else 'input' if name in keyed else 'calculated'}"
            f" | {min(years)}-{max(years)} | "
            f"{sorted(stored[id(donor)].get(name, ['-']))}"
        )
    show("inputs", lines)


def expanded(function):
    """The argument sets of a test's parametrize marks."""
    marks = [m for m in getattr(function, "pytestmark", []) if m.name == "parametrize"]
    if not marks:
        return [{}]
    names = marks[0].args[0]
    names = [n.strip() for n in names.split(",")] if isinstance(names, str) else names
    return [
        dict(zip(names, values if len(names) > 1 else [values]))
        for values in marks[0].args[1]
    ]


def test_report_who_notices_model_values_listed():
    """Every test of the file, as it is, with model values listed as inputs."""
    kit, changed = module(), []
    functions = [f for n, f in vars(kit).items() if n.startswith("test_")]
    for function in functions:
        for arguments in expanded(function):
            results = []
            for plant in (lambda patch: None, model_values_listed):
                with pytest.MonkeyPatch.context() as patch:
                    plant(patch)
                    given = dict(arguments)
                    if (
                        "monkeypatch"
                        in function.__code__.co_varnames[
                            : function.__code__.co_argcount
                        ]
                    ):
                        given["monkeypatch"] = patch
                    results.append(outcome(function, **given))
            if results != ["passes", "passes"]:
                changed.append(f"{function.__name__} {arguments}: {results}")
    show(f"noticed, of {len(functions)} tests", changed)


def test_the_added_variable_can_be_entered_and_read_after_adoption():
    kit = module()

    class made_up_amount(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Made-up amount"

    class AddVariable(Reform):
        def apply(self):
            self.add_variable(made_up_amount)

    donor = kit.pensioner(1, kit.OBR_SAVINGS_INCOME_2022_2025)
    recipient = kit.pensioner(2, kit.GDP_PER_HEAD, reform=AddVariable)
    recipient.build_from_populations(donor.populations)
    assert "made_up_amount" in recipient.tax_benefit_system.variables
    assert "made_up_amount" not in donor.tax_benefit_system.variables
    assert kit.value(recipient, "made_up_amount", YEAR_READ) == 0
    recipient.set_input("made_up_amount", YEAR_READ, [123])
    assert kit.value(recipient, "made_up_amount", YEAR_READ) == 123
    assert ("made_up_amount", "default") in {
        key[:2] for key in recipient._user_input_keys
    }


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
