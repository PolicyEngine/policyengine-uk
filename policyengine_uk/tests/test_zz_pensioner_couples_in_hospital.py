"""Throwaway: print Council Tax Reduction for made-up couples with a hospital stay."""

import base64
import lzma
from itertools import product

import pytest

NATIONS = ("ENGLAND", "SCOTLAND", "WALES")
AA_DLA_STOPPED = "would_receive_aa_or_dla_care_but_for_hospital_stay"
OTHER_STOPPED = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CARER_STOPPED = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
CARED_FOR = "is_cared_for_by_carer_benefit_recipient"
CARER_KIND = "carer_benefit_for_caring_for_this_person"
KIND = "disability_benefit_stopped_by_hospital_stay"
CARERS = {
    "CA": ("receives_carers_allowance", "CARERS_ALLOWANCE"),
    "UC": ("has_uc_award_with_carer_element", "UNIVERSAL_CREDIT_CARER_ELEMENT"),
    "CSP": ("receives_carer_support_payment", "CARER_SUPPORT_PAYMENT"),
}
PENSION = {2015: 10_600, 2016: 11_000, 2017: 11_500, 2018: 11_850}
STOPPED_KINDS = {
    "PIP": "PERSONAL_INDEPENDENCE_PAYMENT",
    "ADP": "ADULT_DISABILITY_PAYMENT",
    "PADP": "PENSION_AGE_DISABILITY_PAYMENT",
    "SADLA": "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE",
}


def adult(age, benefit=None, stopped=False, carer=None, blind=False):
    """carer: (benefit, "paid" or "stopped") for the carer of this person."""
    return dict(age=age, benefit=benefit, stopped=stopped, carer=carer, blind=blind)


def home(group, nation, year, couple, applicant=None, residents=(), **more):
    """applicant: 0 or 1 for the partner named, or None. A resident is a person and,
    where he or she is a carer, the benefit; "family" is a child of the couple."""
    return dict(
        group=group,
        nation=nation,
        year=year,
        couple=couple,
        applicant=applicant,
        residents=list(residents),
        flip=False,
        named=True,
        stated=True,
        override=None,
        **more,
    )


def applicants():
    """(a) Which partner applies, and which is in hospital."""
    for nation, year, ages in product(
        NATIONS, (2015, 2018, 2021, 2023, 2026), ((75, 72), (75, 60), (75, 40), (75, 18))
    ):
        for patients, applicant, flip in product(
            ((0,), (1,), (0, 1), ()), (None, 0, 1), (False, True)
        ):
            for blind in ((), (0,), (1,)):
                if blind and (nation == "WALES" or year in (2018, 2021)):
                    continue
                older = "AA"
                younger = "AA" if ages[1] > 70 else "PIP"
                if younger == "PIP" and nation == "SCOTLAND" and year >= 2023:
                    younger = "ADP"
                couple = [
                    adult(ages[0], older, 0 in patients, blind=0 in blind),
                    adult(ages[1], younger, 1 in patients, blind=1 in blind),
                ]
                row = home("a", nation, year, couple, applicant)
                row["flip"] = flip
                yield row
                if applicant == 1 and ages[1] < 65 and not blind and not flip:
                    yield {**row, "override": "working-age scheme"}


def child_payment_partners():
    """(b) A partner of 16 to 18 on the child's payment."""
    for nation, year, age, rate, applicant in product(
        NATIONS,
        (2015, 2018, 2021, 2022, 2023, 2024, 2025, 2026),
        (16, 17, 18),
        ("LOWER", "MIDDLE", "HIGHER"),
        (None, 0, 1),
    ):
        if applicant == 1 and age < 18:
            continue
        benefits = ["DLA-" + rate]
        if nation == "SCOTLAND" and year >= 2022:
            benefits = ["CDP-" + rate] + (benefits if year < 2025 else [])
        for benefit, partner_stopped in product(benefits, (False, True)):
            for older in (
                adult(75, "AA"),
                adult(75, "AA", True),
                adult(68, "PIP", True),
                adult(75, "AA", carer=("CA", "stopped")),
                adult(75, None),
                adult(75, None, blind=True),
            ):
                partner = adult(age, benefit, partner_stopped)
                yield home("b1", nation, year, [older, partner], applicant)


