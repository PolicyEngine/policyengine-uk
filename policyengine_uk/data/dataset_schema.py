import warnings
import pandas as pd
import numpy as np
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from policyengine_uk import Microsimulation

from pathlib import Path
import h5py
import json
from policyengine_core.periods import period as period_
from policyengine_uk.utils.state_pension import (
    ADDON_WEEKLY_BASE,
    FLAT_SHARE,
    SPLIT_INPUTS,
    SPLIT_TYPE,
    split_amount_rows,
    supplied_split_input,
)
from policyengine_uk.utils.measurement_branches import retained_input_variables
from policyengine_uk.utils.supplied_inputs import exported_input, supplied_input

from policyengine_uk.data.energy_price_basis import (
    EnergyPriceBasis,
    merge_energy_price_basis,
    parse_energy_price_basis,
    read_energy_price_basis,
    write_energy_price_basis,
)
from policyengine_uk.data.savings_income_projection import (
    SAVINGS_INCOME_PROJECTION_KEY,
    read_savings_income_projection,
    resolve_savings_income_projection,
    uniform_savings_income_projection,
    validate_savings_income_projection,
)
from policyengine_uk.utils.entity_ids import FIRM_ID_VARIABLE
from policyengine_uk.data.isa_income import (
    ISA_INCOME_CONTRACT_KEY,
    MISSING_CONTRACT,
    contract_envelope,
    contracts_for_years,
    read_h5_contract,
    resolve_contracts,
    simulation_contract,
    validate_contract,
)


def _storable(firm: pd.DataFrame) -> pd.DataFrame:
    """A firm table with each true or false column that has missing values as
    numbers, since an HDF table cannot hold the two together. Loading casts
    the values back."""
    numbers = {
        col: firm[col].astype(float)
        for col in firm.columns
        if firm[col].dtype == object
        and firm[col].isna().any()
        and firm[col].dropna().map(lambda value: isinstance(value, bool)).all()
    }
    return firm.assign(**numbers) if numbers else firm


def check_firm_table_columns(firm: pd.DataFrame, tax_benefit_system) -> None:
    """Raise an error naming any column of a firm table that is another
    entity's variable: loading it would replace that entity's values. Columns
    naming no variable are allowed, and loading skips them."""
    variables = tax_benefit_system.variables
    misplaced = {
        col: variables[col].entity.key
        for col in firm.columns
        if col in variables and variables[col].entity.key != "firm"
    }
    if misplaced:
        details = ", ".join(
            f"'{col}' (a {entity} variable)" for col, entity in misplaced.items()
        )
        raise ValueError(
            f"The firm table gives variables that are not firm variables: "
            f"{details}. Give them in their own entity's table."
        )


def _split_for_export(simulation, year, *, for_rebuild=False):
    """Read the year's actual inputs and safely calculate other export columns."""
    period = period_(year)
    person = simulation.populations["person"]
    read = supplied_input if for_rebuild else supplied_split_input
    split = {name: read(person, name, period) for name in SPLIT_INPUTS}
    share = split_amount_rows(person, FLAT_SHARE, period, split[FLAT_SHARE])
    addon = split_amount_rows(
        person, ADDON_WEEKLY_BASE, period, split[ADDON_WEEKLY_BASE]
    )
    if split[SPLIT_TYPE] is not None:
        split[SPLIT_TYPE] = split[SPLIT_TYPE].decode_to_str()
    # Other columns, including school attendance, can read pensions. Drop
    # incomplete pairs on a copy so those calculations can use the default.
    if np.any(share != addon):
        from policyengine_uk.utils.subsample import _copy_sharing_arrays

        simulation = _copy_sharing_arrays(simulation)
        for name in SPLIT_INPUTS:
            simulation.delete_arrays(name, period)
    paired = share & addon
    columns = split if for_rebuild else _export_split(split, paired)
    return simulation, columns, paired


def _export_split(split, paired):
    """Export all three columns together, clearing Core's zero-filled rows."""
    if any(split.get(name) is None for name in SPLIT_INPUTS):
        return {}
    if paired is None or paired.all():
        return split
    return {
        name: np.where(paired, value, "NOT_SUPPLIED" if name == SPLIT_TYPE else 0)
        for name, value in split.items()
    }


