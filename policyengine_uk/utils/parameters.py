import datetime
import inspect
from collections.abc import Mapping
from typing import NamedTuple, Tuple

from policyengine_core.model_api import *
from policyengine_core import periods
from policyengine_core.parameters import ParameterNodeAtInstant

from policyengine_uk.utils.ni_parameter_scales import (
    add_ni_scale_compatibility,
    canonicalize_ni_parameter_path,
    canonical_descendants,
)

from policyengine_uk.parameters.gov.simulation.labour_supply_responses.aliases import (
    canonicalize_lsr_parameter_path,
)


def str_to_instant(s):
    return periods.Instant(tuple(map(lambda s: int(s), s.split("-"))))


# Parameter metadata a dated reform records (``write_assignment``) when its
# change starts on or before the parameter's first stated value: that value,
# which backdating then extends instead of the change's. Recording it rather
# than writing it at the backdating date keeps the generation steps, which run
# before backdating and read a parameter's first year, seeing the parameter as
# current law does.
BACKDATED_VALUE = "backdated_value"


def backdate_parameters(root: str = None, first_instant: str = "2021-01-01") -> Reform:
    first_instant = str_to_instant(first_instant)
    node = root
    for param in canonical_descendants(node):
        if isinstance(param, Parameter):
            earliest = param.values_list[-1]
            earliest_value = earliest.value
            if param.metadata and BACKDATED_VALUE in param.metadata:
                earliest_value = param.metadata.pop(BACKDATED_VALUE)
            earliest_instant = str_to_instant(earliest.instant_str)
            if first_instant < earliest_instant:
                num_days = (earliest_instant.date - first_instant.date).days
                param.update(
                    period=periods.Period(("day", first_instant, num_days)),
                    value=earliest_value,
                )
    return root


# Where a ``fiscal_year_blend`` parameter's year starts, from its
# ``fiscal_year_start`` metadata: the income tax year from 6 April (the
# default), or the corporation tax financial year from 1 April, for a rate or
# limit that applies to company accounting periods, which the model takes to
# run from April to March.
FISCAL_YEAR_STARTS = {"04-06": (4, 6), "04-01": (4, 1)}


def fiscal_year_start(metadata) -> Tuple[int, int]:
    """The (month, day) a blended parameter's year starts on."""
    key = (metadata or {}).get("fiscal_year_start", "04-06")
    try:
        return FISCAL_YEAR_STARTS[key]
    except (KeyError, TypeError):
        raise ValueError(
            f"fiscal_year_start must be one of {sorted(FISCAL_YEAR_STARTS)} "
            f"(quoted), not {key!r}"
        ) from None


def fiscal_year_average(param, year: int):
    """Day-weighted average of a parameter across a UK fiscal year: from 6
    April, or from 1 April where its ``fiscal_year_start`` metadata is
    ``"04-01"``.

    Returns None where any value in the year is missing or non-numeric, so
    the caller can fall back to sampling a single date.
    """
    month, day = fiscal_year_start(param.metadata)
    start = datetime.date(year, month, day)
    end = datetime.date(year + 1, month, day)

    changes = []
    for value_at_instant in param.values_list:
        # A start in year zero can supply the opening value but never a change.
        if value_at_instant.instant_str.startswith("0000"):
            continue
        try:
            instant = datetime.date.fromisoformat(value_at_instant.instant_str)
        except ValueError:
            return None
        if start < instant < end:
            changes.append(instant)

    boundaries = [start, *sorted(changes), end]
    total = 0.0
    for segment_start, segment_end in zip(boundaries, boundaries[1:]):
        value = param(segment_start.isoformat())
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return None
        total += value * (segment_end - segment_start).days

    return total / (end - start).days


def uk_fiscal_year_period(time_period):
    """Translate a bare year into the UK fiscal year it names.

    A UK parameter change for "2025" means the fiscal year starting 6 April
    2025. Writing it as the calendar year leaves January to April of 2026
    on prior law, which fiscal-year conversion then blends into the value —
    an annual override of 0.5 came out as 0.42. Non-year periods pass
    through untouched.
    """
    year = None
    if isinstance(time_period, int):
        year = time_period
    elif isinstance(time_period, str) and time_period.strip().isdigit():
        year = int(time_period.strip())
    if year is None or not 1900 < year < 2200:
        return time_period
    start = periods.Instant((year, 4, 6))
    days = (datetime.date(year + 1, 4, 6) - datetime.date(year, 4, 6)).days
    return periods.Period(("day", start, days))


