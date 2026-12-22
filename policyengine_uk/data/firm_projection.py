"""A dataset's declaration that its firm table loads once, at its data year.

Firm inputs grow the way household inputs past the projection horizon do:
policyengine-core grows each one from its latest earlier input by the index
its variable declares (``uprating``), and carries one that declares none
(``auto_carry_over_input_variables``). Pay grows with the growth of a total
paybill (average earnings and population), low-paid pay with the National
Living Wage, road fuel with the OBR's road fuel volumes, per-employee weekly
pay with average earnings per head, and other money amounts with nominal GDP.
Every other firm input is in ``FIRM_INPUTS_HELD_FLAT`` or
``FIRM_INPUTS_NEVER_UPRATED`` and carries unchanged. A column
``<variable>__<YYYY>`` is the variable's input for YYYY, from which later
years grow.

That needs the firm table loaded once. A dataset declares it with
``firm_projection = {"data_year": ..., "map_version": ...}``: the simulation
loads the firm table for ``data_year`` only, and core gives every later year.
Without a declaration the firm table loads for every year of the dataset, as
data for that year, and core grows it only past the dataset's last year. The
data year must be the dataset's first year. A keyed column of an input must
give every firm a value; a keyed value of a variable with a formula is that
year's value only, and later years run the formula.

What the indices leave out: the paybill splits at thresholds (below the
secondary threshold, the auto-enrolment limits) are measured at the data
year's thresholds, so a year a threshold changes needs its own keyed column
(the secondary threshold fell from 9,100 to 5,000 pounds in 2025-26); PAYE,
National Insurance and PSA amounts are at data-year rates, so growing them
with pay is approximate. The average weekly earnings of employees off sick
below the lower earnings limit is measured at the data year's limit in the
same way. Volumes other than road fuel, and the inputs of the few firms that
pay the bank levy, the electricity generator levy, the energy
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

# Firm inputs that declare no uprating and are held at their latest input:
# volumes (other than road fuel), employee-weeks and the employees covered by
# protective awards, which could
# take an index or a keyed forecast later, and the inputs of the few firms
# that pay the bank levy, energy levies, digital services tax, Pillar Two,
# ring fence or residential property developer tax.
FIRM_INPUTS_HELD_FLAT = frozenset(
    {
        "firm_aggregates_levy_tonnes",
        "firm_bank_levy_long_term_liabilities",
        "firm_bank_levy_short_term_liabilities",
        "firm_ccl_electricity_kwh",
        "firm_ccl_gas_kwh",
        "firm_ccl_lpg_kg",
        "firm_ccl_other_kg",
        "firm_cps_coal_gj",
        "firm_cps_gas_kwh",
        "firm_cps_lpg_kg",
        "firm_egl_receipts_before_allowance",
        "firm_epl_profits",
        "firm_group_digital_services_revenues",
        "firm_group_uk_digital_services_revenues",
        "firm_landfill_tonnes_lower_rate",
        "firm_landfill_tonnes_standard_rate",
        "firm_lpg_kg",
        "firm_natural_gas_kg",
        "firm_packaging_household_tonnes_aluminium",
        "firm_packaging_household_tonnes_fibre_based_composite",
        "firm_packaging_household_tonnes_glass",
        "firm_packaging_household_tonnes_other",
        "firm_packaging_household_tonnes_paper_and_card",
        "firm_packaging_household_tonnes_plastic",
        "firm_packaging_household_tonnes_steel",
        "firm_packaging_household_tonnes_wood",
        "firm_pillar_two_excess_profit",
        "firm_plastic_packaging_tonnes_chargeable",
        "firm_protective_award_employees",
        "firm_rebated_gas_oil_litres",
        "firm_ring_fence_activated_allowance_brought_forward",
        "firm_ring_fence_financing_costs",
        "firm_ring_fence_investment_expenditure",
        "firm_ring_fence_profits",
        "firm_ring_fence_relevant_income",
        "firm_ring_fence_unactivated_allowance_brought_forward",
        "firm_rpd_profits",
        "firm_sap_weeks_at_earnings_related_rate",
        "firm_sap_weeks_at_prescribed_rate",
        "firm_sdil_litres_higher_rate",
        "firm_sdil_litres_lower_rate",
        "firm_shpp_weeks",
        "firm_smp_weeks_at_earnings_related_rate",
        "firm_smp_weeks_at_prescribed_rate",
        "firm_sncp_weeks",
        "firm_spbp_weeks",
        "firm_spp_weeks",
        "firm_ssp_waiting_weeks",
        "firm_ssp_weeks",
        "firm_ssp_weeks_below_lower_earnings_limit",
        "firm_uk_digital_services_revenues",
        "firm_uk_ets_emissions",
        "firm_uk_ets_free_allocation",
    }
)

# Firm inputs never uprated: rateable values (statutory list values, keyed at
# a revaluation), the identifier and weight, counts that are not headcounts,
# hours, days, shares, true-or-false inputs and categories.
FIRM_INPUTS_NEVER_UPRATED = frozenset(
    {
        "firm_aia_share",
        "firm_aia_transition_restricted_share",
        "firm_applies_partial_exemption_de_minimis",
        "firm_apprenticeship_levy_allowance_share",
        "firm_bank_levy_allowance_share",
        "firm_bank_surcharge_allowance_share",
        "firm_claims_employment_allowance",
        "firm_creative_relief_type",
        "firm_deductions_allowance_share",
        "firm_egl_allowance_share",
        "firm_employees",
        "firm_employees_above_auto_enrolment_upper_limit",
        "firm_employees_below_auto_enrolment_earnings_trigger",
        "firm_employees_below_secondary_threshold",
        "firm_excluded_from_flat_rate_scheme",
        "firm_flat_rate_category",
        "firm_flat_rate_first_year_share",
        "firm_flat_rate_relevant_goods_supplied",
        "firm_flat_rate_scheme_continuing_member",
        "firm_has_climate_change_agreement",
        "firm_id",
        "firm_in_england",
        "firm_in_freeport",
        "firm_is_bank",
        "firm_is_charity",
        "firm_is_film_studio",
        "firm_is_industrial_property",
        "firm_is_limited_cost_trader",
        "firm_is_live_music_venue",
        "firm_is_pub_or_live_music_venue",
        "firm_is_public_body",
        "firm_is_rhl_property",
        "firm_is_single_director_company",
        "firm_is_sme",
        "firm_is_tobacco_or_vape_shop",
        "firm_is_wales_higher_multiplier_excluded",
        "firm_is_wales_retail_property",
        "firm_largest_property_rateable_value",
        "firm_legal_form",
        "firm_low_paid_18_to_20_hours",
        "firm_low_paid_apprentice_hours",
        "firm_low_paid_hours",
        "firm_low_paid_under_18_hours",
        "firm_main_rate_first_year_allowance_share_from_1_january",
        "firm_months_empty",
        "firm_n_associated_companies",
        "firm_n_local_authorities",
        "firm_n_non_residential_purchases",
        "firm_n_properties",
        "firm_northern_ireland_district",
        "firm_northern_ireland_industrial_derating",
        "firm_off_payroll_deemed_workers",
        "firm_packaging_green_share",
        "firm_packaging_red_share",
        "firm_partners",
        "firm_pillar_two_in_scope",
        "firm_property_occupied",
        "firm_protective_award_days",
        "firm_rateable_value",
        "firm_rateable_value_march_2023",
        "firm_rateable_value_march_2026",
        "firm_rates_on_scottish_island",
        "firm_rates_relief_property_class",
        "firm_rd_in_ring_fence_trade",
        "firm_rdec_paye_nic_cap_supplied",
        "firm_region",
        "firm_retail_hospitality_leisure_cap_share",
        "firm_ring_fence_profits_supplied",
        "firm_rpdt_allowance_share",
        "firm_sba_first_year_use_share",
        "firm_sba_special_tax_site_share",
        "firm_second_largest_property_rateable_value",
        "firm_sic_section",
        "firm_small_profits_rate_excluded",
        "firm_special_tax_site",
        "firm_special_tax_site_employees",
        "firm_special_tax_site_rates_relief_share",
        "firm_special_tax_site_special_rate_share",
        "firm_termination_award_recipients",
        "firm_uses_flat_rate_scheme",
        "firm_vat_voluntarily_registered",
        "firm_weight",
    }
)

_FIELDS = {"data_year", "map_version"}
_OPTIONAL_FIELDS = {"source_data_year"}


@dataclass(frozen=True)
class FirmProjection:
    """A dataset's declaration that its firm table loads once.

    ``data_year`` is the year the firm table's values are for, and
    ``map_version`` the version of the firm inputs' ``uprating`` the dataset
    was built for. ``source_data_year``, on a table exported as of a later
    year, is the year of the data it was grown from, kept for labels and
    audits; it does not change how the table loads.
    """

    data_year: int
    map_version: int
    source_data_year: int | None = None

    def __post_init__(self) -> None:
        if type(self.data_year) is not int or not 1 <= self.data_year <= 9999:
            raise ValueError(
                "firm_projection data_year must be an integer year from 1 to 9999"
            )
        if type(self.map_version) is not int or self.map_version < 1:
            raise ValueError("firm_projection map_version must be a positive integer")
        if self.source_data_year is not None and (
            type(self.source_data_year) is not int
            or not 1 <= self.source_data_year <= self.data_year
        ):
            raise ValueError(
                "firm_projection source_data_year must be an integer year no "
                "later than data_year"
            )
        if self.map_version != FIRM_UPRATING_VERSION:
            raise ValueError(
                f"The dataset declares firm_projection map_version "
                f"{self.map_version}, but this policyengine-uk grows firm "
                f"inputs by version {FIRM_UPRATING_VERSION}. Rebuild the "
                "dataset for this version."
            )

    def as_dict(self) -> dict[str, int]:
        declaration = {"data_year": self.data_year, "map_version": self.map_version}
        if self.source_data_year is not None:
            declaration["source_data_year"] = self.source_data_year
        return declaration


def parse_firm_projection(value: object) -> FirmProjection | None:
    """Validate a declaration; None declares nothing."""
    if value is None or isinstance(value, FirmProjection):
        return value
    if not isinstance(value, Mapping) or not _FIELDS <= set(value) <= (
        _FIELDS | _OPTIONAL_FIELDS
    ):
        raise ValueError(
            "firm_projection must contain data_year and map_version, and may "
            "contain source_data_year"
        )
    return FirmProjection(
        value["data_year"], value["map_version"], value.get("source_data_year")
    )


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