def child_payment_residents():
    """(b) A resident of 16 to 18 on the child's payment, a child of the couple in
    education or somebody else."""
    for nation, year, age, rate, stopped, blind, family in product(
        NATIONS,
        (2015, 2021, 2022, 2023, 2025, 2026),
        (16, 17, 18),
        ("LOWER", "MIDDLE", "HIGHER"),
        (False, True),
        (False, True),
        (False, True),
    ):
        benefits = ["DLA-" + rate]
        if nation == "SCOTLAND" and year >= 2022:
            benefits = ["CDP-" + rate]
        for benefit, both in product(benefits, (False, True)):
            resident = adult(age, benefit, stopped, blind=blind)
            resident["family"] = family
            couple = [adult(75, "AA"), adult(72, "AA", not both)]
            if both:
                couple[1]["carer"] = ("CA", "stopped")
            yield home("b2", nation, year, couple, residents=[resident])


def carers():
    """(c) One or two carers, listed or not, with and without a resident who bars the
    premium, for older couples and for a partner on Child Disability Payment."""
    states = [None] + [(b, s) for b in CARERS for s in ("paid", "stopped")]
    for nation, year in product(NATIONS, (2015, 2016, 2017, 2024, 2025, 2026)):
        partners = ["AA", "PIP"]
        if nation == "SCOTLAND" and year >= 2022:
            partners = ["AA", "CDP-MIDDLE"]
        for partner, stops, first, second in product(
            partners, ((0,), (1,), (0, 1), ()), states, states
        ):
            if any(c and c[0] == "CSP" and year < 2024 for c in (first, second)):
                continue
            # Nobody is paid for looking after someone whose benefit stopped.
            if (0 in stops and first and first[1] == "paid") or (
                1 in stops and second and second[1] == "paid"
            ):
                continue
            if partner.startswith("CDP") and 1 in stops:
                continue
            ages = {"AA": 72, "PIP": 60, "CDP-MIDDLE": 18}
            for where_, bar in product(
                ("elsewhere", "at home"), (None, "adult", "stopped", "child payment")
            ):
                couple = [
                    adult(75, "AA", 0 in stops, first),
                    adult(ages[partner], partner, 1 in stops, second),
                ]
                residents = []
                if where_ == "at home":
                    for member, cared in enumerate(couple):
                        if cared["carer"] and cared["carer"][1] == "paid":
                            person = adult(50, "PIP", blind=False)
                            person["cares"] = cared["carer"][0]
                            residents.append(person)
                    if not residents:
                        continue
                if bar == "adult":
                    residents.append(adult(45))
                if bar == "stopped":
                    residents.append(adult(45, "PIP", True))
                if bar == "child payment":
                    if nation != "SCOTLAND" or year < 2022:
                        continue
                    residents.append(adult(18, "CDP-HIGHER"))
                row = home("c", nation, year, couple, residents=residents)
                yield row
                if where_ == "at home" and bar is None:
                    yield {**row, "named": False}
                    yield {**row, "stated": False}
                if any(c and c[1] == "stopped" for c in (first, second)) and (
                    bar is None and where_ == "elsewhere"
                ):
                    yield {**row, "stated": False}


