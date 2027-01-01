# PolicyEngine UK

[![PyPI version](https://badge.fury.io/py/policyengine-uk.svg)](https://badge.fury.io/py/policyengine-uk)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

> **For microsimulation, use [policyengine.py](https://github.com/PolicyEngine/policyengine.py).** Society-wide microsimulation — population aggregates and distributional or budgetary impacts — is moving to the managed `policyengine.py` bundle, which pins certified, calibration-gated datasets. **Direct microsimulation via `policyengine-uk` (`Microsimulation()`) is deprecated** and being migrated to `policyengine.py`. This package remains the home of the UK tax-benefit rules and household-level calculations. Microsimulation results are estimates.


PolicyEngine UK is [PolicyEngine](https://policyengine.org)'s microsimulation model of the UK tax-benefit system.
It uses the PolicyEngine Core microsimulation framework, which is based on [OpenFisca](https://openfisca.org). 

The elements are described in different folders. All the modelling happens within the `policyengine_uk` folder.

- The rates and other system parameters are in the `parameters` folder.
- The formulas and inputs are in the `variables` folder.
- This country package comes also with reforms in the `reforms` folder.

The files that are outside from the `policyengine_uk` folder are used to set up the development environment. Installation instructions are located along with other documentation in the `docs` folder.

The model supports multiple different input datasets provided by the user, one of which is the Family Resources Survey,[^1] containing microdata on household incomes across the UK.
PolicyEngine UK enhances this dataset by fusing it to other surveys and reweighting it to minimize a comprehensive loss metric that measures the difference from an array of administrative totals.

[^1]: Department for Work and Pensions, Office for National Statistics, NatCen Social Research. (2021). Family Resources Survey, 2019-2020. [data collection]. UK Data Service. SN: 8802, http://doi.org/10.5255/UKDA-SN-8802-1


## Install

To calculate taxes and benefits for a household, install this package:

```bash
pip install policyengine-uk
```

To estimate effects across the population, use [policyengine.py](https://github.com/PolicyEngine/policyengine.py#population-analysis). Its UK data is private, so you need a Hugging Face token from an account with access.

## Contact

Report a problem or ask a question in [GitHub issues](https://github.com/PolicyEngine/policyengine-uk/issues), or email hello@policyengine.org.


## Citation

How to cite: please cite the PolicyEngine JOSS paper — [*policyengine: A Microsimulation Tool for Tax-Benefit Policy Analysis*](https://doi.org/10.21105/joss.11115) (DOI: `10.21105/joss.11115`; see `CITATION.cff` for full BibTeX/CFF metadata) — and specify the PolicyEngine UK release version used in your analysis ("PolicyEngine UK release #.#.#, author's calculations.").