class InputLeftOutWarning(UserWarning):
    """A single-year dataset leaves out inputs its simulation may read."""


def _span(periods) -> str:
    texts = [str(each) for each in periods]
    return ", ".join(texts) if len(texts) < 4 else f"{texts[0]} to {texts[-1]}"


def _later_inputs_for_export(simulation, year) -> list:
    """The inputs supplied since the simulation was built that a dataset for
    ``year`` can hold, in the tax-benefit system's order, with any of
    ``EXPORTED_MODEL_VALUES`` stored since.

    ``simulation.input_variables`` names the inputs of the build only. The
    State Pension split is left to ``_split_for_export``. Warns of the inputs
    left out that the simulation may read in ``year`` (``exported_input``).
    """
    period = period_(year)
    later = retained_input_variables(simulation).difference(
        simulation.input_variables, SPLIT_INPUTS
    )
    names, left_out = [], []
    # Earlier weeks reduce the remaining entitlement even when the current
    # year has its own entry. Check construction inputs without adding the
    # column a second time.
    weeks = "ni_pip_supplementary_payment_weeks"
    if weeks in simulation.input_variables:
        _, periods = exported_input(simulation, weeks, period)
        if periods:
            left_out.append(f"{weeks} ({_span(periods)})")
    for name in simulation.tax_benefit_system.variables:
        if name not in later:
            continue
        exported, periods = exported_input(simulation, name, period)
        if exported:
            names.append(name)
        if periods:
            left_out.append(f"{name} ({_span(periods)})")
    if left_out:
        warnings.warn(
            f"The dataset for {year} holds only inputs set for that whole year. "
            f"It leaves out these inputs which the simulation may read in {year}, "
            f"so results can differ after a reload: {', '.join(left_out)}. "
            "Use Simulation.to_input_dataframe to keep each input in its own period.",
            InputLeftOutWarning,
            stacklevel=3,
        )
    return names


