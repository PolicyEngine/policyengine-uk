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
