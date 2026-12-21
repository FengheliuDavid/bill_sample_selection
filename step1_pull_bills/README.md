# pull_bills

Pulls congressional bills from the SQLite databases and prepares LLM inputs.

**Output used by the current pipeline:** `llm_input_metadata_no_prefilter.csv` (94,365 bills) + individual `{bill_id}_summary.txt` files — no policy area/subject pre-filter, introduced >= 2000, must have a CRS summary.

**Script:** `prepare_llm_input.py` also produces a smaller pre-filtered dataset (~2,726 bills, policy area + subjects keyword filter + full text required) that is not used by the current pipeline.

**Source databases** (in `z__Archive_1.18.24/Congress Bill Voting/`): `bill.db`, `bill_subjects.db`, `bill_text.db`.
