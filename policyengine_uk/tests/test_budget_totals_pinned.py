"""household_tax, household_benefits and household_net_income stay exact.

household_tax and household_benefits read their terms from programs.yaml.
EXPECTED holds the three totals for thirteen hand-built households in four
years under four reforms, computed with the lists that the formula modules
held as literals at commit 46a60678ff52d829253572393abdcc6a03ceb6a7.

For 2023, the 2% additional Class 1 rate reduces tax and increases net
income by 1.25% of earnings over £50,270 for both high earners under
every reform (Health and Social Care Levy (Repeal) Act 2022 s.2). The
baseline and uprating totals for scottish_lone_parent instead include what
Scotland's working-age Council Tax Reduction route pays (SSI 2021/249 regs 13,
35, 42 and 57). In 2026 it pays £1,100 less 20% of £666.48, the income of
£11,347.28 (£7,700 of pay after the £25 a week disregard, plus the £3,647.28
Universal Credit child element) above the £10,680.80 applicable amount.

The Scottish lone parent receives Best Start Grant's Early Learning Payment
(£294.70 in 2023) and, from the model's 2024-25 coverage, 52 weeks of Best
Start Foods. The
Scottish pensioner qualifies for Winter Heating Payment through Pension
Credit. These additions use their full rates under baseline and council tax
abolition. The uprating and combined reforms scale them by 1.15 and 1.04,
respectively. The 2028 rates use the model's annual benefit CPI projections
and round to the nearest 5p each year.

The 2028 totals include the TV licence at £185.50, the forecast fee from April
2027 (#3284). That is £5.50 more tax and £5.50 less net income than at £180 for
every household but the Scottish pensioner, whose licence is free.

The Welsh working family, the Scottish lone parent and the Scottish pensioner
also receive the £100 Household Energy Payment in 2026 (default band D),
scaled by 1.15 under uprating and 1.04 under the combined reform.

In 2028 the pensioner couple also receives the Cold Weather Payment through
Pension Credit, which they get in no earlier year here (#435). The South West
averages 0.25 cold periods a winter, so it is 0.25 x £25 = £6.25, scaled by 1.15
to £7.1875 under uprating and by 1.04 to £6.50 under the combined reform.

The reforms switch on gov.contrib.abolish_council_tax, the two
gov.contrib.benefit_uprating rates, and a flat basic income, which the
uprating leaves out. The test compares with exact equality, because the
totals add the same float32 terms in the same order.

From policyengine-core 3.49.27, core adds the float32 terms of an ADD or
annual total in a float64 running total and rounds once to float32. That
moved 38 of these values, in 31 of the reform, year and household entries,
by one or two units in float32's last place, so EXPECTED holds the values
computed with core 3.50.2.
"""

import pytest

from policyengine_uk import Simulation

YEARS = (2023, 2025, 2026, 2028)

REFORMS = {
    "baseline": {},
    "abolish_council_tax": {"gov.contrib.abolish_council_tax": True},
    "uprating": {
        "gov.contrib.benefit_uprating.all": 0.05,
        "gov.contrib.benefit_uprating.non_sp": 0.1,
    },
    "abolish_uprating_basic_income": {
        "gov.contrib.abolish_council_tax": True,
        "gov.contrib.benefit_uprating.all": -0.03,
        "gov.contrib.benefit_uprating.non_sp": 0.07,
        "gov.contrib.ubi_center.basic_income.amount.flat": 40,
    },
}

