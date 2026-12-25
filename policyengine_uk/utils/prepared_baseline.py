"""Caller-owned, validated current-law baselines for local H5 inputs."""

from __future__ import annotations

import copy
from dataclasses import dataclass, fields, replace
import functools
import hashlib
from importlib import metadata, util
import os
from pathlib import Path
import threading
import types
from typing import TYPE_CHECKING

import h5py
from policyengine_core.enums import Enum
from policyengine_core.parameters import ParameterNode
from policyengine_core.variables import Variable

if TYPE_CHECKING:
    from policyengine_uk.simulation import Simulation


@dataclass(frozen=True)
class _Identity:
    dataset_path: str
    dataset_sha256: str
    model_fingerprint: str
    model_version: str
    core_version: str
    core_fingerprint: str
    baseline_class: type
    baseline_options: tuple
    capital_gains_projection: str | None
    trace: bool
    default_input_period: int
    default_calculation_period: int
    calendar_parameters: tuple[tuple[str, bool], ...] = ()


class PreparedBaseline:
    """Opaque result of ``prepare_baseline``, for the class that prepared it.

    The factory owns its current-law simulation. Consumers of the same class
    get independent clones; this object exposes no simulation or
    input-mutation interface. It belongs to the process that prepared it.
    """

    __slots__ = ("_identity", "_simulation", "_shared_code", "_lock")

    def __new__(cls, *args, **kwargs):
        raise TypeError("Use Simulation.prepare_baseline to prepare a baseline.")

    def __reduce_ex__(self, protocol):
        raise TypeError(
            "A prepared baseline cannot be copied, pickled or sent to another "
            "process. Call prepare_baseline in the process that uses it."
        )


def _invalid(reason: str) -> ValueError:
    return ValueError(
        f"Cannot use a prepared baseline: {reason}. "
        "Omit prepared_baseline to construct a fresh baseline."
    )


def _local_source(dataset) -> Path:
    if not isinstance(dataset, (str, os.PathLike)):
        raise _invalid("dataset must be an explicit local H5 path")
    source = os.fspath(dataset)
    if not isinstance(source, str) or "://" in source:
        raise _invalid("remote dataset sources are not supported")
    path = Path(source)
    # The dataset loaders choose how to read a file by this exact ending.
    if not source.endswith(".h5"):
        raise _invalid("dataset must be a local H5 path whose name ends in .h5")
    try:
        path = path.resolve(strict=True)
    except OSError as error:
        raise _invalid("local H5 dataset does not exist") from error
    if not path.is_file():
        raise _invalid("dataset must be a local H5 file")
    return path


def _require_self_contained(path: Path) -> None:
    """Refuse an H5 file that takes any of its data from another file.

    HDF5 can keep a dataset's values in another file, or link to an object in
    one. The digest covers only the named file, so it would miss a change there.
    """
    try:
        file = h5py.File(path, "r")
    except OSError as error:
        raise _invalid(f"the dataset cannot be read as an H5 file ({error})") from error
    with file:
        pending, seen = [file["/"]], set()
        while pending:
            group = pending.pop()
            address = h5py.h5o.get_info(group.id).addr
            if address in seen:
                continue
            seen.add(address)
            for name in group:
                link = group.get(name, getlink=True)
                if isinstance(link, h5py.SoftLink):
                    # Its target is in this file, or beyond an external link
                    # that this walk meets by itself.
                    continue
                where = f"{group.name.rstrip('/')}/{name}"
                if not isinstance(link, h5py.HardLink):
                    raise _outside(where, "an external link")
                item = group[name]
                if isinstance(item, h5py.Group):
                    pending.append(item)
                elif isinstance(item, h5py.Dataset):
                    if item.external:
                        raise _outside(where, "in external storage")
                    if item.is_virtual:
                        raise _outside(where, "a virtual dataset")


def _outside(where: str, kind: str) -> ValueError:
    return _invalid(
        f"{where} in the H5 file is {kind}, so its data can lie in another file; "
        "save the dataset as one self-contained file"
    )