def _fiscal_year_conversion_years(param):
    """Finite annual steps needed by this leaf's stated timeline.

    Keep the 26 legacy annual records and the first following boundary. A
    stated change then adds the annual labels it can affect, without filling
    an arbitrary projection horizon. Raw keys before 2015, including year 0000,
    remain opaque and are retained by Parameter.update.
    """
    years = set(range(2015, 2042))
    blend = (param.metadata or {}).get("fiscal_year_blend", False)
    if blend:
        first_day = "{:02d}-{:02d}".format(*fiscal_year_start(param.metadata))
    october = (param.metadata or {}).get("read_on_6_october", False)
    for point in param.values_list:
        year = int(point.instant_str[:4])
        if year < 2015:
            continue
        month_day = point.instant_str[5:]
        if blend:
            fiscal_year = year if month_day >= first_day else year - 1
            years.update((fiscal_year, fiscal_year + 1))
        elif month_day <= "04-30":
            years.add(year)
        else:
            years.add(year + 1)
            if october and month_day <= "10-06":
                # The change is in force on 6 October of its own year.
                years.add(year)
    last_representable = 9998 if blend else 9999
    if max(years) > last_representable:
        raise ValueError(
            f"Cannot annualise {param.name}: its fiscal conversion needs a "
            "date beyond the supported Gregorian year 9999"
        )
    return sorted(year for year in years if year >= 2015)


def convert_to_fiscal_year_parameters(parameters):
    """Give each calendar-labelled year its UK fiscal parameter value.

    Ordinary leaves take their 30 April value. Opt-in ``fiscal_year_blend``
    leaves retain the existing day-weighted average from 6 April to 5 April
    (from 1 April to 31 March with ``fiscal_year_start: "04-01"``) and its
    single-date fallback. ``preserve_calendar_dates`` leaves are untouched.

    Sampling a single date drops any change taking effect later in the fiscal
    year. Parameters carrying `fiscal_year_blend: true` in their metadata are
    day-weighted across the year instead, which is the right annualisation for
    a rate or threshold that applies to a flow spread over the year. Leave the
    flag off where the value at a point in time is what applies, as for a tax
    charged on a transaction at the rate in force on its date.

    Ordinary Parameter histories retain all 2015–2040 annual records, an
    explicit 2041 boundary and finite later steps induced by stated changes.
    Dates within a calendar label therefore read the same annual value even
    beyond 2040. This annualises known values; it does not project new values.

    ``read_on_6_october`` leaves also keep, from 6 October to the end of the
    calendar label, the value in force on 6 October where it is not the 30
    April one, for a rule read halfway through the fiscal year. The rest of
    the label holds the 30 April value, so annual reads don't change. Each
    also keeps a copy of itself as annualised, which ``value_on_6_october``
    needs to tell what a reform has changed since.

    Domain checks and snapshot sampling finish before any live write.
    Start-only writes remove intervening raw dates and retain the original
    entries before 2015.
    """
    planned = []
    for param in canonical_descendants(parameters):
        if not isinstance(param, Parameter):
            continue
        if (param.metadata or {}).get("preserve_calendar_dates", False):
            continue
        planned.append((param, _fiscal_year_conversion_years(param)))

    # No live Parameter, list or root cache is changed during preflight or
    # snapshot sampling. In particular a late invalid leaf cannot follow an
    # already-rewritten earlier one.
    sampled = []
    for param, years in planned:
        snapshot = param.clone()
        blend = (snapshot.metadata or {}).get("fiscal_year_blend", False)
        values = []
        for year in years:
            value = fiscal_year_average(snapshot, year) if blend else None
            if value is None:
                value = snapshot(f"{year}-04-30")
            values.append((f"{year}-01-01", value))
            if (snapshot.metadata or {}).get("read_on_6_october", False):
                october = snapshot(f"{year}-10-06")
                if october != value:
                    values.append((f"{year}-10-06", october))
        sampled.append((param, values))

    for param, values in sampled:
        for start, value in values:
            param.update(start=start, value=value)
        if (param.metadata or {}).get("read_on_6_october", False):
            param.annualised = param.clone()
    return parameters


def value_on_6_october(param, year: int):
    """A ``read_on_6_october`` parameter's value for a rule read on that day.

    A reform can change the annualised parameter on some days only. One that
    changes 1 January sets the year's value for every formula that reads the
    parameter by year, though it leaves October's as it was, so the rule takes
    the year's value too, unless the reform changes October's as well. A change
    on any other days, such as those of February, moves neither. A key that
    repeats the value already there changes nothing.
    """
    january, october = f"{year}-01-01", f"{year}-10-06"
    annualised = getattr(param, "annualised", param)
    if param(january) != annualised(january) and param(october) == annualised(october):
        return param(january)
    return param(october)