# Each household: region, tenure, rent, council tax, main residence value,
# and its people.
HOUSEHOLDS = {
    "single_renter_london": dict(
        region="LONDON",
        tenure_type="RENT_PRIVATELY",
        rent=14_400,
        council_tax=1_500,
        people={"a": dict(age=30, employment_income=25_000)},
    ),
    "couple_two_children_uc": dict(
        region="NORTH_WEST",
        tenure_type="RENT_FROM_COUNCIL",
        rent=6_000,
        council_tax=1_400,
        would_claim_uc=True,
        people={
            "a": dict(age=34, employment_income=18_000),
            "b": dict(age=32),
            "c1": dict(age=3),
            "c2": dict(age=7),
        },
    ),
    "pensioner_couple": dict(
        region="SOUTH_WEST",
        tenure_type="OWNED_OUTRIGHT",
        council_tax=2_100,
        people={
            "a": dict(age=72, state_pension_reported=11_000),
            "b": dict(age=69, state_pension_reported=9_000),
        },
    ),
    "scottish_lone_parent": dict(
        region="SCOTLAND",
        tenure_type="RENT_FROM_HA",
        rent=5_200,
        council_tax=1_100,
        would_claim_uc=True,
        people={
            "a": dict(age=26, employment_income=9_000),
            "c1": dict(age=2),
        },
    ),
    "welsh_working_family": dict(
        region="WALES",
        tenure_type="OWNED_WITH_MORTGAGE",
        council_tax=1_800,
        people={
            "a": dict(age=38, employment_income=42_000),
            "b": dict(age=36, employment_income=21_000),
            "c1": dict(age=3),
        },
    ),
    "northern_ireland_owner": dict(
        region="NORTHERN_IRELAND",
        tenure_type="OWNED_OUTRIGHT",
        people={
            "a": dict(age=50, self_employment_income=38_000),
            "b": dict(age=48, employment_income=15_000),
        },
    ),
    "high_earner_south_east": dict(
        region="SOUTH_EAST",
        tenure_type="OWNED_WITH_MORTGAGE",
        council_tax=3_200,
        people={
            "a": dict(age=45, employment_income=160_000),
            "c1": dict(age=10),
            "c2": dict(age=13),
        },
    ),
    "unemployed_contributory_jsa": dict(
        region="WEST_MIDLANDS",
        tenure_type="RENT_PRIVATELY",
        rent=7_800,
        council_tax=1_300,
        people={"a": dict(age=27, jsa_contrib_reported=3_000)},
    ),
    "esa_and_reported_benefits": dict(
        region="NORTH_EAST",
        tenure_type="RENT_FROM_COUNCIL",
        rent=5_000,
        council_tax=1_200,
        people={
            "a": dict(age=55, esa_contrib_reported=5_000, iidb_reported=2_000),
            "b": dict(age=52, employment_income=12_000, afcs_reported=1_500),
        },
    ),
    "scottish_pensioner": dict(
        region="SCOTLAND",
        tenure_type="OWNED_OUTRIGHT",
        council_tax=1_600,
        people={"a": dict(age=81, state_pension_reported=12_500)},
    ),
    "large_family_yorkshire": dict(
        region="YORKSHIRE",
        tenure_type="RENT_PRIVATELY",
        rent=9_600,
        council_tax=1_500,
        would_claim_uc=True,
        people={
            "a": dict(age=40, employment_income=24_000),
            "b": dict(age=39),
            "c1": dict(age=1),
            "c2": dict(age=4),
            "c3": dict(age=9),
            "c4": dict(age=12),
        },
    ),
    "east_of_england_mixed": dict(
        region="EAST_OF_ENGLAND",
        tenure_type="OWNED_WITH_MORTGAGE",
        council_tax=2_000,
        people={
            "a": dict(age=63, employment_income=30_000, self_employment_income=8_000),
            "b": dict(age=67, state_pension_reported=10_500, bsp_reported=1_000),
        },
    ),
    # Owns a £3m main residence, so pays the High Value Council Tax
    # Surcharge from 2028.
    "london_high_value_owner": dict(
        region="LONDON",
        tenure_type="OWNED_OUTRIGHT",
        council_tax=3_800,
        main_residence_value=3_000_000,
        people={"a": dict(age=58, employment_income=180_000)},
    ),
}

HOUSEHOLD_INPUTS = (
    "region",
    "tenure_type",
    "rent",
    "council_tax",
    "main_residence_value",
)
OUTPUTS = ("household_tax", "household_benefits", "household_net_income")


def situation(year):
    """All the households above, as one situation for ``year``."""
    people, benunits, households = {}, {}, {}
    for key, spec in HOUSEHOLDS.items():
        members = []
        for person, inputs in spec["people"].items():
            name = f"{key}.{person}"
            people[name] = {var: {year: value} for var, value in inputs.items()}
            members.append(name)
        benunits[key] = {
            "members": members,
            "would_claim_uc": {year: spec.get("would_claim_uc", False)},
        }
        households[key] = {"members": members}
        for var in HOUSEHOLD_INPUTS:
            if var in spec:
                households[key][var] = {year: spec[var]}
    return {"people": people, "benunits": benunits, "households": households}


