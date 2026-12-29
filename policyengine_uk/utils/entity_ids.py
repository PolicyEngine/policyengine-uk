"""Entity identifiers a simulation can store exactly.

A simulation built from data keeps each identifier column in two places. The
populations hold the entity structure (``ids`` and ``members_entity_id``),
taken from the arrays ``build_from_ids`` is given. The variables in
``ENTITY_ID_VARIABLES`` hold the same identifiers as stored values, and those
are what ``calculate``, ``to_input_dataframe`` and
``UKSingleYearDataset.from_simulation`` return. ``Simulation.build_from_dataset``
rebuilds the entities from that last export.

policyengine-core casts a stored value to its variable's dtype with ``astype``
(``Holder._to_array``). That cast wraps an integer outside the dtype's range
and drops the fraction of a float, both without an error. ``check_entity_ids``
warns about such identifiers when the entities are built. The check itself
does not refuse them, but core may reject memberships that name no declared
group. Populations keep the declared entity identifiers. From core 3.33.7 a
membership must equal a declared identifier; older cores join memberships to
groups by rank. Data builds that number clones past the range (by adding
multiples of a power of ten to every identifier) load them today.

``Simulation.build_from_ids`` checks the identity contract
(``policyengine_uk.data.entity_contract``) first. It refuses an identifier
that is not a whole number, repeats, links to no group, or becomes another
identifier in 32 bits, so it warns here only about an identifier outside the
range that stays distinct.
"""

import warnings

import numpy as np
from policyengine_core.variables import Variable

# The variables that store the identifier columns ``build_from_ids`` takes, in
# the order it takes them.
ENTITY_ID_VARIABLES = (
    "person_id",
    "person_benunit_id",
    "person_household_id",
    "benunit_id",
    "household_id",
)

# The variable that stores the identifiers of firms, the optional root
# population ``build_from_ids`` takes as ``firm_id``. Kept apart from
# ``ENTITY_ID_VARIABLES``: firms have no members, and a dataset need not have
# any.
FIRM_ID_VARIABLE = "firm_id"


class EntityIdWarning(UserWarning):
    """An identifier changes when the simulation stores it."""


def check_entity_ids(variable: Variable, values) -> bool:
    """Warn if ``variable`` cannot store ``values`` exactly.

    Integer and float arrays are checked against an integer variable, and so
    are object arrays of Python integers and floats, such as a pandas column
    that mixes them. Anything else (text, ``Decimal`` values, integers too
    large for 64 bits, nested arrays) is left to policyengine-core's own
    conversion when it stores the values, which may truncate or reject them.

    Args:
        variable: The variable that will store the identifiers.
        values: The identifiers, one per record.

    Returns:
        Whether every value is stored exactly. A ``False`` result comes with
        an ``EntityIdWarning``.
    """
    values = np.asarray(values)
    if values.dtype.kind == "O":
        # Python integers and floats in an object array take the NumPy type
        # that holds them all; core's ``astype`` would otherwise truncate a
        # float. Cells NumPy cannot line up, such as nested arrays, are left
        # to core.
        try:
            values = np.array(values.tolist())
        except (TypeError, ValueError):
            return True
    if values.size == 0 or values.dtype.kind not in "iuf":
        return True
    if not np.issubdtype(variable.dtype, np.integer):
        return True
    if values.dtype.kind == "f":
        whole = np.isfinite(values) & (values == np.trunc(values))
        if not whole.all():
            warnings.warn(
                f"{variable.name} should hold whole numbers, but "
                f"{int((~whole).sum())} of its {values.size} values do not (the "
                f"first is {values[~whole][0]}). Storing them as "
                f"{np.dtype(variable.dtype).name} would change their values.",
                EntityIdWarning,
                stacklevel=3,
            )
            return False
    # Python integers compare exactly. A float32 or unsigned 64-bit bound does
    # not compare exactly with a NumPy integer limit.
    lowest, highest = int(values.min()), int(values.max())
    limits = np.iinfo(variable.dtype)
    if lowest < limits.min or highest > limits.max:
        warnings.warn(
            f"{variable.name} ranges from {lowest} to {highest}, but the "
            f"simulation stores it as {np.dtype(variable.dtype).name}, which "
            f"holds whole numbers from {limits.min} to {limits.max}. The "
            f"{variable.name} values it returns will differ from the ones "
            "given, and so may anything rebuilt from them. Renumber the "
            "identifiers to fit that range.",
            EntityIdWarning,
            stacklevel=3,
        )
        return False
    return True
