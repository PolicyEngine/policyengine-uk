"""One tax-benefit system for test modules that only read it.

A test module that builds a system when it is imported keeps it alive for the
whole pytest worker, and every worker imports every module of its shard during
collection. Building the system takes about 190 MB, so nine modules that each
built their own held about 1.7 GB per worker before any test ran. Modules that
only read a system (its variables and parameters) share ``READ_ONLY_SYSTEM``
instead.

The system is built here, not taken from
``policyengine_uk.tax_benefit_system.system``, so a test that changes the
package's system cannot reach it. A module that writes to a system (updates a
parameter, applies a reform, neutralises a variable or sets an attribute) must
build or clone its own.

``fingerprint`` summarises what a write would change. The conftest checks at
the end of the session that the shared system's fingerprint is the one it had
when it was built, and ``test_shared_system.py`` checks it during the run.
"""

import hashlib

from policyengine_core.parameters import Parameter

from policyengine_uk import CountryTaxBenefitSystem


def fingerprint(system) -> str:
    """A hash of every variable's name and state and of every parameter's
    dated values."""
    digest = hashlib.sha256()
    for name in sorted(system.variables):
        variable = system.variables[name]
        digest.update(
            repr(
                (
                    name,
                    type(variable).__name__,
                    variable.is_neutralized,
                    sorted(str(start) for start in variable.formulas),
                    variable.adds,
                    variable.subtracts,
                )
            ).encode()
        )
    for node in system.parameters.get_descendants():
        if isinstance(node, Parameter):
            digest.update(
                repr(
                    (
                        node.name,
                        [(str(v.instant_str), v.value) for v in node.values_list],
                    )
                ).encode()
            )
    return digest.hexdigest()


READ_ONLY_SYSTEM = CountryTaxBenefitSystem()
FINGERPRINT_AT_BUILD = fingerprint(READ_ONLY_SYSTEM)


def assert_unchanged() -> None:
    """Fail if a test has written to the shared system."""
    now = fingerprint(READ_ONLY_SYSTEM)
    assert now == FINGERPRINT_AT_BUILD, (
        "A test wrote to policyengine_uk.tests.shared_system.READ_ONLY_SYSTEM. "
        "Modules that write to a system must build or clone their own."
    )