_STATE_PENSION_AGE_REPLACEMENT = (
    "State Pension age now follows the statutory timetable by date of birth "
    "(Pensions Act 1995 Sch 4 para 1). Change the rows of "
    "gov.dwp.state_pension.age.age_by_birth_date (the age, in months) or "
    "gov.dwp.state_pension.age.day_by_birth_date (the day) for the births you "
    "want to change, for example gov.dwp.state_pension.age.age_by_birth_date[14]"
    ".amount for people born from 6 March 1961 until the next bracket, or "
    "gov.dwp.state_pension.age.male.age for men born before 6 December 1953. "
    "Read a person's State Pension age from the state_pension_age or is_SP_age "
    "variables."
)

_OBR_ELASTICITIES_REPLACEMENT = (
    "Nothing read it, so setting it never changed any output. The OBR's labour "
    "supply elasticities are applied by Simulation.apply_dynamics, called on a "
    "simulation with a baseline, when gov.dynamic.obr_labour_supply_assumptions "
    "is true, which it is by default."
)

_LONE_PARENT_HB_DISREGARD_REPLACEMENT = (
    "No benefit formula used it, so changing it changed no award. Change "
    "gov.dwp.housing_benefit.means_test.income_disregard.lone_parent, the "
    "weekly net earnings that Housing Benefit disregards for a lone parent (HB "
    "Regs 2006 Sch 4 para 4), instead."
)

_ESA_OWN_EARNINGS_DISREGARD_REPLACEMENT = (
    "No benefit formula used it, so changing it changed no award. Income-related "
    "ESA has no general disregard of a claimant's own earnings: it disregards "
    "earnings from exempt work up to the exempt work limits (ESA Regs 2008 Sch "
    "7 para 5). Change gov.dwp.ESA.exempt_work.lower_earnings_limit or "
    "gov.dwp.ESA.exempt_work.higher_earnings_limit_minimum_wage_hours for those "
    "limits, or gov.dwp.ESA.income.income_disregard_couple for the disregard of "
    "a partner's earnings, instead."
)

_PENSION_DISREGARD_REPLACEMENT = (
    "No benefit formula used it, so changing it changed no award, and the benefit's "
    "rules have no £50 disregard for occupational and personal pensions. The "
    "£50 a week is contributory Jobseeker's Allowance's (JSA Regs 2013 reg 51). "
    "Change gov.dwp.JSA.contrib.pension_disregard for that benefit."
)


class RemovedParameter(NamedTuple):
    label: str
    replacement: str


