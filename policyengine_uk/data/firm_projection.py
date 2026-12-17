"""A dataset's declaration that its firm table loads once, at its data year.

Firm inputs grow the way household inputs past the projection horizon do:
policyengine-core grows each one from its latest earlier input by the index
its variable declares (``uprating``), and carries one that declares none
(``auto_carry_over_input_variables``). Pay grows with the growth of a total
paybill (average earnings and population), low-paid pay with the National
Living Wage, road fuel with the OBR's road fuel volumes, and other money
amounts with nominal GDP. Firm weights, counts, shares, flags and categories
stay flat. A column ``<variable>__<YYYY>`` is the variable's input for YYYY,
from which later years grow.

That needs the firm table loaded once. A dataset declares it with
``firm_projection = {"data_year": ..., "map_version": ...}``: the simulation
loads the firm table for ``data_year`` only, and core gives every later year.
Without a declaration the firm table loads for every year of the dataset, as
data for that year, and core grows it only past the dataset's last year.

What the indices leave out: the paybill splits at thresholds (below the
secondary threshold, the auto-enrolment limits) are measured at the data
year's thresholds, so a year a threshold changes needs its own keyed column
(the secondary threshold fell from 9,100 to 5,000 pounds in 2025-26); PAYE,
National Insurance and PSA amounts are at data-year rates, so growing them
with pay is approximate. Volumes other than road fuel, and the inputs of the
few firms that pay the bank levy, the electricity generator levy, the energy
profits levy, the digital services tax, Pillar Two, ring fence corporation tax
and the residential property developer tax, stay flat; a dataset can key a
forecast for them. Rateable values change only at a revaluation, by a keyed
column.

``map_version`` is the version of the firm inputs' ``uprating``
(``FIRM_UPRATING_VERSION``): a dataset declared for another version is
refused rather than projected differently. H5 files store the declaration as
UTF-8 JSON in the root attribute ``policyengine_uk.firm_projection`` (a
multi-year file, on each ``/time_period/<year>`` group).
"""

from collections.abc import Mapping
from dataclasses import dataclass
import json
from pathlib import Path

import h5py

FIRM_PROJECTION_ATTRIBUTE = "policyengine_uk.firm_projection"

# The version of the firm inputs' ``uprating``. Raise it whenever an input
# gains, loses or changes its ``uprating``, so that a dataset declared against
# the old indices is refused rather than projected differently.
# tests/test_firm_projection.py pins the indices this version stands for.
FIRM_UPRATING_VERSION = 1

_FIELDS = {"data_year", "map_version"}


@dataclass(frozen=True)
class FirmProjection:
    """A dataset's declaration that its firm table loads once.

    ``data_year`` is the year the firm table's values are for, and
    ``map_version`` the version of the firm inputs' ``uprating`` the dataset
    was built for.
    """

    data_year: int
    map_version: int

    def __post_init__(self) -> None:
        if type(self.data_year) is not int or not 1 <= self.data_year <= 9999:
            raise ValueError(
                "firm_projection data_year must be an integer year from 1 to 9999"
            )
        if type(self.map_version) is not int or self.map_version < 1:
            raise ValueError("firm_projection map_version must be a positive integer")
        if self.map_version != FIRM_UPRATING_VERSION:
            raise ValueError(
                f"The dataset declares firm_projection map_version "
                f"{self.map_version}, but this policyengine-uk grows firm "
                f"inputs by version {FIRM_UPRATING_VERSION}. Rebuild the "
                "dataset for this version."
            )

    def as_dict(self) -> dict[str, int]:
        return {"data_year": self.data_year, "map_version": self.map_version}


def parse_firm_projection(value: object) -> FirmProjection | None:
    """Validate a declaration; None declares nothing."""
    if value is None or isinstance(value, FirmProjection):
        return value
    if not isinstance(value, Mapping) or set(value) != _FIELDS:
        raise ValueError("firm_projection must contain data_year and map_version")
    return FirmProjection(value["data_year"], value["map_version"])


def merge_firm_projection(declared: object, stored: object) -> FirmProjection | None:
    """Accept matching caller and file declarations and refuse a conflict."""
    declared = parse_firm_projection(declared)
    stored = parse_firm_projection(stored)
    if declared is not None and stored is not None and declared != stored:
        raise ValueError("Conflicting firm_projection declarations")
    return declared if declared is not None else stored


def read_firm_projection(
    file_path: str | Path | None, group: str = "/"
) -> FirmProjection | None:
    """Read a declaration without changing the H5 file."""
    if file_path is None:
        return None
    with h5py.File(file_path, "r") as file:
        if group not in file:
            return None
        value = file[group].attrs.get(FIRM_PROJECTION_ATTRIBUTE)
    if value is None:
        return None
    try:
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        if not isinstance(value, str):
            raise ValueError("expected a JSON object")
        value = json.loads(value)
    except (UnicodeError, TypeError, ValueError) as error:
        raise ValueError("Invalid firm_projection JSON declaration") from error
    return parse_firm_projection(value)


def write_firm_projection(
    file_path: str | Path, value: object, group: str = "/"
) -> None:
    """Write only the declaration, removing a stale one; other attributes stay."""
    declaration = parse_firm_projection(value)
    with h5py.File(file_path, "r+") as file:
        attributes = file[group].attrs
        if declaration is None:
            if FIRM_PROJECTION_ATTRIBUTE in attributes:
                del attributes[FIRM_PROJECTION_ATTRIBUTE]
        else:
            attributes[FIRM_PROJECTION_ATTRIBUTE] = json.dumps(
                declaration.as_dict(), sort_keys=True
            )
