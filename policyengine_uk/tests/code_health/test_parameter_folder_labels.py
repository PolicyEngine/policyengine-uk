"""Folder labels in the policy tree keep the capitals of names and abbreviations.

A folder is anything that holds parameters: a directory, a YAML file with
several parameters, a mapping inside one, or a bracket schedule. Its label
comes from its ``index.yaml``, from the first heading of its ``README.md``, or
from the ``metadata`` in the YAML file. A folder without a label is shown by
its name, with underscores as spaces and the first letter in capitals, which
loses the capitals of abbreviations and names: "Vat", "Northern ireland".

Labels are in sentence case (docs/engineering/parameter-descriptions.md). The
first test lists folders whose label or name once gave the wrong capitals, not
every folder that needs a label. Add a new folder there when its name holds an
abbreviation or the name of a place or organisation. The second test covers
every folder under ``gov`` that the files hold. The dynamics folders
``gov.simulation`` and ``gov.dynamic`` are left out, because the app shows them
apart from the policy tree.
"""

from pathlib import Path

import pytest
from policyengine_core.parameters import ParameterNode, ParameterScale

from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    create_economic_assumption_indices,
)
from policyengine_uk.parameters.gov.economic_assumptions.create_uk_total_growth import (
    add_uk_total_growth,
)

PARAMETERS = Path(__file__).parents[2] / "parameters"
DYNAMICS_FOLDERS = ("gov.simulation", "gov.dynamic")

FOLDER_LABELS = {
    # Top-level folders named by an abbreviation give the full name first.
    "gov.dcms": "Department for Culture, Media and Sport (DCMS)",
    "gov.dfc": "Department for Communities (DfC)",
    "gov.dwp": "Department for Work and Pensions (DWP)",
    "gov.hmrc": "HM Revenue and Customs (HMRC)",
    "gov.mod": "Ministry of Defence (MOD)",
    "gov.wra": "Welsh Revenue Authority (WRA)",
    # Directories.
    "gov.dcms.bbc.tv_licence": "TV licence",
    "gov.dfc.pip_supplementary_payment": "PIP supplementary payment",
    "gov.dft.bus.uncapped_single_fares": "Uncapped single bus fares",
    "gov.dft.nts": "NTS",
    "gov.dwp.bsp": "BSP",
    "gov.dwp.child_maintenance_service": "Child Maintenance Service",
    "gov.dwp.ssmg": "SSMG",
    "gov.dwp.state_pension.category_d": "Category D",
    "gov.economic_assumptions.local_authority_targets.ons_income": "ONS income",
    "gov.hmrc.alcohol_duty.rates_before_august_2023": "Rates before August 2023",
    "gov.hmrc.alcohol_duty.strength_limits_before_august_2023": (
        "Strength limits before August 2023"
    ),
    "gov.hmrc.cgt.badr": "BADR",
    "gov.hmrc.national_insurance.class_1.directors.full_year_category_a_2022_23": (
        "Full-year category A 2022–23"
    ),
    "gov.hmrc.tax_credit_covid_support_payment": (
        "Tax credit Covid-19 support payment"
    ),
    "gov.hmrc.vat": "VAT",
    "gov.local_authorities": "Local authorities",
    "gov.local_authorities.council_tax.band_d": "Band D",
    "gov.local_authorities.council_tax_reduction.pensioners.severe_disability_premium_counts_uc_carer_element": (
        "Severe disability premium counts UC carer element"
    ),
    "gov.local_authorities.domestic_rates": "Domestic rates",
    "gov.local_authorities.kingston_upon_thames": "Kingston upon Thames",
    "gov.northern_ireland": "Northern Ireland",
    "gov.northern_ireland.dfe": "DfE",
    "gov.ofgem.energy_price_guarantee_northern_ireland": (
        "Energy price guarantee Northern Ireland"
    ),
    "gov.scottish_government": "Scottish Government",
    "gov.social_security_scotland": "Social Security Scotland",
    "gov.social_security_scotland.pawhp": "PAWHP",
    "gov.treasury": "HM Treasury",
    # YAML files with several parameters, the mappings inside them, and bracket
    # schedules.
    "gov.dft.bus.boardings_per_trip": "Bus boardings per trip",
    "gov.dft.bus.local_bus_fares_index": "Local bus fares index",
    "gov.dft.bus.uncapped_single_fares.fare": ("Mean uncapped single bus fare by band"),
    "gov.dft.bus.uncapped_single_fares.share": (
        "Share of single tickets by uncapped fare band"
    ),
    "gov.dft.bus.yield_per_boarding": "Bus yield per boarding",
    "gov.dft.vehicle_excise_duty.first_year": "Vehicle excise duty first year",
    "gov.dft.vehicle_excise_duty.first_year_diesel_non_rde2": (
        "Vehicle excise duty first year diesel non RDE2"
    ),
    "gov.dft.vehicle_excise_duty.graduated": "Vehicle excise duty graduated",
    "gov.dwp.housing_benefit.hospital_severe_disability_premium.great_britain": (
        "Great Britain"
    ),
    "gov.dwp.housing_benefit.hospital_severe_disability_premium.northern_ireland": (
        "Northern Ireland"
    ),
    "gov.economic_assumptions.energy_prices.embedded_electricity_vat": (
        "Embedded electricity VAT"
    ),
    "gov.economic_assumptions.energy_prices.obr": "OBR",
    "gov.economic_assumptions.energy_prices.ons": "ONS",
    "gov.economic_assumptions.yoy_growth": "YoY growth",
    "gov.economic_assumptions.yoy_growth.finance_ni": "Finance NI",
    "gov.economic_assumptions.yoy_growth.obr": "OBR",
    "gov.economic_assumptions.yoy_growth.ons": "ONS",
    "gov.economic_assumptions.yoy_growth.orr": "ORR",
    "gov.economic_assumptions.yoy_growth.scottish_water": "Scottish Water",
    "gov.hmrc.gambling_duty.gaming.normal_six_month_bands": (
        "Normal six-month casino gaming duty bands"
    ),
}


