# Standard library imports
import warnings

# Third-party imports
import numpy as np
from microdf import MicroSeries

# PolicyEngine core imports
from policyengine_core.periods import Period
from policyengine_core.simulations import Microsimulation as CoreMicrosimulation

from .simulation import Simulation
from .utils.data_source import built_from_data


class Microsimulation(CoreMicrosimulation, Simulation):
    """A UK simulation whose results carry survey weights.

    Core's ``Microsimulation`` decides which results are weighted, and by how
    much: each person, family and household has the weight of the household for
    the whole year. Its methods call this package's ``Simulation`` for the
    values.
    """

    # The simulation the caller builds gives the take-up warning; its baseline
    # does not repeat it.
    _baseline_options = {"warn_on_missing_takeup_inputs": False}

    def __init__(self, *args, warn_on_missing_takeup_inputs: bool = True, **kwargs):
        """Initialize a weighted simulation and its optional take-up diagnostic."""
        super().__init__(*args, **kwargs)

        if warn_on_missing_takeup_inputs and built_from_data(self):
            missing_inputs = sorted(
                name
                for name, variable in self.tax_benefit_system.variables.items()
                if name.startswith("would_claim_")
                and variable.value_type is bool
                and not variable.formulas
                and variable.default_value is True
                and not variable.is_neutralized
                and not self.get_holder(name).get_input_periods(self.branch_name)
            )
            if missing_inputs:
                warnings.warn(
                    "Dataset-built Microsimulation is using calculator take-up "
                    "defaults of True for inputs without supplied input periods: "
                    f"{', '.join(missing_inputs)}. "
                    "These defaults do not establish benefit eligibility or "
                    "certify take-up rates. Supply take-up inputs or set "
                    "warn_on_missing_takeup_inputs=False to suppress this warning.",
                    UserWarning,
                    stacklevel=2,
                )

    def calculate(
        self,
        variable_name: str,
        period: Period | str | int | None = None,
        map_to: str | None = None,
        decode_enums: bool | None = None,
        unweighted: bool = False,
        use_weights: bool | None = None,
    ) -> MicroSeries | np.ndarray:
        """Calculate ``variable_name`` for ``period``, with weights.

        Args:
            variable_name: Name of the variable to calculate
            period: Time period to calculate it for
            map_to: Optional entity key to map the result to
            decode_enums: Whether a formula that reads its own simulation gets
                an enum's names, not its codes. Every other call always gives
                the names
            unweighted: Deprecated; pass ``use_weights=False`` instead
            use_weights: Whether to give a weighted series. ``False`` gives a
                plain array. By default, a call from outside a calculation
                gives a weighted series, and one made by a formula an array
        """
        if unweighted:
            warnings.warn(
                "The `unweighted` argument of Microsimulation.calculate is "
                "deprecated. Pass use_weights=False instead of unweighted=True.",
                DeprecationWarning,
                stacklevel=2,
            )
            use_weights = False
        if self.tracer.stack and not use_weights:
            # A formula reads the variable, and gets the plain array that core's
            # method would give. Calling that method for each nested read would
            # take a deep calculation past the number of nested function calls
            # that Python allows. The two can differ only in a thread that a
            # formula starts, or after a calculation that failed at that limit:
            # core keeps its own record of whether a calculation is running, and
            # has no public function that reads it.
            return Simulation.calculate(
                self, variable_name, period, map_to, decode_enums=bool(decode_enums)
            )
        return super().calculate(
            variable_name,
            period,
            map_to,
            use_weights=use_weights,
            decode_enums=decode_enums,
        )