# Parameters removed from the tree, with the label of the node left at each
# path and what replaces the parameter, so a reform or saved policy that still
# names one fails with directions instead of a bare lookup error.
REMOVED_PARAMETERS = {
    "gov.dwp.state_pension.age.male": RemovedParameter(
        "removed male State Pension age parameter", _STATE_PENSION_AGE_REPLACEMENT
    ),
    "gov.dwp.state_pension.age.female": RemovedParameter(
        "removed female State Pension age parameter", _STATE_PENSION_AGE_REPLACEMENT
    ),
    "gov.dwp.carer_premium.couple": RemovedParameter(
        "removed couple carer premium parameter",
        "The carer premium is calculated per qualifying claimant or partner. "
        "Change gov.dwp.carer_premium.single (the per-person weekly amount) instead.",
    ),
    "gov.simulation.labour_supply_responses.obr_elasticities": RemovedParameter(
        "removed OBR elasticities switch", _OBR_ELASTICITIES_REPLACEMENT
    ),
    "gov.dwp.pension_credit.income.savings_credit_excluded_sources": RemovedParameter(
        "removed duplicate Savings Credit excluded-income list",
        "The model never read it. Change "
        "gov.dwp.pension_credit.savings_credit.excluded_income, the list of "
        "income that is not qualifying income for Savings Credit (SPC Regs "
        "2002 reg 9), instead.",
    ),
    "gov.dft.bus.reference_year": RemovedParameter(
        "removed bus fare reference year",
        "Bus fares now follow gov.dft.bus.local_bus_fares_index from the "
        "benchmark year gov.dft.bus.benchmark_year, and the cap term compares "
        "gov.dft.bus.fares.cap with gov.dft.bus.reference_fares.cap in the same "
        "year. Change gov.dft.bus.fares.cap to model a cap.",
    ),
    "gov.dft.bus.uncapped_single_fare": RemovedParameter(
        "removed single uncapped bus fare",
        "Cap changes are priced from a table of uncapped single fares, "
        "gov.dft.bus.uncapped_single_fares, with the share of single tickets "
        "and the mean fare of each band (LOW, MIDDLE, HIGH). To price every "
        "single ticket at one fare, set that band's share to 1 and the others "
        "to 0, or supply local_bus_uncapped_single_fare for each person.",
    ),
    "gov.dwp.ESA.exempt_work.higher_earnings_limit": RemovedParameter(
        "removed ESA exempt work higher earnings limit",
        "From 11 April 2011 the limit is 16 x the national living wage, "
        "rounded up to the next 50p (ESA Regs 2008 reg 45(4) and (9A)), "
        "calculated by esa_exempt_work_higher_earnings_limit. Change "
        "gov.hmrc.minimum_wage.non_apprentice (the national living wage is "
        "its top rate) or "
        "gov.dwp.ESA.exempt_work.higher_earnings_limit_minimum_wage_hours "
        "(the 16), or gov.dwp.ESA.exempt_work.fixed_higher_earnings_limit "
        "for dates before 11 April 2011.",
    ),
    "gov.dwp.ESA.income.earn_disregard": RemovedParameter(
        "removed income-related ESA earnings disregard",
        _ESA_OWN_EARNINGS_DISREGARD_REPLACEMENT,
    ),
    "gov.dwp.ESA.income.income_disregard_lone_parent": RemovedParameter(
        "removed income-related ESA lone parent earnings disregard",
        _ESA_OWN_EARNINGS_DISREGARD_REPLACEMENT,
    ),
    "gov.dwp.ESA.income.income_disregard_single": RemovedParameter(
        "removed income-related ESA single person earnings disregard",
        _ESA_OWN_EARNINGS_DISREGARD_REPLACEMENT,
    ),
    "gov.dwp.ESA.income.pension_disregard": RemovedParameter(
        "removed income-related ESA pension disregard",
        _PENSION_DISREGARD_REPLACEMENT,
    ),
    "gov.dwp.LHA.means_test.income_disregard_lone": RemovedParameter(
        "removed duplicate Housing Benefit lone parent earnings disregard",
        _LONE_PARENT_HB_DISREGARD_REPLACEMENT,
    ),
    "gov.dwp.LHA.means_test.income_disregard_lone_parent": RemovedParameter(
        "removed duplicate Housing Benefit lone parent earnings disregard",
        _LONE_PARENT_HB_DISREGARD_REPLACEMENT,
    ),
    "gov.dwp.LHA.means_test.pension_disregard": RemovedParameter(
        "removed Housing Benefit pension disregard",
        _PENSION_DISREGARD_REPLACEMENT,
    ),
    "gov.dwp.income_support.means_test.pension_disregard": RemovedParameter(
        "removed Income Support pension disregard",
        _PENSION_DISREGARD_REPLACEMENT,
    ),
    "gov.hmrc.income_tax.allowances.marriage_allowance.eligible_bands": RemovedParameter(
        "removed Marriage Allowance eligible tax bands",
        "The model no longer reads tax_band for the Marriage Allowance income "
        "conditions. It applies the rate conditions of ITA 2007 s. 55B(2)(b) "
        "and (ba) to the person's income directly, so change "
        "gov.hmrc.income_tax.rates.uk[1].threshold (the basic rate limit) or "
        "gov.hmrc.income_tax.rates.scotland.rates[3].threshold (the start of "
        "the Scottish higher rate).",
    ),
}


def check_parameter_not_removed(path: str) -> None:
    """Raise a ValueError naming the replacement if path was removed.

    A legacy ``labor_supply_responses`` path is checked as its
    ``labour_supply_responses`` equivalent, and a path into the ``baseline``
    copy of the tree as the path it copies.
    """
    name = path
    while name.startswith("baseline."):
        name = name[len("baseline.") :]
    removed = REMOVED_PARAMETERS.get(canonicalize_lsr_parameter_path(name))
    if removed is not None:
        raise ValueError(
            f"The parameter {path} has been removed. {removed.replacement}"
        )