def odd_couples():
    """Both partners named, the younger as head of the household, a younger partner who
    is a carer, a child's payment entered outside Scotland, and an Armed Forces
    Independence Payment."""
    for nation, year in product(NATIONS, (2016, 2022, 2024, 2025, 2026)):
        young = ["DLA-MIDDLE", "DLA-LOWER", "PIP"]
        if nation == "SCOTLAND" and year >= 2022:
            young = ["CDP-MIDDLE", "CDP-LOWER", "CDP-HIGHER"]
        elif year >= 2022:
            young = young + ["CDP-MIDDLE"]
        for benefit, older_stopped, older_benefit in product(
            young, (False, True), ("AA", "AFIP")
        ):
            if older_benefit == "AFIP" and older_stopped:
                continue
            for applicant, head in product((None, 0, 1, "both"), (None, 0, 1)):
                for blind in (False, True):
                    for older_carer, young_cares in (
                        (None, None),
                        (("CA", "stopped"), None),
                        (("CSP", "stopped"), None),
                        (("CSP", "paid"), "CSP"),
                        (("CA", "paid"), "CA"),
                    ):
                        if "CSP" in str(older_carer) and year < 2024:
                            continue
                        if older_stopped and older_carer and older_carer[1] == "paid":
                            continue
                        for young_carer in (None, ("CA", "paid"), ("CA", "stopped")):
                            if benefit.endswith("LOWER") and young_carer:
                                continue
                            if blind and (young_carer or head is not None):
                                continue
                            couple = [
                                adult(75, older_benefit, older_stopped, older_carer),
                                adult(18, benefit, carer=young_carer, blind=blind),
                            ]
                            if young_cares:
                                couple[1]["cares"] = young_cares
                            yield home("d", nation, year, couple, applicant, head=head)
        # A child's payment that a resident of 18 has entered outside Scotland.
        if nation != "SCOTLAND" and year >= 2022:
            for stopped, rate in product((0, 1), ("LOWER", "MIDDLE", "HIGHER")):
                couple = [adult(75, "AA", stopped == 0), adult(72, "AA", stopped == 1)]
                resident = adult(18, "CDP-" + rate)
                yield home("d", nation, year, couple, residents=[resident], head=None)


def younger_applicant():
    """The partner of working age makes the application, in Wales and in Kingston upon
    Thames, with and without a hospital stay."""
    for (nation, council), year, age, benefit in product(
        (("WALES", None), ("ENGLAND", "KINGSTON_UPON_THAMES")),
        (2015, 2016, 2018, 2021, 2023, 2025, 2026),
        (18, 45, 60),
        ("PIP", "DLA-MIDDLE"),
    ):
        for stays, pension, applicant, override in product(
            ((), (0,), (1,), (0, 1)),
            (None, 9_000),
            (None, 0, 1),
            (None, "working-age scheme"),
        ):
            couple = [
                adult(75, "AA", 0 in stays),
                adult(age, benefit, 1 in stays),
            ]
            if applicant != 1 and override:
                continue
            row = home("e", nation, year, couple, applicant)
            yield {**row, "council": council, "override": override, "pension": pension}


GROUPS = {
    "e": younger_applicant,
    "a": applicants,
    "b1": child_payment_partners,
    "b2": child_payment_residents,
    "c": carers,
    "d": odd_couples,
}


def entries(person, row, variables):
    year, nation = row["year"], row["nation"]
    facts = {"age": person["age"], "is_blind": person["blind"]}
    benefit = person["benefit"] or ""
    kind, _, rate = benefit.partition("-")
    facts[AA_DLA_STOPPED] = False
    facts[OTHER_STOPPED] = False
    if kind == "CDP":
        facts["has_transferred_to_cdp"] = True
    if person["stopped"]:
        if kind == "AA" or (kind == "DLA" and rate != "LOWER"):
            facts[AA_DLA_STOPPED] = True
        elif kind in STOPPED_KINDS:
            facts[OTHER_STOPPED] = True
            if row["stated"]:
                facts[KIND] = STOPPED_KINDS[kind]
    elif kind == "AA":
        facts["aa_category"] = "HIGHER"
    elif kind == "PIP":
        facts["pip_dl_category"] = "STANDARD"
    elif kind == "DLA":
        facts["dla_sc_category"] = rate
    elif kind == "CDP":
        if nation == "SCOTLAND":
            facts["cdp_care_category"] = rate
        else:
            facts["cdp_care"] = {"LOWER": 1_300, "MIDDLE": 4_000, "HIGHER": 6_000}[rate]
    elif kind == "AFIP":
        facts["armed_forces_independence_payment"] = 9_000
    elif kind == "ADP":
        facts["adp_daily_living"] = 5_000
    facts["receives_carers_allowance"] = person.get("cares") == "CA"
    facts["receives_carer_support_payment"] = person.get("cares") == "CSP"
    facts["has_uc_award_with_carer_element"] = person.get("cares") == "UC"
    carer = person["carer"]
    facts[CARER_STOPPED] = bool(carer) and carer[1] == "stopped"
    if row["named"]:
        facts[CARED_FOR] = bool(carer) and carer[1] == "paid"
    if carer and row["stated"]:
        facts[CARER_KIND] = CARERS[carer[0]][1]
    return {k: {year: v} for k, v in facts.items() if k in variables}