class UKSingleYearDataset:
    _split_excluded = False
    _split_paired_rows = None

    @staticmethod
    def validate_file_path(file_path: str, raise_exception: bool = True):
        if not file_path.endswith(".h5"):
            if raise_exception:
                raise ValueError("File path must end with '.h5' for UKDataset.")
            return False
        if not Path(file_path).exists():
            if raise_exception:
                raise FileNotFoundError(f"File not found: {file_path}")
            return False

        # Pandas stores each table as an annotated HDF5 group. A multi-year
        # file has unannotated parent groups here, with tables below the years.
        with h5py.File(file_path, "r") as f:
            required_datasets = [
                "time_period",
                "person",
                "benunit",
                "household",
            ]
            for dataset in required_datasets:
                if (
                    dataset not in f
                    or not isinstance(f[dataset], h5py.Group)
                    or "pandas_type" not in f[dataset].attrs
                ):
                    if raise_exception:
                        raise ValueError(
                            f"Dataset '{dataset}' not found in the file: {file_path}"
                        )
                    else:
                        return False

        return True

    # Used when a dataset is built from DataFrames without a fiscal year.
    # Deprecated: pass fiscal_year explicitly, as this will become required.
    DEFAULT_FISCAL_YEAR = 2025

    def __init__(
        self,
        file_path: str = None,
        person: pd.DataFrame = None,
        benunit: pd.DataFrame = None,
        household: pd.DataFrame = None,
        fiscal_year: int = None,
        energy_price_basis: dict[str, str | int] | EnergyPriceBasis | None = None,
        isa_income_contract: dict | None = None,
        savings_income_projection: str | None = None,
        firm: pd.DataFrame | None = None,
    ):
        basis = parse_energy_price_basis(energy_price_basis)
        file_path = str(file_path) if file_path else None
        if file_path is not None:
            if fiscal_year is not None:
                warnings.warn(
                    "fiscal_year is ignored when loading from a file: the "
                    "time period is read from the file itself. Drop the "
                    "argument, or use uprate_dataset to change the period.",
                    UserWarning,
                    stacklevel=2,
                )
            self.validate_file_path(file_path)
            # Read-only: the file may be a cached download the cache manager
            # has made unwritable, and the default append mode would refuse it.
            with pd.HDFStore(file_path, mode="r") as f:
                self._person = f["person"]
                self._benunit = f["benunit"]
                self._household = f["household"]
                # Optional: a dataset of households alone has no firm table.
                self._firm = f["firm"] if "/firm" in f.keys() else None
                self.time_period = str(f["time_period"].iloc[0])
            basis = merge_energy_price_basis(basis, read_energy_price_basis(file_path))
        else:
            if person is None or benunit is None or household is None:
                raise ValueError(
                    "Must provide either a file path or all three DataFrames (person, benunit, household)."
                )
            if fiscal_year is None:
                warnings.warn(
                    "fiscal_year was not given, so this dataset is labelled "
                    f"{self.DEFAULT_FISCAL_YEAR}. The label is the year the "
                    "financial year starts, so FRS 2024/25 data is 2024. "
                    "Pass fiscal_year explicitly; the default will be "
                    "removed.",
                    FutureWarning,
                    stacklevel=2,
                )
                fiscal_year = self.DEFAULT_FISCAL_YEAR
            self._person = person
            self._benunit = benunit
            self._household = household
            self._firm = firm
            self.time_period = str(fiscal_year)

        self._energy_price_basis = basis
        self.isa_income_contract = resolve_contracts(
            MISSING_CONTRACT if isa_income_contract is None else isa_income_contract,
            read_h5_contract(file_path),
            [int(self.time_period[:4])],
        )[int(self.time_period[:4])]
        self.savings_income_projection = resolve_savings_income_projection(
            savings_income_projection, read_savings_income_projection(file_path)
        )
        self.data_format = "arrays"
        # tables tuple points at the raw (int16) DataFrames used by the
        # simulation engine internals - do not decode these. It holds the
        # household-side tables only: the optional firm table is ``firm``.
        self.tables = (self._person, self._benunit, self._household)
        self.table_names = ("person", "benunit", "household")
        # Populated by _pre_encode_enum_columns in simulation.py after the
        # dataset is loaded and enum columns have been converted to int16.
        self._enum_columns: dict = {}

    @property
    def energy_price_basis(self) -> dict[str, str | int] | None:
        """A defensive copy of the stored amounts' declared price period."""
        return self._energy_price_basis.as_dict() if self._energy_price_basis else None

    @energy_price_basis.setter
    def energy_price_basis(self, value: object) -> None:
        self._energy_price_basis = parse_energy_price_basis(value)

    def _decode_enum_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """Return a copy of *df* with int16 enum columns decoded to strings."""
        if not self._enum_columns:
            return df
        enum_cols_in_df = [c for c in df.columns if c in self._enum_columns]
        if not enum_cols_in_df:
            return df
        out = df.copy()
        for col in enum_cols_in_df:
            possible_values = self._enum_columns[col]
            arr = out[col].values
            if arr.dtype.kind not in ("i", "u"):
                continue
            names = np.array([m.name for m in possible_values], dtype=object)
            out[col] = names[arr.astype(int)]
        return out

    @property
    def person(self) -> pd.DataFrame:
        return self._decode_enum_df(self._person)

    @person.setter
    def person(self, df: pd.DataFrame):
        self._person = df
        self.tables = (self._person, self._benunit, self._household)

    @property
    def benunit(self) -> pd.DataFrame:
        return self._decode_enum_df(self._benunit)

    @benunit.setter
    def benunit(self, df: pd.DataFrame):
        self._benunit = df
        self.tables = (self._person, self._benunit, self._household)

    @property
    def household(self) -> pd.DataFrame:
        return self._decode_enum_df(self._household)

    @household.setter
    def household(self, df: pd.DataFrame):
        self._household = df
        self.tables = (self._person, self._benunit, self._household)

    @property
    def firm(self) -> pd.DataFrame | None:
        """The firm table, one row per firm, or None for a dataset without
        firms. Kept out of ``tables`` and ``table_names``, which hold the
        household-side tables that uprating and subsampling read."""
        if self._firm is None:
            return None
        return self._decode_enum_df(self._firm)

    @firm.setter
    def firm(self, df: pd.DataFrame | None):
        self._firm = df

    def _person_for_export(self, columns=None):
        """Keep raw rebuild inputs in memory, but only save complete splits."""
        person = self.person
        if columns is None:
            split = {name: person.get(name) for name in SPLIT_INPUTS}
            columns = (
                {}
                if self._split_excluded
                else _export_split(split, self._split_paired_rows)
            )
        if not columns and not any(name in person for name in SPLIT_INPUTS):
            return person
        return person.drop(columns=list(SPLIT_INPUTS), errors="ignore").assign(
            **columns
        )

    def save(self, file_path: str):
        contract = validate_contract(self.isa_income_contract)
        with pd.HDFStore(file_path) as f:
            f.put(
                "person", self._person_for_export(), format="table", data_columns=True
            )
            f.put("benunit", self.benunit, format="table", data_columns=True)
            f.put("household", self.household, format="table", data_columns=True)
            if self._firm is not None:
                f.put("firm", _storable(self.firm), format="table", data_columns=True)
            elif "/firm" in f.keys():
                # The file may hold an earlier dataset's firms.
                f.remove("firm")
            f.put("time_period", pd.Series([self.time_period]), format="table")
        write_energy_price_basis(file_path, self._energy_price_basis)
        with h5py.File(file_path, "a") as f:
            f.attrs[ISA_INCOME_CONTRACT_KEY] = json.dumps(contract)
            f.attrs[SAVINGS_INCOME_PROJECTION_KEY] = validate_savings_income_projection(
                self.savings_income_projection
            )

    def load(self):
        data = {}
        for df in (self.person, self.benunit, self.household, self.firm):
            if df is None:
                continue
            for col in df.columns:
                data[col] = df[col].values

        return data

    def copy(self):
        dataset = UKSingleYearDataset(
            person=self.person.copy(),
            benunit=self.benunit.copy(),
            household=self.household.copy(),
            firm=None if self._firm is None else self.firm.copy(),
            fiscal_year=self.time_period,
            energy_price_basis=self._energy_price_basis,
            isa_income_contract=validate_contract(self.isa_income_contract),
            savings_income_projection=self.savings_income_projection,
        )
        dataset._split_excluded = self._split_excluded
        dataset._split_paired_rows = self._split_paired_rows
        return dataset

    def validate(self, tax_benefit_system=None):
        """Check the tables hold no NaNs and the firm table, if any, gives
        only firm variables (or columns naming no variable, which loading
        skips). A firm variable's column may hold NaNs, which mark the firms
        that do not supply it: loading runs the formula for those firms, or
        without one gives them the default and records them as not supplied
        (core's ``set_inputs_from_table``), as ``from_simulation`` writes
        them. ``firm_id`` may not. ``tax_benefit_system`` defaults to the
        baseline system."""
        # Check for NaNs in the tables
        for df in self.tables:
            for col in df.columns:
                if df[col].isna().any():
                    raise ValueError(f"Column '{col}' contains NaN values.")
        if self._firm is None:
            return
        if tax_benefit_system is None:
            from policyengine_uk.tax_benefit_system import system

            tax_benefit_system = system
        check_firm_table_columns(self._firm, tax_benefit_system)
        variables = tax_benefit_system.variables
        for col in self._firm.columns:
            if self._firm[col].isna().any() and not (
                col in variables and col != FIRM_ID_VARIABLE
            ):
                raise ValueError(f"Column '{col}' contains NaN values.")

    @staticmethod
    def from_simulation(
        simulation: "Microsimulation",
        fiscal_year: int = 2025,
        energy_price_basis: dict[str, str | int] | EnergyPriceBasis | None = None,
        savings_income_projection: str | None = None,
        *,
        _for_rebuild: bool = False,
    ):
        """Export the simulation's inputs for ``fiscal_year`` as a dataset.

        The columns are the inputs the simulation was built with, then those
        supplied since for ``fiscal_year`` itself (with ``set_input``, or by
        adopting another simulation's populations). An input deleted again, one
        for a variable a reform neutralized, and a value the model stored itself
        (``set_model_value``) add no column, except the new claimants it draws
        (``EXPORTED_MODEL_VALUES``). Nor does an input supplied since
        only for an earlier year, or by month: an ``InputLeftOutWarning`` names
        each, as it can change the results after a reload.

        The dataset describes ``fiscal_year``. A simulation built from it takes
        that as its data year and projects each column to later years.
        """
        # The input list dates from construction. Read the split's actual
        # stores, excluding deleted, calculated and carried-forward values.
        simulation, columns, paired = _split_for_export(
            simulation, fiscal_year, for_rebuild=_for_rebuild
        )

        # A rebuild runs during construction, which has just listed every input
        # it wants in the snapshot.
        names = list(simulation.input_variables)
        if not _for_rebuild:
            names += _later_inputs_for_export(simulation, fiscal_year)

        entity_dfs = {}

        for entity in ["person", "benunit", "household"]:
            input_variables = [
                variable
                for variable in names
                if variable not in SPLIT_INPUTS
                and simulation.tax_benefit_system.variables[variable].entity.key
                == entity
            ]
            if len(input_variables) == 0:
                entity_dfs[entity] = pd.DataFrame()
            else:
                entity_dfs[entity] = simulation.calculate_dataframe(
                    input_variables, period=fiscal_year
                )

        # The constructors rebuild the input stores from this snapshot.
        # Only a single-year export may discard a partial split.
        for name, value in columns.items():
            if value is not None:
                entity_dfs["person"][name] = value

        # The firm table, only for a simulation with firms: one row per firm,
        # in the population's order, with every firm input as of the year,
        # including one given for an earlier year that carries to it. A value
        # a firm's formula gives stays missing, so that loading the table runs
        # the formula again. Core also writes later years' inputs as
        # <variable>__<period> columns; this table is for one year, so they
        # are left out.
        firm = None
        firm_population = getattr(simulation, "populations", {}).get("firm")
        if firm_population is not None and firm_population.count > 0:
            firm = simulation.to_entity_dataframe("firm", fiscal_year, projected=True)
            firm = firm.drop(columns=[col for col in firm.columns if "__" in str(col)])
            if not pd.api.types.is_numeric_dtype(firm["firm_id"]):
                # A situation names its firms; a dataset numbers them.
                firm["firm_id"] = np.arange(firm_population.count)

        dataset = UKSingleYearDataset(
            person=entity_dfs["person"],
            benunit=entity_dfs["benunit"],
            household=entity_dfs["household"],
            firm=firm,
            fiscal_year=fiscal_year,
            energy_price_basis=energy_price_basis,
            isa_income_contract=simulation_contract(simulation, fiscal_year),
            savings_income_projection=(
                getattr(simulation, "_savings_income_projection", None)
                if savings_income_projection is None
                else savings_income_projection
            ),
        )
        if (
            _for_rebuild
            and all(v is not None for v in columns.values())
            and not paired.all()
        ):
            dataset._split_paired_rows = paired
        return dataset