# (reform, year, household): (household_tax, household_benefits,
# household_net_income), from commit 46a60678, except as the docstring says.
EXPECTED = {
    ("baseline", 2023, "single_renter_london"): (
        5636.6044921875,
        201.0,
        19564.39453125,
    ),
    ("baseline", 2023, "couple_two_children_uc"): (
        3044.604736328125,
        18789.482421875,
        33744.87890625,
    ),
    ("baseline", 2023, "pensioner_couple"): (2259.0, 22177.880859375, 19918.880859375),
    ("baseline", 2023, "scottish_lone_parent"): (
        1259.0,
        15161.060546875,
        22902.060546875,
    ),
    ("baseline", 2023, "welsh_working_family"): (
        14074.2099609375,
        6699.0,
        55624.7890625,
    ),
    ("baseline", 2023, "northern_ireland_owner"): (8490.705078125, 600.0, 45109.296875),
    ("baseline", 2023, "high_earner_south_east"): (
        70354.6015625,
        2275.800048828125,
        91921.1953125,
    ),
    ("baseline", 2023, "unemployed_contributory_jsa"): (1459.0, 3201.0, 1742.0),
    ("baseline", 2023, "esa_and_reported_benefits"): (1359.0, 8701.0, 19342.0),
    ("baseline", 2023, "scottish_pensioner"): (
        1600.0,
        15621.2587890625,
        14021.2587890625,
    ),
    ("baseline", 2023, "large_family_yorkshire"): (
        5064.6044921875,
        19482.12109375,
        38417.515625,
    ),
    ("baseline", 2023, "east_of_england_mixed"): (
        9084.6044921875,
        12201.0,
        41116.39453125,
    ),
    ("baseline", 2023, "london_high_value_owner"): (
        78280.6015625,
        201.0,
        101920.3984375,
    ),
    ("baseline", 2025, "single_renter_london"): (5154.9033203125, 0.0, 19845.09765625),
    ("baseline", 2025, "couple_two_children_uc"): (
        2842.903076171875,
        18652.0625,
        33809.16015625,
    ),
    ("baseline", 2025, "pensioner_couple"): (2274.5, 22106.400390625, 19831.900390625),
    ("baseline", 2025, "scottish_lone_parent"): (
        1274.5,
        15560.416015625,
        23285.916015625,
    ),
    ("baseline", 2025, "welsh_working_family"): (
        12575.306640625,
        8074.60009765625,
        58499.296875,
    ),
    ("baseline", 2025, "northern_ireland_owner"): (7466.703125, 0.0, 45533.296875),
    ("baseline", 2025, "high_earner_south_east"): (
        69039.1015625,
        2251.60009765625,
        93212.4921875,
    ),
    ("baseline", 2025, "unemployed_contributory_jsa"): (1474.5, 3000.0, 1525.5),
    ("baseline", 2025, "esa_and_reported_benefits"): (1374.5, 8500.0, 19125.5),
    ("baseline", 2025, "scottish_pensioner"): (
        1600.0,
        15005.1513671875,
        13405.1513671875,
    ),
    ("baseline", 2025, "large_family_yorkshire"): (
        4622.9033203125,
        21061.541015625,
        40438.63671875,
    ),
    ("baseline", 2025, "east_of_england_mixed"): (
        8402.9033203125,
        11700.0,
        41297.09765625,
    ),
    ("baseline", 2025, "london_high_value_owner"): (76788.1015625, 0.0, 103211.8984375),
    ("baseline", 2026, "single_renter_london"): (
        5160.4033203125,
        100.0,
        19939.59765625,
    ),
    ("baseline", 2026, "couple_two_children_uc"): (
        2848.403076171875,
        19863.220703125,
        35014.81640625,
    ),
    ("baseline", 2026, "pensioner_couple"): (2280.0, 22386.83984375, 20106.83984375),
    ("baseline", 2026, "scottish_lone_parent"): (
        1280.0,
        16377.134765625,
        24097.134765625,
    ),
    ("baseline", 2026, "welsh_working_family"): (
        12580.806640625,
        8510.099609375,
        58929.296875,
    ),
    ("baseline", 2026, "northern_ireland_owner"): (7472.203125, 0.0, 45527.796875),
    ("baseline", 2026, "high_earner_south_east"): (
        69130.6015625,
        2437.39990234375,
        93306.8046875,
    ),
    ("baseline", 2026, "unemployed_contributory_jsa"): (1480.0, 3100.0, 1620.0),
    ("baseline", 2026, "esa_and_reported_benefits"): (1380.0, 8600.0, 19220.0),
    ("baseline", 2026, "scottish_pensioner"): (1600.0, 15448.47265625, 13848.47265625),
    ("baseline", 2026, "large_family_yorkshire"): (
        4628.4033203125,
        29562.759765625,
        48934.35546875,
    ),
    ("baseline", 2026, "east_of_england_mixed"): (
        8408.4033203125,
        11800.0,
        41391.59765625,
    ),
    ("baseline", 2026, "london_high_value_owner"): (
        76793.6015625,
        100.0,
        103306.3984375,
    ),
    ("baseline", 2028, "single_renter_london"): (5165.9033203125, 0.0, 19834.09765625),
    ("baseline", 2028, "couple_two_children_uc"): (
        2853.903076171875,
        21507.8984375,
        36653.99609375,
    ),
    ("baseline", 2028, "pensioner_couple"): (2285.5, 22579.568359375, 20294.068359375),
    ("baseline", 2028, "scottish_lone_parent"): (
        1285.5,
        17525.07421875,
        25239.57421875,
    ),
    ("baseline", 2028, "welsh_working_family"): (
        12586.306640625,
        8973.591796875,
        59387.2890625,
    ),
    ("baseline", 2028, "northern_ireland_owner"): (7477.703125, 0.0, 45522.296875),
    ("baseline", 2028, "high_earner_south_east"): (
        69300.1015625,
        2501.4619140625,
        93201.3671875,
    ),
    ("baseline", 2028, "unemployed_contributory_jsa"): (1485.5, 3000.0, 1514.5),
    ("baseline", 2028, "esa_and_reported_benefits"): (1385.5, 8500.0, 19114.5),
    ("baseline", 2028, "scottish_pensioner"): (
        1600.0,
        15817.9716796875,
        14217.9716796875,
    ),
    ("baseline", 2028, "large_family_yorkshire"): (
        4633.9033203125,
        31807.14453125,
        51173.2421875,
    ),
    ("baseline", 2028, "east_of_england_mixed"): (
        8413.9033203125,
        11700.0,
        41286.09765625,
    ),
    ("baseline", 2028, "london_high_value_owner"): (80299.1015625, 0.0, 99700.8984375),
    ("abolish_council_tax", 2023, "single_renter_london"): (
        4136.6044921875,
        201.0,
        21064.39453125,
    ),
    ("abolish_council_tax", 2023, "couple_two_children_uc"): (
        1644.604736328125,
        18789.482421875,
        35144.87890625,
    ),
    ("abolish_council_tax", 2023, "pensioner_couple"): (159.0, 20701.0, 20542.0),
    ("abolish_council_tax", 2023, "scottish_lone_parent"): (
        159.0,
        14354.9404296875,
        23195.94140625,
    ),
    ("abolish_council_tax", 2023, "welsh_working_family"): (
        12274.2099609375,
        6699.0,
        57424.7890625,
    ),
    ("abolish_council_tax", 2023, "northern_ireland_owner"): (
        8490.705078125,
        600.0,
        45109.296875,
    ),
    ("abolish_council_tax", 2023, "high_earner_south_east"): (
        67154.6015625,
        2275.800048828125,
        95121.1953125,
    ),
    ("abolish_council_tax", 2023, "unemployed_contributory_jsa"): (
        159.0,
        3201.0,
        3042.0,
    ),
    ("abolish_council_tax", 2023, "esa_and_reported_benefits"): (
        159.0,
        8701.0,
        20542.0,
    ),
    ("abolish_council_tax", 2023, "scottish_pensioner"): (
        0.0,
        14266.5615234375,
        14266.5615234375,
    ),
    ("abolish_council_tax", 2023, "large_family_yorkshire"): (
        3564.604736328125,
        19482.12109375,
        39917.515625,
    ),
    ("abolish_council_tax", 2023, "east_of_england_mixed"): (
        7084.6044921875,
        12201.0,
        43116.39453125,
    ),
    ("abolish_council_tax", 2023, "london_high_value_owner"): (
        74480.6015625,
        201.0,
        105720.3984375,
    ),
    ("abolish_council_tax", 2025, "single_renter_london"): (
        3654.903076171875,
        0.0,
        21345.09765625,
    ),
    ("abolish_council_tax", 2025, "couple_two_children_uc"): (
        1442.9031982421875,
        18652.0625,
        35209.16015625,
    ),
    ("abolish_council_tax", 2025, "pensioner_couple"): (174.5, 20200.0, 20025.5),
    ("abolish_council_tax", 2025, "scottish_lone_parent"): (
        174.5,
        14645.0,
        23470.5,
    ),
    ("abolish_council_tax", 2025, "welsh_working_family"): (
        10775.306640625,
        8074.60009765625,
        60299.296875,
    ),
    ("abolish_council_tax", 2025, "northern_ireland_owner"): (
        7466.703125,
        0.0,
        45533.296875,
    ),
    ("abolish_council_tax", 2025, "high_earner_south_east"): (
        65839.1015625,
        2251.60009765625,
        96412.4921875,
    ),
    ("abolish_council_tax", 2025, "unemployed_contributory_jsa"): (
        174.5,
        3000.0,
        2825.5,
    ),
    ("abolish_council_tax", 2025, "esa_and_reported_benefits"): (
        174.5,
        8500.0,
        20325.5,
    ),
    ("abolish_council_tax", 2025, "scottish_pensioner"): (
        0.0,
        13488.0263671875,
        13488.0263671875,
    ),
    ("abolish_council_tax", 2025, "large_family_yorkshire"): (
        3122.9033203125,
        21061.541015625,
        41938.63671875,
    ),
    ("abolish_council_tax", 2025, "east_of_england_mixed"): (
        6402.9033203125,
        11700.0,
        43297.09765625,
    ),
    ("abolish_council_tax", 2025, "london_high_value_owner"): (
        72988.1015625,
        0.0,
        107011.8984375,
    ),
    ("abolish_council_tax", 2026, "single_renter_london"): (
        3660.403076171875,
        100.0,
        21439.59765625,
    ),
    ("abolish_council_tax", 2026, "couple_two_children_uc"): (
        1448.4031982421875,
        19863.220703125,
        36414.81640625,
    ),
    ("abolish_council_tax", 2026, "pensioner_couple"): (180.0, 20300.0, 20120.0),
    ("abolish_council_tax", 2026, "scottish_lone_parent"): (
        180.0,
        15410.4306640625,
        24230.4296875,
    ),
    ("abolish_council_tax", 2026, "welsh_working_family"): (
        10780.806640625,
        8510.099609375,
        60729.296875,
    ),
    ("abolish_council_tax", 2026, "northern_ireland_owner"): (
        7472.203125,
        0.0,
        45527.796875,
    ),
    ("abolish_council_tax", 2026, "high_earner_south_east"): (
        65930.6015625,
        2437.39990234375,
        96506.8046875,
    ),
    ("abolish_council_tax", 2026, "unemployed_contributory_jsa"): (
        180.0,
        3100.0,
        2920.0,
    ),
    ("abolish_council_tax", 2026, "esa_and_reported_benefits"): (
        180.0,
        8600.0,
        20420.0,
    ),
    ("abolish_council_tax", 2026, "scottish_pensioner"): (
        0.0,
        13862.916015625,
        13862.916015625,
    ),
    ("abolish_council_tax", 2026, "large_family_yorkshire"): (
        3128.4033203125,
        29562.759765625,
        50434.35546875,
    ),
    ("abolish_council_tax", 2026, "east_of_england_mixed"): (
        6408.4033203125,
        11800.0,
        43391.59765625,
    ),
    ("abolish_council_tax", 2026, "london_high_value_owner"): (
        72993.6015625,
        100.0,
        107106.3984375,
    ),
    ("abolish_council_tax", 2028, "single_renter_london"): (
        3665.903076171875,
        0.0,
        21334.09765625,
    ),
    ("abolish_council_tax", 2028, "couple_two_children_uc"): (
        1453.9031982421875,
        21507.8984375,
        38053.99609375,
    ),
    ("abolish_council_tax", 2028, "pensioner_couple"): (
        185.5,
        20479.568359375,
        20294.068359375,
    ),
    ("abolish_council_tax", 2028, "scottish_lone_parent"): (
        185.5,
        16459.6328125,
        25274.1328125,
    ),
    ("abolish_council_tax", 2028, "welsh_working_family"): (
        10786.306640625,
        8973.591796875,
        61187.2890625,
    ),
    ("abolish_council_tax", 2028, "northern_ireland_owner"): (
        7477.703125,
        0.0,
        45522.296875,
    ),
    ("abolish_council_tax", 2028, "high_earner_south_east"): (
        66100.1015625,
        2501.4619140625,
        96401.3671875,
    ),
    ("abolish_council_tax", 2028, "unemployed_contributory_jsa"): (
        185.5,
        3000.0,
        2814.5,
    ),
    ("abolish_council_tax", 2028, "esa_and_reported_benefits"): (
        185.5,
        8500.0,
        20314.5,
    ),
    ("abolish_council_tax", 2028, "scottish_pensioner"): (
        0.0,
        14217.9716796875,
        14217.9716796875,
    ),
    ("abolish_council_tax", 2028, "large_family_yorkshire"): (
        3133.9033203125,
        31807.14453125,
        52673.2421875,
    ),
    ("abolish_council_tax", 2028, "east_of_england_mixed"): (
        6413.9033203125,
        11700.0,
        43286.09765625,
    ),
    ("abolish_council_tax", 2028, "london_high_value_owner"): (
        72999.1015625,
        0.0,
        107000.8984375,
    ),
    ("uprating", 2023, "single_renter_london"): (
        5636.6044921875,
        231.14999389648438,
        19594.546875,
    ),
    ("uprating", 2023, "couple_two_children_uc"): (
        3044.604736328125,
        21607.90625,
        36563.30078125,
    ),
    ("uprating", 2023, "pensioner_couple"): (2259.0, 23504.5625, 21245.5625),
    ("uprating", 2023, "scottish_lone_parent"): (
        1259.0,
        17435.21875,
        25176.21875,
    ),
    ("uprating", 2023, "welsh_working_family"): (
        14074.2099609375,
        7703.85009765625,
        56629.640625,
    ),
    ("uprating", 2023, "northern_ireland_owner"): (8490.705078125, 690.0, 45199.296875),
    ("uprating", 2023, "high_earner_south_east"): (
        70354.6015625,
        2617.170166015625,
        92262.5703125,
    ),
    ("uprating", 2023, "unemployed_contributory_jsa"): (
        1459.0,
        3681.14990234375,
        2222.14990234375,
    ),
    ("uprating", 2023, "esa_and_reported_benefits"): (
        1359.0,
        10006.150390625,
        20647.150390625,
    ),
    ("uprating", 2023, "scottish_pensioner"): (
        1600.0,
        16714.447265625,
        15114.447265625,
    ),
    ("uprating", 2023, "large_family_yorkshire"): (
        5064.6044921875,
        22404.439453125,
        41339.83203125,
    ),
    ("uprating", 2023, "east_of_england_mixed"): (
        9084.6044921875,
        12981.150390625,
        41896.54296875,
    ),
    ("uprating", 2023, "london_high_value_owner"): (
        78280.6015625,
        231.14999389648438,
        101950.5546875,
    ),
    ("uprating", 2025, "single_renter_london"): (5154.9033203125, 0.0, 19845.09765625),
    ("uprating", 2025, "couple_two_children_uc"): (
        2842.903076171875,
        21449.87109375,
        36606.96875,
    ),
    ("uprating", 2025, "pensioner_couple"): (2274.5, 23422.359375, 21147.859375),
    ("uprating", 2025, "scottish_lone_parent"): (
        1274.5,
        17894.478515625,
        25619.978515625,
    ),
    ("uprating", 2025, "welsh_working_family"): (
        12575.306640625,
        9285.7900390625,
        59710.484375,
    ),
    ("uprating", 2025, "northern_ireland_owner"): (7466.703125, 0.0, 45533.296875),
    ("uprating", 2025, "high_earner_south_east"): (
        69039.1015625,
        2589.340087890625,
        93550.2421875,
    ),
    ("uprating", 2025, "unemployed_contributory_jsa"): (1474.5, 3450.0, 1975.5),
    ("uprating", 2025, "esa_and_reported_benefits"): (1374.5, 9775.0, 20400.5),
    ("uprating", 2025, "scottish_pensioner"): (
        1600.0,
        16005.923828125,
        14405.923828125,
    ),
    ("uprating", 2025, "large_family_yorkshire"): (
        4622.9033203125,
        24220.771484375,
        43597.87109375,
    ),
    ("uprating", 2025, "east_of_england_mixed"): (
        8402.9033203125,
        12405.0,
        42002.09765625,
    ),
    ("uprating", 2025, "london_high_value_owner"): (76788.1015625, 0.0, 103211.8984375),
    ("uprating", 2026, "single_renter_london"): (
        5160.4033203125,
        115.0,
        19954.59765625,
    ),
    ("uprating", 2026, "couple_two_children_uc"): (
        2848.403076171875,
        22842.703125,
        37994.30078125,
    ),
    ("uprating", 2026, "pensioner_couple"): (2280.0, 23744.865234375, 21464.865234375),
    ("uprating", 2026, "scottish_lone_parent"): (
        1280.0,
        18833.705078125,
        26553.705078125,
    ),
    ("uprating", 2026, "welsh_working_family"): (
        12580.806640625,
        9786.615234375,
        60205.8125,
    ),
    ("uprating", 2026, "northern_ireland_owner"): (7472.203125, 0.0, 45527.796875),
    ("uprating", 2026, "high_earner_south_east"): (
        69130.6015625,
        2803.009765625,
        93672.4140625,
    ),
    ("uprating", 2026, "unemployed_contributory_jsa"): (1480.0, 3565.0, 2085.0),
    ("uprating", 2026, "esa_and_reported_benefits"): (1380.0, 9890.0, 20510.0),
    ("uprating", 2026, "scottish_pensioner"): (
        1600.0,
        16515.744140625,
        14915.744140625,
    ),
    ("uprating", 2026, "large_family_yorkshire"): (
        4628.4033203125,
        33997.171875,
        53368.76953125,
    ),
    ("uprating", 2026, "east_of_england_mixed"): (
        8408.4033203125,
        12520.0,
        42111.59765625,
    ),
    ("uprating", 2026, "london_high_value_owner"): (
        76793.6015625,
        115.0,
        103321.3984375,
    ),
    ("uprating", 2028, "single_renter_london"): (5165.9033203125, 0.0, 19834.09765625),
    ("uprating", 2028, "couple_two_children_uc"): (
        2853.903076171875,
        24734.08203125,
        39880.1796875,
    ),
    ("uprating", 2028, "pensioner_couple"): (2285.5, 23966.50390625, 21681.00390625),
    ("uprating", 2028, "scottish_lone_parent"): (1285.5, 20153.8359375, 27868.3359375),
    ("uprating", 2028, "welsh_working_family"): (
        12586.306640625,
        10319.630859375,
        60733.328125,
    ),
    ("uprating", 2028, "northern_ireland_owner"): (7477.703125, 0.0, 45522.296875),
    ("uprating", 2028, "high_earner_south_east"): (
        69300.1015625,
        2876.68115234375,
        93576.5859375,
    ),
    ("uprating", 2028, "unemployed_contributory_jsa"): (1485.5, 3450.0, 1964.5),
    ("uprating", 2028, "esa_and_reported_benefits"): (1385.5, 9775.0, 20389.5),
    ("uprating", 2028, "scottish_pensioner"): (
        1600.0,
        16940.66796875,
        15340.66796875,
    ),
    ("uprating", 2028, "large_family_yorkshire"): (
        4633.9033203125,
        36578.21484375,
        55944.3125,
    ),
    ("uprating", 2028, "east_of_england_mixed"): (
        8413.9033203125,
        12405.0,
        41991.09765625,
    ),
    ("uprating", 2028, "london_high_value_owner"): (80299.1015625, 0.0, 99700.8984375),
    ("abolish_uprating_basic_income", 2023, "single_renter_london"): (
        4136.6044921875,
        2289.0400390625,
        23152.43359375,
    ),
    ("abolish_uprating_basic_income", 2023, "couple_two_children_uc"): (
        1644.604736328125,
        27861.0625,
        44216.45703125,
    ),
    ("abolish_uprating_basic_income", 2023, "pensioner_couple"): (
        159.0,
        24289.0390625,
        24130.0390625,
    ),
    ("abolish_uprating_basic_income", 2023, "scottish_lone_parent"): (
        159.0,
        19089.138671875,
        27930.138671875,
    ),
    ("abolish_uprating_basic_income", 2023, "welsh_working_family"): (
        12274.2099609375,
        13206.9599609375,
        63932.75,
    ),
    ("abolish_uprating_basic_income", 2023, "northern_ireland_owner"): (
        8490.705078125,
        4784.0,
        49293.296875,
    ),
    ("abolish_uprating_basic_income", 2023, "high_earner_south_east"): (
        67154.6015625,
        8606.83203125,
        101452.2265625,
    ),
    ("abolish_uprating_basic_income", 2023, "unemployed_contributory_jsa"): (
        159.0,
        5409.0400390625,
        5250.0400390625,
    ),
    ("abolish_uprating_basic_income", 2023, "esa_and_reported_benefits"): (
        159.0,
        13209.0400390625,
        25050.0390625,
    ),
    ("abolish_uprating_basic_income", 2023, "scottish_pensioner"): (
        0.0,
        16042.2236328125,
        16042.2236328125,
    ),
    ("abolish_uprating_basic_income", 2023, "large_family_yorkshire"): (
        3564.604736328125,
        32741.40625,
        53176.80078125,
    ),
    ("abolish_uprating_basic_income", 2023, "east_of_england_mixed"): (
        7084.6044921875,
        16114.0400390625,
        47029.43359375,
    ),
    ("abolish_uprating_basic_income", 2023, "london_high_value_owner"): (
        74480.6015625,
        2289.0400390625,
        107808.4453125,
    ),
    ("abolish_uprating_basic_income", 2025, "single_renter_london"): (
        3654.903076171875,
        2080.0,
        23425.09765625,
    ),
    ("abolish_uprating_basic_income", 2025, "couple_two_children_uc"): (
        1442.9031982421875,
        27718.14453125,
        44275.2421875,
    ),
    ("abolish_uprating_basic_income", 2025, "pensioner_couple"): (
        174.5,
        23768.0,
        23593.5,
    ),
    ("abolish_uprating_basic_income", 2025, "scottish_lone_parent"): (
        174.5,
        19390.80078125,
        28216.30078125,
    ),
    ("abolish_uprating_basic_income", 2025, "welsh_working_family"): (
        10775.306640625,
        14637.583984375,
        66862.28125,
    ),
    ("abolish_uprating_basic_income", 2025, "northern_ireland_owner"): (
        7466.703125,
        4160.0,
        49693.296875,
    ),
    ("abolish_uprating_basic_income", 2025, "high_earner_south_east"): (
        65839.1015625,
        8581.6640625,
        102742.5546875,
    ),
    ("abolish_uprating_basic_income", 2025, "unemployed_contributory_jsa"): (
        174.5,
        5200.0,
        5025.5,
    ),
    ("abolish_uprating_basic_income", 2025, "esa_and_reported_benefits"): (
        174.5,
        13000.0,
        24825.5,
    ),
    ("abolish_uprating_basic_income", 2025, "scottish_pensioner"): (
        0.0,
        15232.546875,
        15232.546875,
    ),
    ("abolish_uprating_basic_income", 2025, "large_family_yorkshire"): (
        3122.9033203125,
        34384.00390625,
        55261.1015625,
    ),
    ("abolish_uprating_basic_income", 2025, "east_of_england_mixed"): (
        6402.9033203125,
        15593.0,
        47190.09765625,
    ),
    ("abolish_uprating_basic_income", 2025, "london_high_value_owner"): (
        72988.1015625,
        2080.0,
        109091.8984375,
    ),
    ("abolish_uprating_basic_income", 2026, "single_renter_london"): (
        3660.403076171875,
        2184.0,
        23523.59765625,
    ),
    ("abolish_uprating_basic_income", 2026, "couple_two_children_uc"): (
        1448.4031982421875,
        28977.75,
        45529.34765625,
    ),
    ("abolish_uprating_basic_income", 2026, "pensioner_couple"): (
        180.0,
        23872.0,
        23692.0,
    ),
    ("abolish_uprating_basic_income", 2026, "scottish_lone_parent"): (
        180.0,
        20186.84765625,
        29006.84765625,
    ),
    ("abolish_uprating_basic_income", 2026, "welsh_working_family"): (
        10780.806640625,
        15090.50390625,
        67309.6953125,
    ),
    ("abolish_uprating_basic_income", 2026, "northern_ireland_owner"): (
        7472.203125,
        4160.0,
        49687.796875,
    ),
    ("abolish_uprating_basic_income", 2026, "high_earner_south_east"): (
        65930.6015625,
        8774.8955078125,
        102844.2890625,
    ),
    ("abolish_uprating_basic_income", 2026, "unemployed_contributory_jsa"): (
        180.0,
        5304.0,
        5124.0,
    ),
    ("abolish_uprating_basic_income", 2026, "esa_and_reported_benefits"): (
        180.0,
        13104.0,
        24924.0,
    ),
    ("abolish_uprating_basic_income", 2026, "scottish_pensioner"): (
        0.0,
        15622.4326171875,
        15622.4326171875,
    ),
    ("abolish_uprating_basic_income", 2026, "large_family_yorkshire"): (
        3128.4033203125,
        43225.26953125,
        64096.86328125,
    ),
    ("abolish_uprating_basic_income", 2026, "east_of_england_mixed"): (
        6408.4033203125,
        15697.0,
        47288.59765625,
    ),
    ("abolish_uprating_basic_income", 2026, "london_high_value_owner"): (
        72993.6015625,
        2184.0,
        109190.3984375,
    ),
    ("abolish_uprating_basic_income", 2028, "single_renter_london"): (
        3665.903076171875,
        2080.0,
        23414.09765625,
    ),
    ("abolish_uprating_basic_income", 2028, "couple_two_children_uc"): (
        1453.9031982421875,
        30688.21484375,
        47234.3125,
    ),
    ("abolish_uprating_basic_income", 2028, "pensioner_couple"): (
        185.5,
        24058.751953125,
        23873.251953125,
    ),
    ("abolish_uprating_basic_income", 2028, "scottish_lone_parent"): (
        185.5,
        21278.01953125,
        30092.51953125,
    ),
    ("abolish_uprating_basic_income", 2028, "welsh_working_family"): (
        10786.306640625,
        15572.53515625,
        67786.2265625,
    ),
    ("abolish_uprating_basic_income", 2028, "northern_ireland_owner"): (
        7477.703125,
        4160.0,
        49682.296875,
    ),
    ("abolish_uprating_basic_income", 2028, "high_earner_south_east"): (
        66100.1015625,
        8841.5205078125,
        102741.4140625,
    ),
    ("abolish_uprating_basic_income", 2028, "unemployed_contributory_jsa"): (
        185.5,
        5200.0,
        5014.5,
    ),
    ("abolish_uprating_basic_income", 2028, "esa_and_reported_benefits"): (
        185.5,
        13000.0,
        24814.5,
    ),
    ("abolish_uprating_basic_income", 2028, "scottish_pensioner"): (
        0.0,
        15991.6904296875,
        15991.6904296875,
    ),
    ("abolish_uprating_basic_income", 2028, "large_family_yorkshire"): (
        3133.9033203125,
        45559.4296875,
        66425.5234375,
    ),
    ("abolish_uprating_basic_income", 2028, "east_of_england_mixed"): (
        6413.9033203125,
        15593.0,
        47179.09765625,
    ),
    ("abolish_uprating_basic_income", 2028, "london_high_value_owner"): (
        72999.1015625,
        2080.0,
        109080.8984375,
    ),
}


@pytest.mark.parametrize("reform_name", list(REFORMS))
@pytest.mark.parametrize("year", YEARS)
def test_budget_totals_match_pinned_values(reform_name, year):
    sim = Simulation(situation=situation(year), reform=REFORMS[reform_name] or None)
    actual = {
        output: [float(value) for value in sim.calculate(output, year)]
        for output in OUTPUTS
    }
    mismatches = []
    for i, household in enumerate(HOUSEHOLDS):
        expected = EXPECTED[(reform_name, year, household)]
        got = tuple(actual[output][i] for output in OUTPUTS)
        if got != expected:
            mismatches.append(f"{household}: expected {expected}, got {got}")
    assert not mismatches, "\n".join(mismatches)


def test_pinned_grid_is_complete():
    assert len(HOUSEHOLDS) >= 13
    assert set(EXPECTED) == {
        (reform, year, household)
        for reform in REFORMS
        for year in YEARS
        for household in HOUSEHOLDS
    }
