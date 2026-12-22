# Fee table

Each YAML file here holds the rows for one body that charges firms. Each row's
structure is in its `metadata.fee`, and its numbers are child parameters.
`policyengine_uk/variables/gov/fees/fee_table.py` turns the rows into variables.
See `docs/book/usage/firm-fee-table.md`, including "Adding a row".