class UKMultiYearDataset:
    def __init__(
        self,
        file_path: str = None,
        datasets: list[UKSingleYearDataset] | None = None,
    ):
        file_path = str(file_path) if file_path else None
        if datasets is not None:
            self.datasets = {}
            for dataset in datasets:
                if not isinstance(dataset, UKSingleYearDataset):
                    raise TypeError(
                        "All items in datasets must be of type UKSingleYearDataset."
                    )
                year = int(dataset.time_period[:4])
                self.datasets[year] = dataset
            # Projection grows every year by one declared rule.
            uniform_savings_income_projection(
                dataset.savings_income_projection for dataset in datasets
            )

        if file_path is not None:
            UKMultiYearDataset.validate_file_path(file_path)
            stored_contract = read_h5_contract(file_path)
            stored_savings_rule = read_savings_income_projection(file_path)
            with pd.HDFStore(file_path, mode="r") as f:
                self.datasets = {}
                years = [
                    int(key.split("/")[2])
                    for key in f.keys()
                    if key.startswith("/person/")
                ]
                contracts = contracts_for_years(stored_contract, years)
                for year in f.keys():
                    if year.startswith("/person/"):
                        fiscal_year = int(year.split("/")[2])
                        person_df = f[year]
                        benunit_df = f[f"/benunit/{fiscal_year}"]
                        household_df = f[f"/household/{fiscal_year}"]
                        firm_key = f"/firm/{fiscal_year}"
                        firm_df = f[firm_key] if firm_key in f.keys() else None
                        self.datasets[fiscal_year] = UKSingleYearDataset(
                            person=person_df,
                            benunit=benunit_df,
                            household=household_df,
                            firm=firm_df,
                            fiscal_year=fiscal_year,
                            isa_income_contract=contracts[fiscal_year],
                            savings_income_projection=stored_savings_rule,
                        )
            for year, dataset in self.datasets.items():
                dataset.energy_price_basis = read_energy_price_basis(
                    file_path, f"/time_period/{year}"
                )

        self.data_format = "time_period_arrays"
        self.time_period = list(sorted(self.datasets.keys()))[0]

    def get_year(self, fiscal_year: int) -> UKSingleYearDataset:
        if fiscal_year in self.datasets:
            return self.datasets[fiscal_year]
        else:
            raise ValueError(f"No dataset found for year {fiscal_year}.")

    @property
    def years(self):
        return list(self.datasets.keys())

    @property
    def isa_income_contract(self):
        return contract_envelope(
            {
                year: dataset.isa_income_contract
                for year, dataset in self.datasets.items()
            }
        )

    @property
    def savings_income_projection(self) -> str:
        return uniform_savings_income_projection(
            dataset.savings_income_projection for dataset in self.datasets.values()
        )

    def __getitem__(self, fiscal_year: int):
        return self.get_year(fiscal_year)

    def save(self, file_path: str):
        contracts = self.isa_income_contract
        savings_rule = self.savings_income_projection
        Path(file_path).unlink(missing_ok=True)  # Remove existing file if it exists
        with pd.HDFStore(file_path) as f:
            for year, dataset in self.datasets.items():
                f.put(
                    f"person/{year}",
                    dataset._person_for_export(),
                    format="table",
                    data_columns=True,
                )

                f.put(
                    f"benunit/{year}",
                    dataset.benunit,
                    format="table",
                    data_columns=True,
                )
                f.put(
                    f"household/{year}",
                    dataset.household,
                    format="table",
                    data_columns=True,
                )
                if dataset.firm is not None:
                    f.put(
                        f"firm/{year}",
                        _storable(dataset.firm),
                        format="table",
                        data_columns=True,
                    )
                f.put(
                    f"time_period/{year}",
                    pd.Series([year]),
                    format="table",
                    data_columns=True,
                )
        for year, dataset in self.datasets.items():
            write_energy_price_basis(
                file_path, dataset.energy_price_basis, f"/time_period/{year}"
            )

        with h5py.File(file_path, "a") as f:
            f.attrs[ISA_INCOME_CONTRACT_KEY] = json.dumps(contracts)
            f.attrs[SAVINGS_INCOME_PROJECTION_KEY] = savings_rule

    def copy(self):
        new_datasets = {year: dataset.copy() for year, dataset in self.datasets.items()}
        return UKMultiYearDataset(datasets=list(new_datasets.values()))

    @staticmethod
    def validate_file_path(file_path: str, raise_exception: bool = False):
        if not file_path.endswith(".h5"):
            if raise_exception:
                raise ValueError(
                    "File path must end with '.h5' for UKMultiYearDataset."
                )
            else:
                return False
        if not Path(file_path).exists():
            if raise_exception:
                raise FileNotFoundError(f"File not found: {file_path}")
            else:
                return False

        # h5py lists only immediate children: the entity groups contain the
        # year-named pandas tables written by save, even for a single year.
        with h5py.File(file_path, "r") as f:
            for required_dataset in ["person", "benunit", "household"]:
                if required_dataset not in f:
                    if raise_exception:
                        raise ValueError(
                            f"Dataset '{required_dataset}' not found in the file: {file_path}"
                        )
                    else:
                        return False

                group = f[required_dataset]
                years_found = (
                    isinstance(group, h5py.Group)
                    and "pandas_type" not in group.attrs
                    and any(
                        len(year) == 4
                        and year.isdigit()
                        and isinstance(group[year], h5py.Group)
                        and "pandas_type" in group[year].attrs
                        for year in group
                    )
                )

                if not years_found:
                    if raise_exception:
                        raise ValueError(
                            f"No yearly data found for '{required_dataset}' in file: {file_path}"
                        )
                    else:
                        return False
        return True

    def load(self):
        data = {}
        for year, dataset in self.datasets.items():
            for df in (
                dataset.person,
                dataset.benunit,
                dataset.household,
                dataset.firm,
            ):
                if df is None:
                    continue
                for col in df.columns:
                    if col not in data:
                        data[col] = {}
                    data[col][year] = df[col].values
        return data

    def reset_uprating(self):
        from policyengine_uk.data.economic_assumptions import reset_uprating

        reset_uprating(self)