def situation(rows, variables):
    people, benunits, households = {}, {}, {}
    for number, row in rows:
        year, nation = row["year"], row["nation"]
        names = [f"{number}_0", f"{number}_1"]
        for i, name in enumerate(names):
            people[name] = {
                **entries(row["couple"][i], row, variables),
                "is_claimant_or_partner": {year: True},
                "private_pension_income": {
                    year: row.get("pension") or PENSION.get(year, 14_600)
                },
                "is_council_tax_reduction_applicant": {
                    year: row["applicant"] in (i, "both")
                },
            }
            if row.get("head") is not None:
                people[name]["is_household_head"] = {year: row["head"] == i}
        if row["flip"]:
            names = names[::-1]
            people[names[1]] = people.pop(names[1])
        family, others = list(names), []
        for i, resident in enumerate(row["residents"]):
            name = f"{number}_r{i}"
            child = resident.get("family", False)
            people[name] = {
                **entries(resident, row, variables),
                "is_claimant_or_partner": {year: not child},
            }
            if child:
                people[name]["current_education"] = {year: "UPPER_SECONDARY"}
                family.append(name)
            else:
                others.append(name)
        unit = {"would_claim_uc": {year: False}, "would_claim_pc": {year: False}}
        benunits[f"{number}_couple"] = {"members": family, **unit}
        if row["override"]:
            benunits[f"{number}_couple"]["council_tax_reduction_pensioner"] = {
                year: False
            }
        for name in others:
            benunits[f"{name}_alone"] = {"members": [name], **unit}
        households[f"{number}_home"] = {
            "members": names + family[2:] + others,
            "country": {year: nation},
            "region": {year: "SOUTH_EAST" if nation == "ENGLAND" else nation},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "council_tax": {year: 2_500 if year < 2021 else 3_000},
            "savings": {year: 0},
        }
        if row.get("council"):
            households[f"{number}_home"]["local_authority"] = {year: row["council"]}
    return {"people": people, "benunits": benunits, "households": households}


@pytest.mark.parametrize("group", GROUPS)
def test_print(group):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    variables = system.variables
    rows = list(enumerate(GROUPS[group]()))
    batches = {}
    for number, row in rows:
        key = (
            row["year"],
            row["named"],
            bool(row["override"]),
            row.get("head") is not None,
            row["nation"] != "SCOTLAND",
            bool(row.get("council")),
        )
        batches.setdefault(key, []).append((number, row))
    lines = {}
    for (year, *_), batch in batches.items():
        for start in range(0, len(batch), 1_500):
            part = batch[start : start + 1_500]
            built = situation(part, variables)
            simulation = Simulation(situation=built)
            units = list(built["benunits"])
            homes = list(built["households"])
            premium = (
                "council_tax_reduction_pensioner_severe_disability_premium"
                if "council_tax_reduction_pensioner_severe_disability_premium"
                in variables
                else "pension_age_severe_disability_premium"
            )
            severe = dict(zip(units, simulation.calculate(premium, year)))
            award = dict(
                zip(homes, simulation.calculate("council_tax_reduction", year))
            )
            net = dict(
                zip(homes, simulation.calculate("household_net_income", year))
            )
            for number, _ in part:
                lines[number] = (
                    f"{severe[f'{number}_couple']:.2f}",
                    f"{award[f'{number}_home']:.2f}",
                    f"{net[f'{number}_home'] - award[f'{number}_home']:.2f}",
                )
    columns = zip(*(lines[number] for number, _ in rows))
    packed = lzma.compress("|".join(" ".join(c) for c in columns).encode(), preset=9)
    text = base64.b85encode(packed).decode()
    # One line for each 380 characters.
    pytest.fail(
        "packed\n"
        + "\n".join(
            f"@@{group} {i // 380} {text[i : i + 380]}" for i in range(0, len(text), 380)
        ),
        pytrace=False,
    )
