"""Caller-owned, validated current-law baselines for local H5 inputs."""

from __future__ import annotations

import copy
from dataclasses import dataclass, fields, replace
import datetime
import enum
import functools
import gc
import hashlib
from importlib import metadata, util
import os
from pathlib import Path, PurePath
import threading
import types
from typing import TYPE_CHECKING
import weakref

import h5py
import numpy as np
from policyengine_core.entities import Entity, Role
from policyengine_core.enums import Enum
from policyengine_core.parameters import ParameterNode, ParameterNodeAtInstant
from policyengine_core.periods import Instant, Period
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
        or getattr(simulation, "memory_config", None) is not None
        or getattr(simulation, "_data_storage_dir", None) is not None
    ):
        raise _invalid("the prepared simulation has unsupported pending or disk state")
    if simulation.branches:
        # Core's clone starts without them, so a consumer would make them anew.
        raise _invalid(
            f"the prepared simulation has branches ({', '.join(simulation.branches)})"
        )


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
    # A subclass can tell an omitted argument from None, so pass what it passes.
    simulation = baseline_class(
        scenario=None,
        situation=None,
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
        memo = {}
        copied = _independent_copy(simulation, memo)
        _require_own_parts(copied, memo)
    except (TypeError, copy.Error) as error:
        raise _invalid(
            f"the simulation holds something that cannot be copied ({error})"
        ) from error
    simulation = copied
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


# What two simulations may share: the model's code, values that cannot change,
# and the entities that variables name, with their roles.
_SHARED = (
    type(None),
    str,
    int,
    float,
    bytes,
    type,
    types.FunctionType,
    types.BuiltinFunctionType,
    types.ModuleType,
    np.dtype,
    np.generic,
    datetime.date,
    enum.Enum,
    Instant,
    Period,
    PurePath,
    Entity,
    Role,
)
_PLAIN = frozenset({type(None), bool, int, float, str})
_REFERRING_CODE = (types.FunctionType, types.BuiltinFunctionType)


def _slots(cls):
    """The descriptors of what a class and its bases keep outside ``__dict__``.

    Two classes can use one name for two values, so names aren't enough."""
    for owner in cls.__mro__:
        for value in vars(owner).values():
            if isinstance(value, types.MemberDescriptorType):
                yield value


def _keep_entity(source, clone, memo) -> None:
    """A copy's roles are the model's own; its entities, its system's."""
    memo.setdefault(id(source), clone)
    for role in (source, *getattr(source, "roles", ())):
        if isinstance(role, Role):
            for each in (role, *(role.subroles or ())):
                memo[id(each)] = each


def _match(source, clone, memo) -> list:
    """Enter each part of ``source`` in ``memo``, with the same part of its clone.

    ``clone`` is what Core's own ``clone`` made. With every pair in one memo, a
    reference to any part of the source, wherever it is kept, is copied as a
    reference to that part of the clone. Returns the places in the clone that
    still hold the source's own part, as (owner, key or slot, part).
    """
    places, pending, slots = [], [(source, clone)], {}
    while pending:
        before, after = pending.pop()
        kind = type(before)
        if id(before) in memo or kind is not type(after):
            continue
        memo[id(before)] = after
        held = []
        if isinstance(before, dict):
            held.append((after, before, after))
        elif isinstance(before, list) and len(before) == len(after):
            held.append((after, dict(enumerate(before)), dict(enumerate(after))))
        if hasattr(before, "__dict__"):
            held.append((vars(after), vars(before), vars(after)))
        for owner, parts, twins in held:
            for key, part in parts.items():
                # Most parts are plain values: this test alone is the quickest.
                if type(part) in _PLAIN or key not in twins:
                    continue
                twin = twins[key]
                if isinstance(part, (Entity, Role)):
                    _keep_entity(part, twin, memo)
                elif isinstance(part, _SHARED):
                    continue
                elif twin is part:
                    places.append((owner, key, part))
                elif not isinstance(part, (tuple, frozenset, types.MethodType)):
                    pending.append((part, twin))
        # Core's clone copies the instance dictionary only.
        if kind not in slots:
            slots[kind] = tuple(_slots(kind))
        for slot in slots[kind]:
            try:
                places.append((after, slot, slot.__get__(before, kind)))
            except AttributeError:
                continue
    return places


def _independent_copy(source, memo=None):
    """Copy a baseline and its inner current-law copy, sharing nothing mutable.

    One memo serves both, so what the two share with each other in the source
    they share in the copy.
    """
    memo = {} if memo is None else memo
    clone, clone_baseline = (
        each.clone(clone_tax_benefit_system=True, trace=each.trace)
        for each in (source, source.baseline)
    )
    clone.baseline = clone_baseline
    for each in (clone, clone_baseline):
        # A list on the class, until a simulation has one of its own.
        vars(each).setdefault("calculated_periods", list(each.calculated_periods))
    places = _match(source, clone, memo)
    places += _match(source.baseline, clone_baseline, memo)
    # Core's clone of a parameter tree is much faster than a deep copy, so a
    # system's other trees are cloned before anything that may refer to them.
    for _, _, part in places:
        if (
            isinstance(part, ParameterNode)
            and part.parent is None
            and id(part) not in memo
        ):
            places += _match(part, part.clone(), memo)
    for owner, key, part in places:
        part = copy.deepcopy(part, memo)
        if isinstance(key, types.MemberDescriptorType):
            key.__set__(owner, part)
        else:
            owner[key] = part
    return clone


def _require_own_parts(clone, memo) -> None:
    """Refuse a copy that can still reach the simulation it was made from.

    ``copy.deepcopy`` keeps a function, a built-in method and a weak reference
    as they are, with whatever they refer to. A dated view of the parameters is
    copied as its values, and no longer follows them.
    """
    # The copy's own definitions: a function would keep to the original's.
    current = {
        id(variable)
        for world in (clone, clone.baseline)
        for variable in world.tax_benefit_system.variables.values()
    }
    # Core's record of what was stored when also names, weakly, the records
    # merged into it. Without a name it merges that record again.
    seen = {id(world._store_history) for world in (clone, clone.baseline)}
    pending = [(clone, False)]
    while pending:
        part, in_code = pending.pop()
        if isinstance(part, _REFERRING_CODE):
            if id(part) in seen:
                continue
            referents = [
                getattr(part, name, None)
                for name in ("__closure__", "__defaults__", "__self__")
            ]
            for name in ("__kwdefaults__", "__dict__"):
                referents += (getattr(part, name, None) or {}).values()
            in_code = True
        elif isinstance(part, _SHARED) or id(part) in seen:
            continue
        elif (
            in_code
            and isinstance(part, Variable)
            and id(memo.get(id(part))) not in current
        ):
            # A formula may call the formulas of the definition it replaced, as
            # the Universal Credit health element's does. Those are code too.
            pending += [(formula, True) for formula in part.formulas.values()]
            continue
        elif isinstance(part, (tuple, frozenset, types.CellType)):
            referents = gc.get_referents(part)
        else:
            kind = type(part).__name__
            if in_code:
                raise TypeError(f"a function that refers to a {kind}")
            if memo.get(id(part), part) is not part:
                raise TypeError(f"a reference to a {kind} that a copy would share")
            if isinstance(part, ParameterNodeAtInstant):
                raise TypeError("the parameters as read on one date")
            referents = gc.get_referents(part)
            if isinstance(part, weakref.ref):
                referents.append(part())
            elif isinstance(part, np.ndarray) and part.dtype.hasobject:
                referents += part.ravel().tolist()
        seen.add(id(part))
        pending += [(referent, in_code) for referent in referents]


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