class RemovedParameterAtInstant(ParameterNodeAtInstant):
    """An empty node that gives migration help when used as a value."""

    def _removed(self, *args, **kwargs):
        check_parameter_not_removed(self._name)

    __getitem__ = __invert__ = _removed
    __bool__ = __int__ = __float__ = __index__ = __complex__ = _removed
    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = _removed
    __neg__ = __pos__ = __abs__ = __round__ = _removed
    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = _removed
    __truediv__ = __rtruediv__ = __floordiv__ = __rfloordiv__ = _removed
    __mod__ = __rmod__ = __divmod__ = __rdivmod__ = __pow__ = __rpow__ = _removed


def _paths_changed_by_core_reform(reform) -> tuple:
    """The paths a ``Reform.from_dict`` or ``set_parameter`` class changes.

    Core writes the ``apply`` of such a class, and that function holds the
    changes it makes. A class with an ``apply`` of its own gives no paths,
    whatever its other attributes say.
    """
    apply = getattr(reform, "apply", None)
    if not inspect.isfunction(apply) or apply.__module__ != Reform.__module__:
        return ()
    held = inspect.getclosurevars(apply).nonlocals
    if "modifier" in held:  # set_parameter
        path = inspect.getclosurevars(held["modifier"]).nonlocals.get("path")
        return (path,) if isinstance(path, str) else ()
    changes = held.get("parameter_values")  # Reform.from_dict
    return tuple(changes) if isinstance(changes, Mapping) else ()


def check_reform_names_no_removed_parameter(reform) -> None:
    """Raise if ``reform`` names a removed parameter, before any of it applies.

    Core applies a reform's entries one by one, so an entry that fails leaves
    the ones before it in place. This reads what core takes as a dictionary
    (any other mapping is a callback or a class to core), the classes that
    ``Reform.from_dict`` and ``set_parameter`` make, and tuples of these. What
    a class or function written in code changes is known only as it runs, so
    it stops at a removed parameter and keeps what it did before that.
    """
    if isinstance(reform, tuple):
        for part in reform:
            check_reform_names_no_removed_parameter(part)
        return
    paths = (
        reform if isinstance(reform, dict) else _paths_changed_by_core_reform(reform)
    )
    for path in paths:
        # A key that is no path is left for core to refuse.
        if isinstance(path, str):
            check_parameter_not_removed(path)


class RemovedParameterNode(ParameterNode):
    """Keep a removed path discoverable without accepting scalar reforms.

    Male State Pension age still has valid children, so the compatibility
    node must support normal tree traversal and cloning. API reform code
    reads values_list before updating; both operations give migration help.
    """

    def _get_at_instant(self, instant):
        if self.children:
            return super()._get_at_instant(instant)
        return RemovedParameterAtInstant(self.name, self, instant)

    @property
    def values_list(self):
        check_parameter_not_removed(self.name)

    def update(self, *args, **kwargs):
        check_parameter_not_removed(self.name)


class RemovedParameterRoot(ParameterNode):
    """Reject explicit lookups of removed scalars, including empty policies."""

    def get_child(self, path: str):
        check_parameter_not_removed(path)
        return super().get_child(canonicalize_ni_parameter_path(path))


def add_removed_parameter_aliases(parameters: ParameterNode) -> ParameterNode:
    if not isinstance(parameters, RemovedParameterRoot):
        root = RemovedParameterRoot(parameters.name, data={})
        root.__dict__ = parameters.__dict__.copy()
        for child in root.children.values():
            child.parent = root
        parameters = root
    for path, removed in REMOVED_PARAMETERS.items():
        parent_path, name = path.rsplit(".", 1)
        parent = parameters
        for part in parent_path.split("."):
            parent = parent.children[part]
        previous = parent.children.get(name)
        if isinstance(previous, RemovedParameterNode):
            continue
        if previous is not None and not isinstance(previous, ParameterNode):
            raise ValueError(
                f"{path} is listed in REMOVED_PARAMETERS but the parameter still "
                "exists. Delete its YAML file, or remove it from REMOVED_PARAMETERS."
            )
        alias = RemovedParameterNode(path, data={})
        if previous is not None:
            alias.metadata.update(previous.metadata)
            for child_name, child in previous.children.items():
                alias.add_child(child_name, child)
        alias.description = (
            f"The parameter {path} has been removed. {removed.replacement}"
        )
        alias.metadata.update(
            label=removed.label,
            removed=True,
            economy=False,
            household=False,
        )
        parent.children[name] = alias
        setattr(parent, name, alias)
        alias.parent = parent
    return add_ni_scale_compatibility(parameters)
