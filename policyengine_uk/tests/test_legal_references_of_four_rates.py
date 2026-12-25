"""The provision each rate cites is the one that sets it.

Each case gives the amount in the cited text and the day the parameter takes it.
"""

from pathlib import Path

import pytest
import yaml

import policyengine_uk

GOV = Path(policyengine_uk.__file__).parent / "parameters" / "gov"
LAW = "https://www.legislation.gov.uk/"
CASES = [
    # Up-rating Order 2022 art. 30(2)(e): "in paragraph (8) for £37.70
    # substitute £38.85". Art. 30(2)(c) sets the severe disability addition.
    (
        "dwp/pension_credit/guarantee_credit/carer/addition",
        "2022-04-01",
        38.85,
        "The Social Security Benefits Up-rating Order 2022",
        "uksi/2022/292/article/30/made#article-30-2-e",
    ),
    (
        "dwp/pension_credit/guarantee_credit/severe_disability/addition",
        "2022-04-01",
        69.4,
        "The Social Security Benefits Up-rating Order 2022",
        "uksi/2022/292/article/30/made#article-30-2-c",
    ),
    # Reg. 5(a) is the enhanced rate and reg. 5(b) the rate in other cases.
    (
        "hmrc/child_benefit/amount/eldest",
        "2021-04-12",
        21.15,
        "Up-rating Regulations 2021(5)(a)",
        "uksi/2021/156/regulation/5/made",
    ),
    (
        "hmrc/child_benefit/amount/additional",
        "2021-04-12",
        14,
        "Up-rating Regulations 2021(5)(b)",
        "uksi/2021/156/regulation/5/made",
    ),
    # Paragraph 1 has the condition, and paragraph 2 the deadline for applying.
    (
        "social_security_scotland/best_start_grant/pregnancy_minimum_weeks",
        "2018-12-10",
        24,
        "schedule 2, paragraph 1(d)(i)(aa)",
        "ssi/2018/370/schedule/2/paragraph/1#schedule-2-paragraph-1-d-i-aa",
    ),
]
DIVIDEND_ALLOWANCE = [
    ("2016-04-06", 5_000, "Finance Act 2016 s. 5", "ukpga/2016/24/section/5"),
    (
        "2018-04-06",
        2_000,
        "Finance (No. 2) Act 2017 s. 8",
        "ukpga/2017/32/section/8/enacted",
    ),
    (
        "2023-04-06",
        1_000,
        "Finance Act 2023 s. 7 (1) and (2)",
        "ukpga/2023/1/section/7/enacted",
    ),
    (
        "2024-04-06",
        500,
        "Finance Act 2023 s. 7 (3) and (4)",
        "ukpga/2023/1/section/7/enacted",
    ),
]


def read(name):
    text = (GOV / f"{name}.yaml").read_text(encoding="utf-8")
    parameter = yaml.safe_load(text)
    return parameter["metadata"]["reference"], {
        str(day): entry if isinstance(entry, dict) else {"value": entry}
        for day, entry in parameter["values"].items()
    }


@pytest.mark.parametrize("name, day, amount, title, path", CASES)
def test_general_reference(name, day, amount, title, path):
    references, values = read(name)
    assert values[day]["value"] == amount
    titles = [r["title"] for r in references if r["href"] == LAW + path]
    assert len(titles) == 1 and titles[0].endswith(title)


@pytest.mark.parametrize("day, amount, title, path", DIVIDEND_ALLOWANCE)
def test_dividend_allowance_reference(day, amount, title, path):
    _, values = read("hmrc/income_tax/allowances/dividend_allowance")
    assert values[day] == {
        "value": amount,
        "reference": [{"title": title, "href": LAW + path}],
    }
