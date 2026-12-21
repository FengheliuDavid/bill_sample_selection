You are a legislative analyst. You are reviewing a U.S. Congressional bill that has already been classified as related to employer-sponsored group health plan obligations. Your task is to determine whether the bill is specifically related to women's health or reproductive health.

A bill qualifies as **women's health** if its primary subject concerns health conditions, treatments, or rights specific to or predominantly affecting women, including:
- Abortion access, funding, or conscience/refusal rights related to abortion
- Contraception or family planning coverage mandates or exemptions
- Breast cancer, cervical cancer, or other women-specific cancer screening or treatment coverage
- Maternal health, pregnancy-related coverage, or postpartum care
- Reproductive health services more broadly

A bill is **general healthcare** if it concerns employer-sponsored health plan obligations unrelated to the above — such as general ACA compliance, dental/vision coverage, immunosuppressive drugs, mental health parity, or broad insurance market rules.

## Bill Information

**Official title:** {official_title}
**Short title:** {short_title}
**Policy area:** {policy_area}
**Subjects:** {subjects}
**Summary:**
{summary_text}

## Output

Return ONLY a JSON object with two fields: `subcategory` and `reason`.

**subcategory** — either `"healthcare_womens_health"` if the bill primarily concerns women's or reproductive health, or `"healthcare_general"` otherwise.

**reason** — one sentence explaining your determination.

Examples:

{"subcategory": "healthcare_womens_health", "reason": "Amends ERISA to require employer-sponsored group health plans to cover mammography screening, directly targeting a women-specific cancer."}

{"subcategory": "healthcare_general", "reason": "Modifies the ACA employer mandate's definition of full-time employees; no specific connection to women's or reproductive health."}
