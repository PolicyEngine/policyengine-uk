import re
import warnings
import pandas as pd
import numpy as np
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from policyengine_uk import Microsimulation

from pathlib import Path
import h5py
import json

from policyengine_uk.data.energy_price_basis import (
    EnergyPriceBasis,
    merge_energy_price_basis,
    parse_energy_price_basis,
    read_energy_price_basis,
    write_energy_price_basis,
)
from policyengine_uk.data.firm_projection import (
    FirmProjection,
    merge_firm_projection,
    parse_firm_projection,
    read_firm_projection,
    write_firm_projection,
)
from policyengine_uk.data.savings_income_projection import (
    SAVINGS_INCOME_PROJECTION_KEY,
    read_savings_income_projection,
    resolve_savings_income_projection,
    uniform_savings_income_projection,
    validate_savings_income_projection,
)
from policyengine_core.periods import period
from policyengine_uk.utils.entity_ids import FIRM_ID_VARIABLE
from policyengine_uk.utils.supplied_inputs import firm_input_mask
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


def has_formula(variable) -> bool:
    """Whether ``variable`` is calculated where no value is supplied."""
    return bool(variable.formulas or variable.adds or variable.subtracts)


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


# A firm table column named ``<firm variable>__<YYYY>`` gives the variable's
# value from fiscal year YYYY onwards, under the variable's projection rule:
# for a dataset that declares its firm table may be projected
# (firm_projection.py), grown by the variable's class index from YYYY;
# otherwise carried forward unchanged.
_YEAR_KEYED_COLUMN = re.compile(r"(.+)__([0-9]{4})")


def year_keyed_column(column) -> tuple[str, int] | None:
    """The variable name and first fiscal year of a firm table column named
    ``<name>__<YYYY>``, or None for any other column."""
    match = _YEAR_KEYED_COLUMN.fullmatch(str(column))
    if match is None:
        return None
    return match.group(1), int(match.group(2))


def firm_table_for_year(firm: pd.DataFrame | None, year: int) -> pd.DataFrame | None:
    """``firm``, a firm table, as loaded for fiscal ``year``.

    A keyed column ``<name>__<YYYY>`` gives the value from YYYY onwards, under
    the variable's projection rule (``uprate_firm_table`` grows the stored
    keyed columns of a declared dataset before this resolves them; an
    undeclared one carries them forward unchanged). Each firm variable with
    year-keyed columns takes the values of the one with the latest year at or
    before ``year``, in place of its base column; with none, the base column
    stands. The keyed columns are dropped. A table without keyed columns, or None, is
    returned as it is. ``firm`` itself is not changed, so a saved dataset
    keeps its keyed columns.
    ``check_firm_table_columns`` checks the keyed columns."""
    if firm is None:
        return None
    keyed = {
        column: parsed
        for column in firm.columns
        if (parsed := year_keyed_column(column)) is not None
    }
    if not keyed:
        return firm
    latest = {}
    for column, (name, from_year) in keyed.items():
        if from_year <= year and (name not in latest or from_year > latest[name][1]):
            latest[name] = (column, from_year)
    resolved = firm.drop(columns=list(keyed))
    for name, (column, _) in latest.items():
        # The keyed column whole: a missing value runs the formula that year,
        # as in a base column, rather than falling back to the base value.
        resolved[name] = firm[column].to_numpy()
    return resolved


def check_firm_table_columns(firm: pd.DataFrame, tax_benefit_system) -> None:
    """Raise an error naming any column of a firm table that is another
    entity's variable: loading it would replace that entity's values. Columns
    naming no variable are allowed, and loading skips them.

    A column named ``<name>__<YYYY>`` must key a firm variable other than
    ``firm_id`` whose base column the table also gives."""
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
    problems = []
    for column in firm.columns:
        keyed = year_keyed_column(column)
        if keyed is None:
            continue
        name = keyed[0]
        if name == FIRM_ID_VARIABLE:
            problems.append(f"'{column}' keys {FIRM_ID_VARIABLE}, which cannot change")
        elif name not in variables:
            problems.append(f"'{column}' keys '{name}', which is not a variable")
        elif variables[name].entity.key != "firm":
            problems.append(
                f"'{column}' keys '{name}', a {variables[name].entity.key} variable"
            )
        elif name not in firm.columns:
            problems.append(f"'{column}' has no base column '{name}'")
    if problems:
        raise ValueError(
            "The firm table has year-keyed columns it cannot load: "
            f"{'; '.join(problems)}. A column named <variable>__<YYYY> gives a "
            "firm variable's value from fiscal year YYYY onwards, under the "
            "variable's projection rule, beside the variable's own column."
        )


