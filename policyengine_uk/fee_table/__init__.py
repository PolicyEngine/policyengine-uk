"""A table-driven schedule of fees, levies and penalties.

Rows live as parameter YAML under one folder; ``build_fee_variables`` turns
them into variables. The engine uses policyengine-core only, so it can move
there later. See docs/book/usage/firm-fee-table.md.
"""

from .build import build_fee_variables
from .records import drop_repeated_records
from .schema import FeeTableError, Row, read_table

__all__ = [
    "build_fee_variables",
    "drop_repeated_records",
    "FeeTableError",
    "Row",
    "read_table",
]