def _folders(parent: ParameterNode):
    """Every folder below ``parent``, outside the dynamics folders."""
    for child in parent.children.values():
        if child.name in DYNAMICS_FOLDERS:
            continue
        if isinstance(child, (ParameterNode, ParameterScale)):
            yield child
        if isinstance(child, ParameterNode):
            yield from _folders(child)


def _shown_label(folder: ParameterNode | ParameterScale) -> str:
    """The folder's label or, without one, its name as it is shown."""
    label = folder.metadata.get("label")
    if label:
        return label
    name = folder.name.split(".")[-1].replace("_", " ")
    return name[:1].upper() + name[1:]


@pytest.fixture(scope="module")
def shown_labels() -> dict[str, str]:
    """The shown label of each folder under ``gov``, as the files give it."""
    tree = ParameterNode("", directory_path=str(PARAMETERS))
    return {folder.name: _shown_label(folder) for folder in _folders(tree.gov)}


@pytest.mark.parametrize("folder", FOLDER_LABELS)
def test_folder_label_keeps_its_capitals(folder, shown_labels):
    assert shown_labels[folder] == FOLDER_LABELS[folder]


def test_no_policy_folder_label_starts_with_a_small_letter(shown_labels):
    small = {
        folder: label for folder, label in shown_labels.items() if label[0].islower()
    }
    assert not small, f"Folder labels that start with a small letter: {small}"


def test_generated_growth_and_index_groups_keep_their_capitals():
    """The model makes the UK totals, and an index group for each growth group,
    after it reads the files. They need labels as the files' folders do."""
    growth = {"values": {"2021-01-01": 0.01, "2022-01-01": 0.02}}
    parameters = ParameterNode(
        "",
        data={
            "gov": {
                "economic_assumptions": {
                    "yoy_growth": {
                        "metadata": {"label": "YoY growth"},
                        "obr": {
                            "metadata": {"label": "OBR"},
                            "consumer_price_index": growth,
                            "average_earnings": growth,
                            "per_capita": {"gdp": growth},
                        },
                        "ons": {"metadata": {"label": "ONS"}, "population": growth},
                    }
                }
            }
        },
    )
    create_economic_assumption_indices(add_uk_total_growth(parameters))
    assumptions = parameters.gov.economic_assumptions
    assert {
        folder.name.removeprefix("gov.economic_assumptions."): _shown_label(folder)
        for folder in _folders(assumptions)
    } == {
        "yoy_growth": "YoY growth",
        "yoy_growth.obr": "OBR",
        "yoy_growth.obr.per_capita": "Per capita",
        "yoy_growth.ons": "ONS",
        "yoy_growth.uk_totals": "UK totals",
        "indices": "Indices",
        "indices.obr": "OBR",
        "indices.obr.per_capita": "Per capita",
        "indices.ons": "ONS",
        "indices.uk_totals": "UK totals",
    }
