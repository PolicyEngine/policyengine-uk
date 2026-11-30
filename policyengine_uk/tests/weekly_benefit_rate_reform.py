"""Expose weekly rates and their dated timelines to policy YAML tests."""

import numpy as np
from policyengine_core.reforms import Reform

from policyengine_uk.model_api import YEAR, Person, Variable


class benefit_rate_day(Variable):
    label = "Day in April for the weekly rate check"
    value_type = int
    entity = Person
    definition_period = YEAR
    default_value = 30


def weekly_rate_variable(name, timeline):
    def formula(person, period, parameters):
        days = person("benefit_rate_day", period)
        return np.array(
            [
                next(
                    entry.value
                    for entry in timeline
                    if entry.instant_str <= f"{period.start.year}-04-{day:02d}"
                )
                for day in days
            ]
        )

    return type(
        name,
        (Variable,),
        {
            "label": "Weekly rate on the specified April date",
            "value_type": float,
            "entity": Person,
            "definition_period": YEAR,
            "formula": formula,
        },
    )


class expose_weekly_benefit_rates(Reform):
    def apply(self):
        timelines = self.baseline.projected_timelines
        for name, relative_path in (
            ("carers_allowance_weekly_rate", "carers_allowance.rate"),
            ("iidb_weekly_maximum", "IIDB.maximum"),
            (
                "caa_weekly_exceptional_rate",
                "constant_attendance_allowance.exceptional_rate",
            ),
            (
                "caa_weekly_intermediate_rate",
                "constant_attendance_allowance.intermediate_rate",
            ),
            (
                "caa_weekly_normal_maximum_rate",
                "constant_attendance_allowance.full_day_rate",
            ),
            (
                "caa_weekly_part_time_rate",
                "constant_attendance_allowance.part_day_rate",
            ),
            ("sda_weekly_maximum", "sda.maximum"),
        ):
            path = f"gov.dwp.{relative_path}"
            self.add_variable(weekly_rate_variable(name, timelines[path]))
        self.add_variable(benefit_rate_day)
