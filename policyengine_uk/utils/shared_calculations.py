"""Calculations with replaced inputs that the formulas of a simulation share.

The means tests ask what a person's income tax would be without earnings, or
without the income they leave out. Each question is answered on a branch of
the simulation with those inputs replaced, and several formulas ask for
different results of the same replacement: the tax itself, the part of it on
rent from a lodger, the part on income a test does not count. So a simulation
keeps the branch, and a later question about the same inputs reads the values
already worked out there.

A simulation forgets these branches when anything they were worked out from
may have changed: when an input is stored or deleted, its calculated values
are dropped or its people replaced (see the callers of
``forget_shared_calculations``). As with calculated values, an edit to its
parameters in place, or a value written over an input with core's
``Holder.put_in_cache``, counts only once ``drop_computed_arrays`` or
``reset_calculations`` is called. Core's own simulation, which its YAML test
runner builds, does not tell when its inputs change, so it keeps no branch.

Core's ``get_memory_usage`` and ``count_calculations`` look at a simulation's
branches, and so leave out those it keeps here between uses.
"""

from contextlib import contextmanager
from hashlib import blake2b

import numpy as np

from policyengine_uk.utils.compared_choices import (
    COUNTERFACTUAL,
    choice_to_keep,
    keep_compared_choice,
)
from policyengine_uk.utils.household_subset import (
    SHARED_CALCULATIONS,
    WHOLE_POPULATION,
    household_subset,
    release_branch,
)


class SharedCalculations(dict):
    """The branches a simulation keeps, by what each was made from (_key).

    A copy or pickle of the simulation starts with none.
    """

    def __reduce__(self):
        return SharedCalculations, ()


@contextmanager
def shared_calculation(
    simulation, period, inputs, recalculate=(), keep_choices=(), households=None
):
    """A branch of ``simulation`` with ``inputs`` replaced in ``period``.

    The branch keeps the simulation's other inputs, except those of the
    variables in ``recalculate``, which it calculates from the new inputs. It
    also keeps each choice in ``keep_choices`` that the model is comparing
    (see ``keep_compared_choice``). It is the one made before for the same
    replacement, where the simulation still keeps it. While in use it is one
    of the simulation's branches, and nothing else can use or release it.
    Later callers read what this one leaves on it, so its arrays must not be
    edited. A branch whose inputs the caller changes is not kept.

    ``households`` is true for the people whose households the branch must
    hold, and None for everyone. Where it leaves a household out, a new branch
    holds only those households (``household_subset``), and its people are at
    the positions it records under ``WHOLE_POPULATION``. Only a caller that
    names households is given a kept branch that holds some of them: a caller
    passes them only where the inputs decide which households they are, and
    the inputs make the key.
    """
    kept = simulation.__dict__.setdefault(SHARED_CALCULATIONS, SharedCalculations())
    key = _key(simulation, period, inputs, recalculate, keep_choices)
    branch = kept.pop(key, None)
    if branch is not None and (
        # A caller has since made a branch of its own with this name.
        branch.branch_name in simulation.branches
        or (households is None and _holds_some_households(simulation, branch))
    ):
        release_branch(branch)
        branch = None
    leaves_some_out = (
        households is not None
        and not simulation.populations["household"].any(households).all()
    )
    if branch is None and leaves_some_out:
        with household_subset(
            simulation, "means_test_changed_households", households
        ) as subset:
            if subset.simulation is simulation:
                # No subset can be made (see household_subset).
                with _calculation(
                    simulation,
                    kept,
                    key,
                    None,
                    period,
                    inputs,
                    recalculate,
                    keep_choices,
                ) as whole:
                    yield whole
                return
            taken = {
                variable: subset.take(values) for variable, values in inputs.items()
            }
            with shared_calculation(
                subset.simulation, period, taken, recalculate, keep_choices
            ) as some:
                yield some
            # The simulation keeps others in a new dictionary, or none, if it
            # forgot its calculations while this one ran.
            if simulation.__dict__.get(SHARED_CALCULATIONS) is kept:
                keep_on_simulation(simulation, key, subset, some)
        return
    with _calculation(
        simulation, kept, key, branch, period, inputs, recalculate, keep_choices
    ) as branch:
        yield branch