# Files that the operating system or an editor leaves in a folder. No variable
# or parameter value is loaded from them.
_LEFTOVER_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
_LEFTOVER_ENDINGS = (".pyc", ".swp", ".swo", "~")


def _package_fingerprint(package: str) -> str:
    """SHA-256 of a package's own files, whatever its version number says.

    Leaves out what cannot change a result: tests, compiled Python, files that
    the operating system or an editor leaves behind (above) and the aggregate
    impact tool, which only measures results. Any other file counts.
    """
    spec = util.find_spec(package)
    if spec is None or not spec.origin:
        raise _invalid(f"the code identity of {package} is unavailable")
    root = Path(spec.origin).parent
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if (
            "__pycache__" in relative.parts
            or relative.parts[:1] == ("tests",)
            or relative.parts[:2] == ("utils", "aggregate_impact")
            or path.name in _LEFTOVER_NAMES
            or path.name.endswith(_LEFTOVER_ENDINGS)
            or not path.is_file()
        ):
            continue
        digest.update(relative.as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _frozen_option(name: str, value) -> tuple:
    """A copy of an option's value that compares by type and content."""
    kind = type(value)
    if value is None or kind in (bool, int, float, str, bytes):
        # repr tells 0.0 from -0.0 and lets a NaN equal itself.
        return (kind.__name__, repr(value))
    if kind in (list, tuple):
        return (kind.__name__, *(_frozen_option(name, item) for item in value))
    if kind is dict:
        return (
            "dict",
            *(
                (_frozen_option(name, key), _frozen_option(name, item))
                for key, item in value.items()
            ),
        )
    raise _invalid(
        f"the baseline option {name} is a {kind.__name__}, which cannot be compared; "
        "use None, numbers, text, or lists, tuples and dicts of them"
    )


def _frozen_options(options) -> tuple:
    if type(options) is not dict:
        raise _invalid("_baseline_options must be a dict")
    return tuple(
        (name, _frozen_option(name, options[name])) for name in sorted(options)
    )


def _calendar_parameters(names) -> tuple[tuple[str, bool], ...]:
    from policyengine_uk.tax_benefit_system import parameter_reads_calendar_years

    reads = parameter_reads_calendar_years()
    return tuple((name, bool(reads(name))) for name in names)


def _identity(
    dataset,
    trace,
    capital_gains_projection,
    baseline_class,
    baseline_options,
    names=(),
):
    # The digests cover file contents, not modification times or only the
    # subset of parameters used for uprating.
    from policyengine_uk.utils.aggregate_impact.dataset import sha256_file

    from policyengine_uk.data.capital_gains_projection import CapitalGainsProjection

    if type(trace) is not bool:
        raise _invalid("trace must be a boolean")
    if (
        capital_gains_projection is not None
        and type(capital_gains_projection) is not CapitalGainsProjection
    ):
        raise _invalid("capital_gains_projection must be a CapitalGainsProjection")
    options = _frozen_options(baseline_options)
    path = _local_source(dataset)
    _require_self_contained(path)
    return _Identity(
        dataset_path=str(path),
        dataset_sha256=sha256_file(path),
        model_fingerprint=_package_fingerprint("policyengine_uk"),
        model_version=metadata.version("policyengine-uk"),
        core_version=metadata.version("policyengine-core"),
        core_fingerprint=_package_fingerprint("policyengine_core"),
        baseline_class=baseline_class,
        baseline_options=options,
        capital_gains_projection=(
            None
            if capital_gains_projection is None
            else capital_gains_projection.fingerprint
        ),
        trace=trace,
        default_input_period=baseline_class.default_input_period,
        default_calculation_period=baseline_class.default_calculation_period,
        calendar_parameters=_calendar_parameters(names) if names else (),
    )


def _require_same(expected: _Identity, actual: _Identity) -> None:
    for field in fields(_Identity):
        if getattr(expected, field.name) != getattr(actual, field.name):
            raise _invalid(f"{field.name} does not match the prepared baseline")


def validate_prepared_baseline_request(
    prepared,
    *,
    dataset,
    situation,
    has_scenario,
    trace,
    capital_gains_projection,
    baseline_class,
    baseline_options,
) -> None:
    """Reject unsupported explicit requests before ordinary data loading."""
    if prepared is None:
        return
    if type(prepared) is not PreparedBaseline:
        raise _invalid("use the token that prepare_baseline returned")
    # A Simulation's results carry no weights and a Microsimulation's do, so a
    # token of another class would silently change what the baseline's sums mean.
    prepared_class = prepared._identity.baseline_class
    if prepared_class is not baseline_class:
        raise _invalid(
            f"it was prepared by {prepared_class.__name__}.prepare_baseline, and "
            f"this is a {baseline_class.__name__}; prepare one with "
            f"{baseline_class.__name__}.prepare_baseline"
        )
    if situation is not None:
        raise _invalid("situation inputs are not supported")
    if not has_scenario:
        raise _invalid("a scenario or reform is required")
    expected = prepared._identity
    names = tuple(name for name, _ in expected.calendar_parameters)
    _require_same(
        expected,
        _identity(
            dataset,
            trace,
            capital_gains_projection,
            baseline_class,
            baseline_options,
            names,
        ),
    )


def _require_canonical(simulation, baseline_class) -> None:
    if (
        type(simulation) is not baseline_class
        or simulation.branch_name != "default"
        or getattr(simulation, "parent_branch", None) is not None
    ):
        raise _invalid("the prepared simulation is not canonical current law")
    if (
        getattr(simulation, "_calculations_in_flight", 0)
        or getattr(simulation, "_construction_reform_state", None) is not None
        or getattr(simulation, "_external_input_change_pending", False)
        or getattr(simulation, "memory_config", None) is not None
        or getattr(simulation, "_data_storage_dir", None) is not None
    ):
        raise _invalid("the prepared simulation has unsupported pending or disk state")


def prepare_current_law_baseline(
    baseline_class, *, dataset, trace=False, capital_gains_projection=None
) -> PreparedBaseline:
    """Build and own one canonical baseline; never adopt a user simulation."""
    options = baseline_class._baseline_options
    before = _identity(
        dataset, trace, capital_gains_projection, baseline_class, options
    )
    # The caller's own path, as in ordinary construction: the loaders read the
    # name's ending, which the target of a symbolic link need not have.
    simulation = baseline_class(
        dataset=dataset,
        trace=trace,
        capital_gains_projection=capital_gains_projection,
        **options,
    )
    after = _identity(dataset, trace, capital_gains_projection, baseline_class, options)
    _require_same(before, after)
    _require_canonical_pair(simulation, baseline_class)
    # Own what the loaded system shares with the process, such as parameter
    # values that are lists, before anyone can change it.
    try:
        simulation = _independent_copy(simulation)
    except (TypeError, copy.Error) as error:
        raise _invalid(
            f"the simulation holds something that cannot be copied ({error})"
        ) from error
    names = tuple(
        sorted(
            {
                node.name
                for node in simulation.tax_benefit_system.parameters.get_descendants()
            }
        )
    )
    prepared = object.__new__(PreparedBaseline)
    prepared._identity = replace(after, calendar_parameters=_calendar_parameters(names))
    prepared._simulation = simulation
    prepared._shared_code = _shared_code(simulation)
    # A consumer's scenario may build another consumer in the same thread.
    prepared._lock = threading.RLock()
    return prepared


def _require_canonical_pair(simulation, baseline_class) -> None:
    _require_canonical(simulation, baseline_class)
    inner = getattr(simulation, "baseline", None)
    if (
        inner is None
        or inner is simulation
        or getattr(inner, "baseline", None) is not None
    ):
        raise _invalid("the current-law baseline has unsupported ancestry")
    _require_canonical(inner, baseline_class)


def _shared_code(simulation) -> dict:
    """What a clone's variables share and cannot copy: formulas and Enums."""
    state = {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        formulas = tuple(
            (
                start,
                getattr(formula, "__code__", formula),
                repr(getattr(formula, "__defaults__", None)),
                repr(getattr(formula, "__kwdefaults__", None)),
            )
            for start, formula in variable.formulas.items()
        )
        choices = getattr(variable, "possible_values", None)
        if isinstance(choices, type) and issubclass(choices, Enum):
            # Core compares stored positions with the index itself, so a type
            # that equals the same whole number can still compare otherwise.
            choices = tuple(
                (item.name, repr(item.value), type(item.index), repr(item.index))
                for item in choices
            )
        state[name] = (formulas, choices)
    return state


_CONTAINERS = (list, tuple, dict, set)


def _own_containers(values: dict, memo) -> None:
    """Replace each container among a dict's values with a copy of its own."""
    for name, value in values.items():
        if isinstance(value, _CONTAINERS):
            values[name] = copy.deepcopy(value, memo)


def _own_parameters(tree, memo):
    """A clone of a parameter tree that also owns its nested values.

    Core's clone copies every node and dated value, and shares what a metadata
    entry or a value holds, such as a list of variable names.
    """
    if id(tree) not in memo:
        clone = tree.clone()
        _own_parameter_contents(clone, memo)
        memo[id(tree)] = clone
    return memo[id(tree)]


def _own_parameter_contents(tree, memo) -> None:
    pending = [tree]
    while pending:
        # Read the instance's own attributes: a compatibility alias forwards
        # these names to its target, which this walk meets by itself.
        own = vars(pending.pop())
        _own_containers(own.get("metadata") or {}, memo)
        for point in own.get("values_list") or ():
            _own_containers(point.metadata, memo)
            if isinstance(point.value, _CONTAINERS):
                point.value = copy.deepcopy(point.value, memo)
        pending.extend((own.get("children") or {}).values())
        pending.extend(own.get("brackets") or ())


def _own_variable(variable, memo) -> None:
    """Give a cloned variable its own adds, subtracts, metadata and the rest."""
    own = vars(variable)
    for name, value in own.items():
        # Core's clone already gave the variable its own formula index, and the
        # formulas in it are functions.
        if name != "formulas" and isinstance(value, _CONTAINERS):
            own[name] = copy.deepcopy(value, memo)
    replaced = variable.baseline_variable
    if isinstance(replaced, Variable):
        if id(replaced) not in memo:
            memo[id(replaced)] = replaced.clone()
            _own_variable(memo[id(replaced)], memo)
        variable.baseline_variable = memo[id(replaced)]


def _own_system(source, clone, memo) -> None:
    """Detach what ``TaxBenefitSystem.clone`` shares with the system it copies."""
    memo[id(source)] = clone
    _own_parameter_contents(clone.parameters, memo)
    for variable in clone.variables.values():
        _own_variable(variable, memo)
    own = vars(clone)
    for name, value in own.items():
        if value is not vars(source).get(name):
            continue
        own[name] = (
            _own_parameters(value, memo)
            if isinstance(value, ParameterNode)
            else copy.deepcopy(value, memo)
        )


def _slots(cls):
    """The descriptors of what a class and its bases keep outside ``__dict__``.

    Two classes can use one name for two values, so names aren't enough."""
    for owner in cls.__mro__:
        for value in vars(owner).values():
            if isinstance(value, types.MemberDescriptorType):
                yield value


def _detached_clone(source, memo):
    clone = source.clone(clone_tax_benefit_system=True, trace=source.trace)
    memo[id(source)] = clone
    # What an attribute of the caller's own refers to must stay a part of the
    # copy, not become a second copy of that part.
    for name, population in clone.populations.items():
        original = source.populations[name]
        memo[id(original)] = population
        for variable_name, holder in population._holders.items():
            if variable_name in original._holders:
                memo[id(original._holders[variable_name])] = holder
    _own_system(source.tax_benefit_system, clone.tax_benefit_system, memo)
    for name, variable in source.tax_benefit_system.variables.items():
        memo[id(variable)] = clone.tax_benefit_system.variables[name]
    # Core's clone copies the instance dictionary only.
    for slot in _slots(type(source)):
        try:
            value = slot.__get__(source, type(source))
        except AttributeError:
            continue
        slot.__set__(clone, copy.deepcopy(value, memo))
    # Core owns holder-array, input-key, invalidation and store-history
    # copying; UK clone additionally preserves its model-input and CGT/ISA
    # provenance records. Detach whatever else native clone shares, such as
    # the dataset, only on this API's fresh clone.
    own = vars(clone)
    # A list on the class, until a simulation has one of its own.
    own.setdefault("calculated_periods", copy.copy(clone.calculated_periods))
    for name, value in own.items():
        if name != "_current_law" and value is vars(source).get(name):
            own[name] = copy.deepcopy(value, memo)
    # Native clone gives this record its own index, over the same arrays.
    if own.get("_model_values"):
        own["_model_values"] = {
            key: array.copy() for key, array in own["_model_values"].items()
        }
    for name, population in clone.populations.items():
        original = source.populations[name]
        population.ids = copy.deepcopy(original.ids, memo)
        for attribute in (
            "_members_entity_id",
            "_members_role",
            "_members_position",
            "_ordered_members_map",
        ):
            if hasattr(original, attribute):
                # Roles are canonical entity objects. Copy the array index,
                # retaining those identities, rather than deep-copying roles.
                value = getattr(original, attribute)
                if id(value) not in memo:
                    memo[id(value)] = copy.copy(value)
                setattr(population, attribute, memo[id(value)])
        # Core clones the system's variables, while existing holders can
        # still point at the old variable object. Keep metadata edits local.
        for variable_name, holder in population._holders.items():
            holder.variable = clone.tax_benefit_system.get_variable(variable_name)
    return clone


def _independent_copy(source):
    """Copy a baseline and its inner current-law copy, sharing nothing mutable.

    One memo serves both, so what the two share with each other in the source
    they share in the copy.
    """
    memo = {}
    clone = _detached_clone(source, memo)
    clone.baseline = _detached_clone(source.baseline, memo)
    return clone


def holds_prepared_baseline(construct):
    """A constructor that keeps its ``prepared_baseline`` to one thread, from
    before the first check until the simulation is built or has failed."""

    @functools.wraps(construct)
    def constructor(self, *args, prepared_baseline=None, **kwargs):
        if prepared_baseline is None:
            return construct(self, *args, **kwargs)
        kwargs["prepared_baseline"] = prepared = prepared_baseline
        if not isinstance(prepared, PreparedBaseline):
            # The constructor's own check says what is wrong with it.
            return construct(self, *args, **kwargs)
        if not prepared._lock.acquire(blocking=False):
            raise _invalid("another thread is using it now; use a token serially")
        try:
            return construct(self, *args, **kwargs)
        finally:
            prepared._lock.release()

    return constructor


def reuse_prepared_baseline(
    prepared,
    *,
    dataset,
    trace,
    capital_gains_projection,
    baseline_class,
    baseline_options,
):
    """Validate again after modifiers, then return an independent baseline."""
    validate_prepared_baseline_request(
        prepared,
        dataset=dataset,
        situation=None,
        has_scenario=True,
        trace=trace,
        capital_gains_projection=capital_gains_projection,
        baseline_class=baseline_class,
        baseline_options=baseline_options,
    )
    source = prepared._simulation
    _require_canonical_pair(source, baseline_class)
    if _shared_code(source) != prepared._shared_code:
        raise _invalid(
            "a formula or an Enum of the model was changed in memory after "
            "the preparation"
        )
    return _independent_copy(source)