class UKSingleYearDataset:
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
        firm_projection: dict[str, int] | FirmProjection | None = None,
    ):
        basis = parse_energy_price_basis(energy_price_basis)
        firm_declaration = parse_firm_projection(firm_projection)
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
            firm_declaration = merge_firm_projection(
                firm_declaration, read_firm_projection(file_path)
            )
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
        self._firm_projection = firm_declaration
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

    @property
    def firm_projection(self) -> dict[str, int] | None:
        """A copy of the declaration that the firm table may be projected:
        the year its values are at and the class map version, or None to
        carry it unchanged (``policyengine_uk.data.firm_projection``)."""
        return self._firm_projection.as_dict() if self._firm_projection else None

    @firm_projection.setter
    def firm_projection(self, value: object) -> None:
        self._firm_projection = parse_firm_projection(value)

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

    def save(self, file_path: str):
        contract = validate_contract(self.isa_income_contract)
        with pd.HDFStore(file_path) as f:
            f.put("person", self.person, format="table", data_columns=True)
            f.put("benunit", self.benunit, format="table", data_columns=True)
            f.put("household", self.household, format="table", data_columns=True)
            if self._firm is not None:
                f.put("firm", _storable(self.firm), format="table", data_columns=True)
            elif "/firm" in f.keys():
                # The file may hold an earlier dataset's firms.
                f.remove("firm")
            f.put("time_period", pd.Series([self.time_period]), format="table")
        write_energy_price_basis(file_path, self._energy_price_basis)
        write_firm_projection(file_path, self._firm_projection)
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
        return UKSingleYearDataset(
            person=self.person.copy(),
            benunit=self.benunit.copy(),
            household=self.household.copy(),
            firm=None if self._firm is None else self.firm.copy(),
            fiscal_year=self.time_period,
            energy_price_basis=self._energy_price_basis,
            firm_projection=self._firm_projection,
            isa_income_contract=validate_contract(self.isa_income_contract),
            savings_income_projection=self.savings_income_projection,
        )

    def validate(self, tax_benefit_system=None):
        """Check the tables hold no NaNs and the firm table, if any, gives
        only firm variables (or columns naming no variable, which loading
        skips), and valid year-keyed columns (``check_firm_table_columns``).
        A firm variable with a formula may hold NaNs, in its own column or a
        year-keyed one: loading runs the formula for those firms.
        ``tax_benefit_system`` defaults to the baseline system."""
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
            # A year-keyed column follows its variable's rule.
            keyed = year_keyed_column(col)
            name = col if keyed is None else keyed[0]
            if self._firm[col].isna().any() and not (
                name in variables and has_formula(variables[name])
            ):
                raise ValueError(f"Column '{col}' contains NaN values.")

    @staticmethod
    def from_simulation(
        simulation: "Microsimulation",
        fiscal_year: int = 2025,
        energy_price_basis: dict[str, str | int] | EnergyPriceBasis | None = None,
        savings_income_projection: str | None = None,
    ):
        entity_dfs = {}

        for entity in ["person", "benunit", "household"]:
            input_variables = [
                variable
                for variable in simulation.input_variables
                if simulation.tax_benefit_system.variables[variable].entity.key
                == entity
            ]
            if len(input_variables) == 0:
                entity_dfs[entity] = pd.DataFrame()
            else:
                entity_dfs[entity] = simulation.calculate_dataframe(
                    input_variables, period=fiscal_year
                )

        # The firm table, only for a simulation with firms: one row per firm,
        # in the population's order, with every firm input.
        firm = None
        firm_population = getattr(simulation, "populations", {}).get("firm")
        if firm_population is not None and firm_population.count > 0:
            firm_variables = [
                variable
                for variable in simulation.input_variables
                if simulation.tax_benefit_system.variables[variable].entity.key
                == "firm"
            ]
            partly_supplied = simulation._partial_formula_inputs()
            columns = {}
            for variable in firm_variables:
                if variable not in partly_supplied:
                    columns[variable] = np.asarray(
                        simulation.calculate(variable, fiscal_year)
                    )
                    continue
                # Leave a value that a firm's formula gives missing, so that
                # loading the table runs the formula again.
                supplied = firm_input_mask(
                    simulation, variable, period(str(fiscal_year))
                )
                if supplied.any():
                    values = np.asarray(simulation.calculate(variable, fiscal_year))
                    columns[variable] = np.where(supplied, values.astype(float), np.nan)
            firm = pd.DataFrame(columns)
            if "firm_id" not in firm.columns:
                firm["firm_id"] = np.arange(firm_population.count)

        return UKSingleYearDataset(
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
                dataset.firm_projection = read_firm_projection(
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
                    dataset.person,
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
            write_firm_projection(
                file_path, dataset.firm_projection, f"/time_period/{year}"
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