@contextmanager
def _calculation(
    simulation, kept, key, branch, period, inputs, recalculate, keep_choices
):
    """``branch``, kept under ``key`` in ``kept``, or a new branch of
    ``simulation`` with the replaced inputs where it is None, in use while the
    block runs (see ``shared_calculation``)."""
    new = branch is None
    if new:
        branch = simulation.get_branch(_unused_name(simulation, kept))
    elif not simulation.read_only:
        simulation.branches[branch.branch_name] = branch
    reusable = False
    try:
        if new:
            setattr(branch, COUNTERFACTUAL, True)
            branch.drop_computed_arrays()
            for variable in keep_choices:
                keep_compared_choice(branch, variable)
            for variable in recalculate:
                branch.delete_arrays(variable, period)
            for variable, values in inputs.items():
                # Core may retain the array. Keep its contents in sync with
                # the key even if the caller reuses its buffer.
                branch.set_input(variable, period, np.asanyarray(values).copy())
        record = branch._user_input_keys
        # None on core's own simulation, whose record is a plain set.
        changes = getattr(record, "changes", None)
        yield branch
        reusable = (
            changes is not None
            and branch._user_input_keys is record
            and record.changes == changes
        )
    finally:
        simulation.branches.pop(branch.branch_name, None)
        # The simulation keeps others in a new dictionary, or none, if it forgot
        # its calculations while this one ran.
        if reusable and simulation.__dict__.get(SHARED_CALCULATIONS) is kept:
            _keep(kept, key, branch)
        else:
            release_branch(branch)


def keep_on_simulation(simulation, key, subset, branch) -> None:
    """Keep ``branch`` on ``simulation`` under ``key``, where ``subset``'s
    simulation (a household subset, see ``household_subset``) keeps it.

    The subset's simulation and what it keeps are released when its block
    ends. The branch moves to the simulation's kept branches first, with the
    restricted current-law copy that it reads (``keep_baselines``). Nothing
    moves where the simulation keeps no branches: it forgot them since.
    """
    kept = simulation.__dict__.get(SHARED_CALCULATIONS)
    if kept is None:
        return
    cache = getattr(subset.simulation, SHARED_CALCULATIONS, {})
    for slot, saved in list(cache.items()):
        if saved is branch:
            _keep(kept, key, cache.pop(slot))
            subset.keep_baselines = True


def _holds_some_households(simulation, branch) -> bool:
    """Whether ``branch`` holds only some of ``simulation``'s households."""
    whole = getattr(branch, WHOLE_POPULATION, None)
    return whole is not None and whole[0] is simulation


def forget_shared_calculations(simulation) -> None:
    """Release the branches ``simulation`` keeps for its formulas to share."""
    # Only stores and deletions after the construction snapshot can be
    # household edits. Copies inherit this flag even before a first calculation.
    if "_built_inputs" in simulation.__dict__:
        simulation._inputs_may_differ = True
    for branch in simulation.__dict__.pop(SHARED_CALCULATIONS, {}).values():
        release_branch(branch)


def _keep(kept, key, branch) -> None:
    """Keep ``branch`` for later questions about the same inputs.

    Its own formulas' branches have served their purpose, since it holds what
    they gave. So have those kept for another period or trace: a simulation of
    many years keeps one year's, and an ended trace is not asked again.
    """
    forget_shared_calculations(branch)
    for other in list(kept):
        if other == key or other[:2] != key[:2]:
            release_branch(kept.pop(other))
    kept[key] = branch


def _key(simulation, period, inputs, recalculate, keep_choices):
    """What tells one replacement from another, with the simulation as it is.

    A variable to recalculate counts only where the simulation holds an input
    for it. Every branch drops the values the simulation calculated. A choice
    to keep counts only in a simulation that compares it, which records that
    before it calculates anything. A trace, or a record of dependencies, has a
    tracer that the branches made while it runs share, so it needs branches of
    its own to see their calculations.
    """
    supplied = {variable for variable, _, _ in simulation._user_input_keys or ()}
    return (
        period,
        simulation.tracer if simulation.trace else None,
        frozenset(supplied.intersection(recalculate)),
        frozenset(name for name in keep_choices if choice_to_keep(simulation, name)),
        frozenset((variable, _digest(values)) for variable, values in inputs.items()),
    )


def _digest(values):
    """The type, shape, bits and mask of an array of amounts."""
    values = np.asanyarray(values)
    bits = blake2b(np.ma.getdata(values).tobytes())
    bits.update(np.ma.getmaskarray(values).tobytes())
    return values.dtype.str, values.shape, bits.digest()


def _unused_name(simulation, kept) -> str:
    """A branch name no other branch in use or kept has.

    Core uses the name in the names of the files it stores arrays in. An
    ancestor's name could hide a nearer replacement of the same input.
    """
    used = {branch.branch_name for branch in kept.values()}
    used.update(simulation.branches, simulation._get_visible_branch_names())
    name = "means_test_adjusted_inputs"
    while name in used:
        name += "_"
    return name
