# Deprecated — Bill Classification into 9 or 22 Categories

This folder contains two generations of deprecated bill classification work, both superseded as the Violation Tracker category schema was progressively refined:

## Generation 1 — 9 categories (`6_llm_categorize_VT_bills.*`, `llm_bill_VT_category_*`)

Classified 94,365 congressional bills into 9 broad Violation Tracker offense categories (Competition, Consumer Protection, Employment, Environment, Financial, Government Contracting, Healthcare, Safety, Miscellaneous). Deprecated because the 9 categories were too coarse for meaningful analysis.

## Generation 2 — 22 categories (`7_llm_categorize_VT22_bills.*`, `llm_bill_VT22_category_*`)

Expanded the schema to 22 categories for finer-grained classification. Deprecated when the schema was further refined to 27 categories to better reflect the actual distribution of Violation Tracker enforcement actions and resolve ambiguities in the earlier category definitions.

## Current version

See the parent project directory for the active 27-category classification (`8_llm_categorize_VT27_bills.*`).
