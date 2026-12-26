# -*- coding: utf-8 -*-

import os
import sys
from pathlib import Path

from policyengine_core.taxbenefitsystems import TaxBenefitSystem

from policyengine_uk import entities
from policyengine_uk.system import (
    CountryTaxBenefitSystem,
    Microsimulation,
    Simulation,
    COUNTRY_DIR,
    parameters,
    variables,
)
from .model_api import *
from policyengine_uk import programs

REPO = Path(__file__).parent

# One result can need more than 100 variables that each wait for the next. In
# 2015-16, when tax credits, Income Support and Universal Credit were all open, that
# is about 1,000 nested Python calls, which is Python's default limit.
sys.setrecursionlimit(max(sys.getrecursionlimit(), 3_000))


# Core fills missing boolean entries with False. Preserve the distinction
# for Pension Credit without changing the values other benefits read.
def _track_attendance(build, record):
    from functools import wraps

    import numpy as np
    from policyengine_core.periods import period as as_period

    name = "is_in_full_time_education"

    @wraps(build)
    def build_with_attendance(self, situation):
        build(self, situation)
        people = situation.get("people", {})
        if name not in self.persons._holders or not people:
            return
        rows = {}
        for i, inputs in enumerate(people.values()):
            values = (inputs or {}).get(name, {})
            if not isinstance(values, dict):
                values = {self.default_input_period: values}
            for when, value in values.items():
                if value is not None:
                    rows.setdefault(as_period(when), set()).add(i)
        for group in situation.get("axes", []) or []:
            for axis in group:
                if axis["name"] == name:
                    when = as_period(axis.get("period") or self.default_input_period)
                    rows.setdefault(when, set()).add(axis.get("index") or 0)
        holder = self.persons.get_holder(name)
        holder._attendance_entries = {
            when: np.isin(np.arange(self.persons.count) % len(people), list(indices))
            for when, indices in rows.items()
        }

    @wraps(record)
    def record_array(self, variable, branch, period, origin):
        record(self, variable, branch, period, origin)
        if variable == name:
            # A later array write explicitly supplies every row. Clones
            # share the previous mapping until the first such write.
            holder = self.get_holder(name)
            entries = getattr(holder, "_attendance_entries", {})
            if period in entries:
                holder._attendance_entries = entries.copy()
                del holder._attendance_entries[period]

    return build_with_attendance, record_array


Simulation.build_from_situation, Simulation._record_input = _track_attendance(
    Simulation.build_from_situation, Simulation._record_input
)
