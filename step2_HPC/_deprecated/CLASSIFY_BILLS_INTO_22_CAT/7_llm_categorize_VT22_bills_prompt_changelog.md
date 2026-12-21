# Prompt Changelog — 7_llm_categorize_VT22_bills_prompt.md

## v2 — 2026-06-05

**Motivation:** Quality check on a random sample of 500 classified bills revealed systematic over-assignment in three categories. Root cause: the model was interpreting category labels too broadly rather than anchoring on corporate enforcement context.

### Changes

**Opening instruction**
- Removed "exactly one of the 22 categories" (output format already supports multiple categories)
- Added explicit framing: categories reflect *corporate misconduct* targeted by government enforcement (DOJ, SEC, EPA, OSHA, FTC, etc.) against private companies and employers
- Added explicit guidance that bills about immigration, foreign affairs, military/veterans affairs, general education policy, and government administration almost never qualify

**Category 1 — Wage Hour & Benefits**
- Added "employment benefits" to clarify the type of benefit in scope (wages, ERISA pensions, FMLA)
- Added explicit exclusion: veterans benefits, immigration status benefits, and government social program entitlements do not qualify — the exclusion is on benefit *type*, not employer type, since OSHA/WARN can apply to public sector employers too
- *Problem observed:* immigration bills (e.g., TPS acts, naturalization), veterans assistance bills, and foreign affairs bills were being pulled in due to broad interpretation of "benefits"

**Category 8 — Campus Safety**
- Added "specifically" to reinforce the Clery Act-only scope
- Added real-world examples (Michigan State/Nassar, Penn State/Sandusky) to anchor the model
- Added explicit exclusion: general K-12/higher education policy, curriculum standards, teacher recruitment, and school funding do not qualify
- *Problem observed:* nearly all Campus Safety assignments in the sample (14/15) were general education bills with no Clery Act connection

**Category 19 — Government Reporting & Compliance**
- Added explicit exclusion: military affairs, defense policy, and government administrative restructuring do not qualify
- *Problem observed:* military base closure bills and National Guard restructuring bills were being assigned to this category
