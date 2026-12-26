# =============================================================================
# 4_assign_topic_incremental.R
# Topic assignment for the 191 incremental-update bills (2019 coverage gap)
# Revised 2026-12-26 to fix execution errors, add topic_reason column, make
# flags fully reproducible, and implement programmatic historical check.
# =============================================================================
#
# WHAT THIS SCRIPT DOES
# ---------------------
# Assigns topic (healthcare-related | pension-related | none-related) to each
# of the 191 bills in the incremental update, following the same methodology
# and definitions used for the original 927 agreed-but-never-flagged bills
# (see 4_compile_scoped_in_bills.R, 4_step3_topic_calls_notes.txt).
#
# Claude (AI assistant) read every CRS summary independently, in 7 batches
# sorted alphabetically by official title so reintroductions sit together,
# then assigned a topic from the three categories below.  Preliminary model
# classifications (bill_category_qwen / bill_category_4o / bill_category_opus)
# were NOT consulted during the initial reading; they are used only for the
# post-hoc consistency check.
#
# DEFINITIONS (unchanged from original sample)
# ---------------------------------------------
#   healthcare-related: group health coverage and its market rules; ACA /
#     employer-mandate bills; small-business health plans and health-insurance
#     tax credits; retiree health benefits; COBRA-style continuation;
#     public-program bills with a group-plan piece.
#   pension-related: pension plans; ERISA retirement-plan rules; PBGC;
#     retirement-savings vehicles; pension claims in bankruptcy.
#   none-related: everything else - wage, hour, overtime, minimum wage, equal
#     pay, child labor, family/medical and paid sick LEAVE (leave is a labor
#     standard, not health coverage), USERRA/servicemember employment,
#     H-visa wage rules, training/apprenticeship, misclassification,
#     non-compete / no-poach, arbitration in employment disputes,
#     worker organizing (NLRA), and multi-topic bills with substantial
#     wage content.
#
# TOPIC BASIS
# -----------
#   topic_basis = "assigned by Claude from CRS summary, 2026-12-24
#                 (lists in this script; reasoning in topic_assignment_notes.txt)"
#
# INPUTS
# ------
#   step3_llm_classify/OUTPUT/incremental_relevant_bills.csv
#   step0_audit/OUTPUT/combined/incremental_bill_ids.csv   (for CRS summaries)
#   step3_llm_classify/consistency_check/1_links.csv       (historical links)
#   ../step3_llm_classify/OUTPUT/4_scoped_in_bills/4_all_bills_scope_status.csv
#
# OUTPUTS
# -------
#   step3_llm_classify/OUTPUT/incremental_relevant_bills_with_topic.csv
#   step3_llm_classify/OUTPUT/topic_consistency_flags.csv
#
# =============================================================================

library(data.table)

# ---------------------------------------------------------------------------
# 0.  Paths
# ---------------------------------------------------------------------------

# Rscript resolves paths from this file. When sourcing interactively, use its directory.
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg)) dirname(sub("^--file=", "", script_arg[1])) else getwd()
root <- normalizePath(file.path(script_dir, ".."), mustWork = TRUE)

bills_path       <- file.path(root, "step3_llm_classify/OUTPUT/incremental_relevant_bills.csv")
summary_path     <- file.path(root, "step0_audit/OUTPUT/combined/incremental_bill_ids.csv")
links_path       <- file.path(root, "step3_llm_classify/consistency_check/1_links.csv")
hist_status_path <- file.path(dirname(root),
                               "step3_llm_classify/OUTPUT/4_scoped_in_bills/4_all_bills_scope_status.csv")
out_bills        <- file.path(root, "step3_llm_classify/OUTPUT/incremental_relevant_bills_with_topic.csv")
out_flags        <- file.path(root, "step3_llm_classify/OUTPUT/topic_consistency_flags.csv")

# ---------------------------------------------------------------------------
# 1.  Load data
# ---------------------------------------------------------------------------

bills <- fread(bills_path, encoding = "UTF-8")
sums  <- fread(summary_path, encoding = "UTF-8",
               select = c("bill_id", "summary"))

# Verify unique join
stopifnot(nrow(bills) == 191L)
stopifnot(!anyDuplicated(bills$bill_id))
stopifnot(!anyDuplicated(sums$bill_id))

joined <- merge(bills, sums, by = "bill_id", all.x = TRUE)
stopifnot(nrow(joined) == 191L)
stopifnot(sum(is.na(joined$summary) | joined$summary == "") == 0L)

cat("Loaded", nrow(joined), "bills with summaries.\n")

# Report blank preliminary model topic labels (informational)
cat("\nBills with blank preliminary model topic labels:\n")
cat("  bill_category_qwen blank:", sum(is.na(joined$bill_category_qwen) | joined$bill_category_qwen == ""), "\n")
cat("  bill_category_4o blank:  ", sum(is.na(joined$bill_category_4o)   | joined$bill_category_4o   == ""), "\n")
cat("  bill_category_opus blank:", sum(is.na(joined$bill_category_opus)  | joined$bill_category_opus  == ""), "\n")

# ---------------------------------------------------------------------------
# 2.  Topic assignment
#     Claude read every CRS summary (2026-12-24) in 7 batches sorted by
#     official title.  Bills are listed below by their assigned topic.
#     Everything not in claude_healthcare or claude_pension is none-related.
#     See topic_assignment_notes.txt for the reasoning behind close calls.
# ---------------------------------------------------------------------------

# -- healthcare-related ------------------------------------------------------
# Group health coverage rules, ACA/employer-mandate bills, health-insurance
# plan mandates, drug/device coverage mandates, mental-health parity rules,
# association health plans, small-business health plans, HRAs, wraparound
# coverage, preventive-care mandates, enrollment-period rules.

claude_healthcare <- c(
  # Association Health Plans (ACA employer mandate alternative structures)
  "s1170-116",   # Association Health Plans Act of 2019
  "hr2294-116",  # Association Health Plans Act of 2019

  # Surprise billing / balance billing in self-insured group plans
  "s1266-116",   # Protecting Patients from Surprise Medical Bills Act
  "hr4223-116",  # Protecting Patients from Surprise Medical Bills Act

  # Step therapy / prior authorization in group health plans
  "s2546-116",   # Safe Step Act
  "hr2279-116",  # Safe Step Act

  # ACA employer shared-responsibility / mandate exclusion for student workers
  "hr1291-116",  # Student Job Protection Act of 2019
  # (original main-sample versions hr287-115, hr520-114, hr5298-113 all
  #  coded healthcare-related in the main sample; confirmed by 1_links.csv)

  # Prescription drug cost-sharing caps in qualified/group health plans
  "s3194-115",   # Capping Prescription Costs Act of 2018
  "hr6340-115",  # Capping Prescription Costs Act of 2018

  # Cancer drug oral/infused parity in private health plans
  "s3742-115",   # Cancer Drug Parity Act of 2018

  # Congenital anomaly / birth defect coverage mandate
  "s3369-115",   # Ensuring Lasting Smiles Act
  "s560-116",    # Ensuring Lasting Smiles Act
  "hr1379-116",  # Ensuring Lasting Smiles Act
  "hr6689-115",  # Ensuring Lasting Smiles Act

  # Preventive care / women's services coverage mandate
  "s1045-115",   # Save Women's Preventive Care Act

  # Infertility treatment coverage mandate
  "s1461-116",   # Access to Infertility Treatment and Care Act
  "hr2803-116",  # Access to Infertility Treatment and Care Act
  "hr5965-115",  # Access to Infertility Treatment and Care Act

  # Contraceptive OTC coverage mandate
  "s1847-116",   # Affordability is Access Act
  "hr3296-116",  # Affordability is Access Act

  # Mental health parity enforcement / disclosure
  "s1576-116",   # Behavioral Health Coverage Transparency Act
  "hr2874-116",  # Behavioral Health Coverage Transparency Act
  "s1737-116",   # Mental Health Parity Compliance Act
  "hr3165-116",  # Mental Health Parity Compliance Act
  "hr2848-116",  # Parity Enforcement Act of 2019

  # Maternal / obstetric care enrollment period
  "s1481-116",   # Healthy Maternity and Obstetric Medicine Act
  "hr2778-116",  # Healthy Maternity and Obstetric Medicine Act

  # Breast cancer diagnostic cost sharing
  "hr2428-116",  # Access to Breast Cancer Diagnosis Act of 2019

  # Prostate cancer screening coverage mandate
  "hr5200-116",  # Prostate-Specific Antigen Screening for HIM Act

  # Hearing device coverage mandate
  "hr5485-116",  # Ally's Act

  # Provider directory accuracy in group health plans
  "hr4575-116",  # Improving Provider Directories Act

  # Know-where-to-go emergency card in health insurance
  "hr5192-116",  # Know Where to Go in an Emergency Act of 2019

  # Chronic condition cost-sharing elimination
  "hr4457-116",  # Chronic Condition Copay Elimination Act

  # Pre-existing conditions (ACA guarantee availability reinstatement)
  "hr692-116",   # Pre-existing Conditions Protection Act of 2019

  # Small business health plans (ERISA pooled large group market)
  "s1818-115",   # Small Business Health Plans Act of 2017

  # Health reimbursement arrangements codification
  "hr5224-116",  # Increasing Health Coverage through HRAs Act

  # Wraparound coverage pilot extension
  "hr4763-116",  # Wraparound Health Coverage Protection Act

  # Medically necessary food coverage (private health insurance)
  "hr2501-116",  # Medical Nutrition Equity Act of 2019

  # Health coverage maintenance during FMLA lockout (COBRA-style continuation)
  # Employer must maintain health coverage when it locks out workers on FMLA leave.
  # Operative rule is health coverage continuation. All three models: healthcare.
  # Judgment call - documented in topic_assignment_notes.txt.
  "s1549-116"    # Labor Leave Act
)

# -- pension-related ---------------------------------------------------------
# Pension plans, ERISA retirement-plan rules, PBGC, retirement-savings
# vehicles (401k, IRA, pooled employer plans), pension claims in bankruptcy,
# nondiscrimination rules for retirement plans.

claude_pension <- c(
  # Electronic delivery of ERISA retirement plan documents
  "s3795-115",   # Receiving Electronic Statements To Improve Retiree Earnings Act

  # Spousal consent / part-time worker access to defined contribution plans
  "s975-116",    # Women's Retirement Protection Act of 2019
  "hr2005-116",  # Women's Retirement Protection Act of 2019

  # Association / pooled employer defined contribution plans (401k)
  "s1927-116",   # Expanding Access to Retirement Act of 2019

  # Multiple employer / pooled employer plan qualification rules
  "s1011-116",   # (no short title) Multiple employer retirement plans
  "s3219-115",   # (no short title) Multiple employer retirement plans
  "hr1907-116",  # Retirement Security for American Workers Act
  "hr1993-116",  # Providing Retirement Security to Workers in Small Businesses...

  # Multiemployer pension rehabilitation loans (PBGC)
  "s2254-116",   # Butch Lewis Act of 2019

  # Broad retirement savings reform packages (RESA / SECURE predecessors)
  "s972-116",    # Retirement Enhancement and Savings Act of 2019
  "s321-116",    # Retirement Security Act of 2019
  "s1431-116",   # Retirement Security and Savings Act of 2019
  "s3781-115",   # Retirement Security and Savings Act of 2018

  # Retirement plan nondiscrimination rules (defined benefit closed plans)
  "s2352-116",   # Retirement Security Preservation Act of 2019
  "s3221-115",   # Retirement Security Flexibility Act of 2018

  # Student loan payments as elective deferrals / retirement matching
  "s1428-116",   # Retirement Parity for Student Loans Act
  "s3771-115",   # Retirement Parity for Student Loans Act

  # Universal savings / mandatory employer pension contribution
  # Requires employers to contribute to qualified pension plans per hour.
  "s1053-116",   # Saving for the Future Act
  "hr2120-116",  # Saving for the Future Act

  # Pension withdrawal liabilities as administrative expenses in bankruptcy
  # Specifically about pension priority in bankruptcy (Prioritizing Our Workers Act).
  # Distinct from the Protecting Employees and Retirees in Business Bankruptcies
  # Act family (which is none-related per original precedent).
  "s1486-116",   # Prioritizing Our Workers Act
  "hr2619-116",  # Prioritizing Our Workers Act

  # Pension bankruptcy priority with wage-claims component
  # Title: "Stop Looting American Pensions". All three models agree: pension.
  # Covers both pension contributions and wage claims in bankruptcy, but
  # pension is the stated primary focus. Judgment call documented in notes.
  "s2737-116",   # SLAP Act (Stop Looting American Pensions Act of 2019)

  # Cooperative / small employer charity pension plan rules extended to
  # medical-research nonprofits
  "s2913-116",   # Protecting Critical Services for Mothers and Babies Act
  "hr5202-116",  # Protecting Critical Services for Mothers and Babies Act

  # ERISA general account insurance policy rules
  "hr7278-115",  # (no short title) ERISA general account policies

  # Long-term part-time employees in qualified cash or deferred arrangements
  "hr1874-116",  # (no short title) Long-term part-time employees in 401(k)

  # Community newspaper pension alternative funding standards
  "hr6377-115",  # Save Community Newspaper Act of 2018

  # Individual Social Security opt-out savings account (retirement savings vehicle)
  "hr7349-115"   # Savings Account for Every American Act of 2018
)

# ---------------------------------------------------------------------------
# 3.  topic_reason
#     Concise, bill-specific justification grounded in the CRS summary.
#     Reproduced in the output CSV as the topic_reason column.
# ---------------------------------------------------------------------------

topic_reason <- c(
  # none-related bills
  "hr1080-116" = "FLSA overtime extension for agricultural workers; wage-hour rule, none-related.",
  "hr1224-116" = "FMLA leave for organ donation recovery; leave is a labor standard, none-related.",
  "hr1315-116" = "DOE energy workforce development grants; training, not labor standards, none-related.",
  "hr1468-116" = "FMLA safe leave for domestic violence survivors; leave provision, none-related.",
  "hr1557-116" = "Restricts bankruptcy bonuses for highly compensated employees and insiders. This concerns compensation, so the topic is none-related.",
  "hr1784-116" = "Paid sick leave mandate for private employers; leave is a labor standard, none-related.",
  "hr1785-116" = "FLSA child labor exemption for 16-17-year-olds in timber harvesting; wage-hour rule, none-related.",
  "hr1864-116" = "FLSA pay history ban for employers in hiring; wage equity rule, none-related.",
  "hr1935-116" = "FLSA pay discrimination prohibition; wage equity rule, none-related.",
  "hr2039-116" = "FLSA wage discrimination ban (sex, race, national origin); wage rule, none-related.",
  "hr2080-116" = "FLSA minimum wage increase tied to cost-of-living; wage rule, none-related.",
  "hr2148-116" = "Tipped minimum wage increase and harassment prohibition; substantial wage content, none-related.",
  "hr2449-116" = "FLSA duty hour limits for railroad yardmasters; hour rule, none-related.",
  "hr2506-116" = "FLSA overtime exemption change for travel agencies; wage-hour rule, none-related.",
  "hr2694-116" = "Reasonable workplace accommodations for pregnant workers; leave/accommodation rule, none-related.",
  "hr2992-116" = "NLRA amendment permitting above-contract wages to individual employees; labor relations rule, none-related.",
  "hr3197-116" = "FLSA salary threshold for overtime exemptions; wage-hour rule, none-related.",
  "hr3229-116" = "FLSA child labor prohibition on tobacco farms; wage-hour rule, none-related.",
  "hr3323-116" = "Paid family leave credit extended to tax-exempt nonprofits; leave is a labor standard, none-related.",
  "hr3394-116" = "FLSA child labor protections (CARE Act of 2019); wage-hour rule, none-related. Title collision with miners pension CARE Act (hr980-113, s468-113).",
  "hr3468-116" = "FLSA sex discrimination in wages; wage rule, none-related.",
  "hr3485-116" = "FLSA overtime exemption removed for over-the-road bus drivers; wage-hour rule, none-related.",
  "hr3515-116" = "FLSA minimum wage preemption prohibition on state/local restrictions; wage rule, none-related.",
  "hr3522-116" = "FLSA employee definition for direct sellers (misclassification rule), none-related.",
  "hr3704-116" = "Federal contract subminimum wage modification for disabled workers; wage rule, none-related.",
  "hr3712-116" = "FLSA wage theft enforcement (paystub, recordkeeping, penalties); wage rule, none-related.",
  "hr3715-116" = "FLSA tip deduction prohibition (credit card fee pass-through); wage rule, none-related.",
  "hr3728-116" = "FLSA regional minimum wage floor; wage rule, none-related.",
  "hr3740-116" = "H-2A agricultural guest worker wage calculation modification; H-visa wage rule, none-related.",
  "hr3760-116" = "FLSA live-in domestic employee minimum wage/overtime exemption repeal; wage-hour rule, none-related.",
  "hr3825-115" = "FLSA employee definition alignment with common law standards; misclassification rule, none-related.",
  "hr3904-116" = "Davis-Bacon prevailing wage repeal for federal contractors; wage rule, none-related.",
  "hr3920-116" = "No-poach / no-hire agreement prohibition between employers; non-compete rule, none-related.",
  "hr4069-116" = "FLSA employee definition reform (independent contractor test); misclassification rule, none-related.",
  "hr4101-116" = "Prevailing wage requirement for federal infrastructure projects; wage rule, none-related.",
  "hr4198-115" = "FMLA safe leave for domestic violence survivors; leave provision, none-related.",
  "hr4437-116" = "FLSA tip pooling rules change; wage rule, none-related.",
  "hr4443-116" = "FLSA minimum wage restructured by metro cost-of-living; wage rule, none-related.",
  "hr4452-116" = "FMLA expanded to grandparent-grandchild care; leave provision, none-related.",
  "hr4548-115" = "NLRA enforcement strengthened (penalties for unfair labor practices); labor relations rule, none-related.",
  "hr4848-116" = "Tax credit for employer-provided job training; training incentive, none-related.",
  "hr4877-116" = "Manufacturing training grant program (RIME Act of 2019); training, not labor standards, none-related.",
  "hr4916-116" = "H-2A agricultural worker wage calculation and minimum guarantees; H-visa wage rule, none-related.",
  "hr4919-116" = "FLSA hours-of-service exemption for agricultural motor carriers; hour rule, none-related.",
  "hr4964-116" = "Tax credit extension for employer paid family/medical leave; leave credit, none-related.",
  "hr5004-116" = "Employer advance schedule notice requirements (Schedules That Work Act); hour/scheduling rule, none-related.",
  "hr5012-116" = "Tax credit for employer worker training investments; training incentive, none-related.",
  "hr5038-116" = "H-2A agricultural worker wage and minimum guarantee rules; H-visa wage rule, none-related.",
  "hr5066-116" = "Corporate tax surcharge tied to CEO-to-median-worker pay ratio; executive pay rule, none-related.",
  "hr5073-116" = "Federal contractor score based on wage/benefit conditions; contractor labor standards, none-related.",
  "hr5075-116" = "FMLA combined leave entitlement limit removed (FAIR Leave Act); leave provision, none-related.",
  "hr5104-116" = "NLRA coverage for graduate student workers at private universities; labor relations rule, none-related.",
  "hr5205-116" = "WARN Act notice period extended to 90 days (Fair Warning Act); labor adjustment rule, none-related.",
  "hr5225-116" = "Immigration protection for workers who report labor violations (POWER Act); worker organizing rule, none-related.",
  "hr5261-116" = "Tax credit for employer wage increases for lower-income workers (RAISE Act); wage incentive, none-related.",
  "hr5314-116" = "Apprenticeship wage progression obligations for veteran workers; training/apprenticeship rule, none-related.",
  "hr5419-116" = "Payroll tax withholding obligations for large employers using independent contractors; misclassification/tax rule, none-related.",
  "hr5456-116" = "FMLA expanded family member categories (Family Medical Leave Modernization Act); leave provision, none-related.",
  "hr5631-115" = "Non-compete agreement prohibition for employees; non-compete rule, none-related.",
  "hr5728-115" = "NLRA misclassification and collective bargaining rules (Workplace Democracy Act); labor relations, none-related.",
  "hr6080-115" = "NLRA enforcement, labor law penalties, wage disclosures (Workers Freedom to Negotiate Act); labor relations, none-related.",
  "hr6098-115" = "FMLA expanded family member categories (Family Medical Leave Modernization Act); leave provision, none-related.",
  "hr6189-115" = "FLSA misclassification prevention, liquidated damages (Payroll Fraud Prevention Act); wage-hour rule, none-related.",
  "hr6250-115" = "Tax credit for employer lifelong learning accounts; training incentive, none-related.",
  "hr6686-115" = "Federal contractor training program qualification requirements; training/contractor rule, none-related.",
  "hr6693-115" = "Federal contractor apprenticeship enrollment requirements (HARD HAT Act); training/contractor rule, none-related.",
  "hr6694-115" = "Tax credit for employer training expenditures; training incentive, none-related.",
  "hr6695-115" = "Trademark licensing non-employer clarification; misclassification/contractor rule, none-related.",
  "hr6736-115" = "FICA tip credit extended to beauty service employers; tax credit/tips rule, none-related.",
  "hr6912-115" = "Bankruptcy bonus restriction for executives during Ch. 11 (No Bonuses in Bankruptcy Act of 2018); executive pay provision, none-related.",
  "hr6976-115" = "Executive pay deduction conditioned on employee profit-sharing distributions; compensation rule, none-related. Qwen conflict: profit-sharing distributions are not pension plan contributions.",
  "hr7072-115" = "Tax credit for hiring reservists; general hiring incentive, not benefit mandate, none-related.",
  "hr7145-115" = "Large employers cannot buy back stock if they pay below $15/hour, fail to provide specified paid sick leave, or violate the executive-to-employee pay ratio. Substantial wage and leave provisions support none-related.",
  "hr873-116"  = "FLSA Section 14(c) subminimum wage phase-out for disabled workers; wage rule, none-related.",
  "hr882-116"  = "Employer paid leave for voting (2 hours); leave provision, none-related.",
  "s1043-116"  = "FLSA compensatory time off alternative to overtime pay (Working Families Flexibility Act); hour rule, none-related.",
  "s1082-116"  = "Tipped minimum wage increase and harassment prohibition (BE HEARD Act); substantial wage content, none-related.",
  "s150-116"   = "FLSA minimum wage increase for regular, tipped, and disabled workers (Raise the Wage Act); wage rule, none-related.",
  "s1628-116"  = "Tax credit extension for employer paid family/medical leave; leave credit, none-related.",
  "s1633-116"  = "NLRA amendment permitting above-contract wages to individual employees (RAISE Act); labor relations rule, none-related.",
  "s1786-116"  = "FLSA salary threshold for overtime exemptions (Restoring Overtime Pay Act); wage-hour rule, none-related.",
  "s1823-116"  = "FLSA child labor prohibition on tobacco farms; wage-hour rule, none-related.",
  "s2043-115"  = "FMLA safe leave for domestic violence survivors (SAFE Act of 2017); leave provision, none-related.",
  "s2101-116"  = "FLSA wage theft enforcement (paystub, recordkeeping, penalties); wage rule, none-related.",
  "s2112-116"  = "FLSA live-in domestic employee minimum wage/overtime exemption repeal; wage-hour rule, none-related.",
  "s2143-115"  = "NLRA enforcement strengthened (WAGE Act); labor relations rule, none-related.",
  "s2185-116"  = "Prevailing wage requirements for clean energy construction; wage rule, none-related.",
  "s2215-116"  = "No-poach / no-hire agreement prohibition between employers (End Employer Collusion Act); non-compete rule, none-related.",
  "s2217-116"  = "FLSA overtime exemption removed for over-the-road bus drivers (Driver Fatigue Prevention Act); wage-hour rule, none-related.",
  "s2344-115"  = "H-1B prevailing wage system modification; H-visa wage rule, none-related.",
  "s2391-116"  = "Stock buyback worker dividend requirement; employee compensation rule, none-related.",
  "s2393-116"  = "DOL grants for workforce development in clean energy; training/labor adjustment, none-related.",
  "s2459-116"  = "Arbitration prohibition for servicemember employment disputes (Justice for Servicemembers Act); USERRA rule, none-related.",
  "s2468-116"  = "Employer mandatory training and advance notice obligations (Workers Right to Training Act); training/hour rule, none-related.",
  "s2518-115"  = "PERBA family: wage-claim priority leads in bankruptcy, with executive pay and retiree benefits; none-related per original PERBA precedent. 4o conflict (pension): overridden by precedent.",
  "s260-116"   = "FLSA Section 14(c) subminimum wage phase-out for disabled workers; wage rule, none-related.",
  "s2614-116"  = "Non-compete agreement prohibition (Workforce Mobility Act of 2019); non-compete rule, none-related.",
  "s2630-116"  = "Davis-Bacon Act prevailing wage repeal (Davis-Bacon Repeal Act); wage rule, none-related.",
  "s2634-116"  = "FICA tip credit extended to beauty service employers; tax credit/tips rule, none-related.",
  "s2676-116"  = "Tax credit for employer-provided job training (BEST Act); training incentive, none-related.",
  "s2678-116"  = "Federal contractor labor law compliance disclosure for air carriers (Airline Accountability Act); contractor labor standards, none-related.",
  "s2782-115"  = "Non-compete agreement prohibition (Workforce Mobility Act of 2018); non-compete rule, none-related.",
  "s2810-115"  = "NLRA misclassification and collective bargaining rules (Workplace Democracy Act); labor relations, none-related.",
  "s2845-116"  = "FMLA combined leave entitlement limit removed (FAIR Leave Act); leave provision, none-related.",
  "s2849-116"  = "Corporate tax surcharge tied to CEO-to-median-worker pay ratio (Tax Excessive CEO Pay Act); executive pay rule, none-related.",
  "s2915-115"  = "Immigration protection for workers who report labor violations (POWER Act of 2018); worker organizing rule, none-related.",
  "s2937-116"  = "FLSA compensation for meal, medical, and bathroom breaks (Treating Workers with Dignity Act); hour rule, none-related.",
  "s2938-116"  = "WARN Act notice period extended to 90 days (Fair Warning Act); labor adjustment rule, none-related.",
  "s2973-116"  = "FLSA employee definition reform (Modern Worker Empowerment Act); misclassification rule, none-related.",
  "s3064-115"  = "NLRA enforcement and wage disclosure requirements (Workers Freedom to Negotiate Act of 2018); labor relations, none-related.",
  "s3071-116"  = "FMLA expanded family member categories (Family Medical Leave Modernization Act); leave provision, none-related.",
  "s3077-115"  = "Federal contractor labor law compliance (wage/hour transparency; Fair Pay and Safe Workplaces Act of 2018); contractor labor standards, none-related.",
  "s3126-115"  = "Manufacturing training grant program (RIME Act of 2018); training, not labor standards, none-related.",
  "s3145-115"  = "Tax credit for employer lifelong learning accounts (Skills Investment Act); training incentive, none-related.",
  "s3593-115"  = "FMLA combined leave entitlement limit removed (FAIR Leave Act of 2018); leave provision, none-related.",
  "s3615-115"  = "Predispute arbitration prohibition in employment disputes (Restoring Justice for Workers Act); arbitration rule, none-related.",
  "s3640-115"  = "Large employers cannot buy back stock if they pay below $15/hour, fail to provide specified paid sick leave, or violate the executive-to-employee pay ratio. Substantial wage and leave provisions support none-related.",
  "s385-116"   = "FLSA overtime extension for agricultural workers (Fairness for Farm Workers Act); wage-hour rule, none-related.",
  "s511-116"   = "FMLA leave for organ donation recovery (Living Donor Protection Act); leave provision, none-related.",
  "s6-116"     = "FLSA minimum wage for Puerto Rico employees; wage rule, none-related.",
  "s627-116"   = "FMLA safe leave for domestic violence survivors (SAFE Act of 2019); leave provision, none-related.",
  "s760-116"   = "Apprenticeship wage progression obligations for veteran workers (SVEA Act); training/apprenticeship rule, none-related.",
  "s840-116"   = "Paid sick leave mandate for private employers (Healthy Families Act); leave is a labor standard, none-related.",
  "s856-116"   = "Manufacturing training grant program (RIME Act of 2019); training, not labor standards, none-related.",

  # healthcare-related bills
  "hr1291-116" = "ACA employer shared-responsibility exclusion for student workers; group health mandate rule. Reintroduction of hr287-115 (main sample, healthcare-related).",
  "hr1379-116" = "ERISA group health plan congenital anomaly/birth defect coverage mandate (Ensuring Lasting Smiles Act).",
  "hr2279-116" = "ERISA group health plan step-therapy exceptions process mandate (Safe Step Act).",
  "hr2294-116" = "ERISA association health plan sponsorship criteria; ACA employer mandate alternative structure.",
  "hr2428-116" = "PHSA cost-sharing parity for breast cancer diagnostic exams in group health plans.",
  "hr2501-116" = "ERISA/PHSA coverage mandate for medically necessary food in private health plans.",
  "hr2778-116" = "ERISA group health plan special enrollment period for pregnant individuals.",
  "hr2803-116" = "ERISA/PHSA infertility treatment coverage mandate in private health plans.",
  "hr2848-116" = "ERISA mental health parity enforcement and disclosure obligations for group plans (Parity Enforcement Act).",
  "hr2874-116" = "ERISA mental health parity transparency and enforcement for group plans (Behavioral Health Coverage Transparency Act).",
  "hr3165-116" = "ERISA mental health parity compliance requirements for private health plans (Mental Health Parity Compliance Act).",
  "hr3296-116" = "ERISA group health plan OTC contraceptive coverage mandate (Affordability is Access Act).",
  "hr4223-116" = "ERISA self-insured group health plan balance billing/surprise billing obligations.",
  "hr4457-116" = "ERISA group health plan preventive care copay elimination for chronic conditions.",
  "hr4575-116" = "ERISA group health plan provider directory accuracy obligations.",
  "hr4763-116" = "ERISA wraparound coverage pilot extension for private employers.",
  "hr5192-116" = "ERISA group health plan emergency care know-where-to-go card mandate.",
  "hr5200-116" = "PHSA prostate cancer screening coverage mandate in group health plans.",
  "hr5224-116" = "HRA and account-based group health plan rule codification under ERISA/IRC.",
  "hr5485-116" = "PHSA/ACA hearing device coverage mandate in private health plans (Ally's Act).",
  "hr5965-115" = "PHSA infertility treatment coverage mandate in private health plans.",
  "hr692-116"  = "ACA guarantee availability reinstatement prohibiting denial for pre-existing conditions.",
  "hr6340-115" = "ERISA/PHSA group health plan prescription drug cost-sharing cap.",
  "hr6689-115" = "ERISA group health plan congenital anomaly/birth defect coverage mandate (Ensuring Lasting Smiles Act).",
  "s1045-115"  = "PHSA women's preventive care coverage mandate in group health plans (Save Women's Preventive Care Act).",
  "s1170-116"  = "ERISA association health plan sponsorship criteria; ACA employer mandate alternative structure.",
  "s1266-116"  = "ERISA self-insured group health plan balance billing/surprise billing obligations.",
  "s1461-116"  = "ERISA/PHSA infertility treatment coverage mandate in private health plans.",
  "s1481-116"  = "ERISA group health plan special enrollment period and obstetric care coverage mandate.",
  "s1549-116"  = "FMLA lockout health coverage continuation mandate; operative rule is group health maintenance. Judgment call: see topic_assignment_notes.txt.",
  "s1576-116"  = "ERISA mental health parity transparency and enforcement for group plans (Behavioral Health Coverage Transparency Act).",
  "s1737-116"  = "ERISA mental health parity compliance requirements for private health plans (Mental Health Parity Compliance Act).",
  "s1818-115"  = "ERISA small business health plan certification, nondiscrimination, and governance rules.",
  "s1847-116"  = "ERISA group health plan OTC contraceptive coverage mandate (Affordability is Access Act).",
  "s2546-116"  = "ERISA group health plan step-therapy exceptions process mandate (Safe Step Act).",
  "s3194-115"  = "ERISA/PHSA group health plan prescription drug cost-sharing cap.",
  "s3369-115"  = "ERISA group health plan congenital anomaly/birth defect coverage mandate (Ensuring Lasting Smiles Act).",
  "s3742-115"  = "PHSA cancer drug oral/infused cost-parity mandate in group health plans.",
  "s560-116"   = "ERISA group health plan congenital anomaly/birth defect coverage mandate (Ensuring Lasting Smiles Act).",

  # pension-related bills
  "hr1874-116" = "IRC 401(k) long-term part-time employee participation mandate; ERISA retirement plan rule, pension-related.",
  "hr1907-116" = "IRC/ERISA multiple employer pension plan qualification and reporting rules.",
  "hr1993-116" = "ERISA/IRC multiple employer and pooled employer plan rules and PBGC premiums.",
  "hr2005-116" = "ERISA defined contribution plan spousal consent and part-time worker participation.",
  "hr2120-116" = "IRC/ERISA mandatory employer contribution to universal personal savings/pension accounts.",
  "hr2619-116" = "Bankruptcy Code pension withdrawal liability as administrative expense priority (Prioritizing Our Workers Act).",
  "hr5202-116" = "ERISA CSEC plan minimum funding exemption for medical-research nonprofits.",
  "hr6377-115" = "ERISA/IRC alternative minimum funding rules for community newspaper defined benefit plans.",
  "hr7278-115" = "ERISA general account insurance policy interaction rules for employee benefit plans.",
  "hr7349-115" = "IRC/ERISA employer payroll deduction program and contribution requirement for savings accounts.",
  "s1011-116"  = "ERISA/IRC multiple employer and pooled employer plan qualification and fiduciary rules.",
  "s1053-116"  = "IRC/ERISA mandatory employer contribution to universal pension/savings accounts per hour worked.",
  "s1428-116"  = "IRC retirement plan student loan payment matching as elective deferrals.",
  "s1431-116"  = "ERISA/IRC employer-provided retirement plan qualification and tax policy modifications.",
  "s1486-116"  = "Bankruptcy Code unfunded vested pension benefits as administrative expense priority (Prioritizing Our Workers Act).",
  "s1927-116"  = "ERISA association/pooled employer defined contribution plan requirements.",
  "s2254-116"  = "PBGC multiemployer pension plan federal loan program for financially distressed plans (Butch Lewis Act).",
  "s2352-116"  = "IRC/ERISA nondiscrimination and minimum participation rules for closed defined benefit plans.",
  "s2737-116"  = "Bankruptcy Code pension and wage claims priority increase; pension protection stated primary focus. Judgment call: wage component could support none-related under strict PERBA precedent.",
  "s2913-116"  = "ERISA CSEC plan minimum funding exemption for medical-research nonprofits.",
  "s321-116"   = "ERISA/IRC retirement plan qualification, reporting, and fiduciary requirements (Retirement Security Act).",
  "s3219-115"  = "ERISA/IRC multiple employer and pooled employer plan qualification and fiduciary rules.",
  "s3221-115"  = "IRC/ERISA nondiscrimination safe harbor rules for automatic enrollment 401(k) plans.",
  "s3771-115"  = "IRC retirement plan student loan payment matching as elective deferrals.",
  "s3781-115"  = "ERISA/IRC employer-provided retirement plan rules including part-time worker access.",
  "s3795-115"  = "ERISA electronic delivery rules for retirement plan documents.",
  "s972-116"   = "ERISA/IRC employer-provided retirement plan rules (Retirement Enhancement and Savings Act).",
  "s975-116"   = "ERISA defined contribution plan spousal consent and part-time worker participation."
)

# ---------------------------------------------------------------------------
# 4.  Assign topic, topic_basis, and topic_reason
# ---------------------------------------------------------------------------

joined[, topic := fcase(
  bill_id %in% claude_healthcare, "healthcare-related",
  bill_id %in% claude_pension,    "pension-related",
  default = "none-related"
)]

joined[, topic_basis :=
  "assigned by Claude from CRS summary, 2026-12-24 (lists in 4_assign_topic_incremental.R; reasoning in topic_assignment_notes.txt)"]

stopifnot(!anyDuplicated(names(topic_reason)), setequal(names(topic_reason), joined$bill_id))
joined[, topic_reason := topic_reason[bill_id]]

# Sanity checks
overlap <- intersect(claude_healthcare, claude_pension)
if (length(overlap) > 0L) stop("Bills in both healthcare and pension lists: ", paste(overlap, collapse = ", "))

# Verify complete topic_reason coverage
missing_reason <- joined[is.na(topic_reason) | trimws(topic_reason) == "", bill_id]
if (length(missing_reason) > 0L) stop("Bills missing topic_reason: ", paste(missing_reason, collapse = ", "))

cat("\nTopic distribution:\n")
print(joined[, .N, topic][order(topic)])

stopifnot(length(claude_healthcare) == 39L)
stopifnot(length(claude_pension)    == 28L)
stopifnot(joined[topic == "none-related", .N] == 124L)

# ---------------------------------------------------------------------------
# 5.  Consistency check vs. preliminary model topic classifications
# ---------------------------------------------------------------------------
# bill_category_qwen / bill_category_4o / bill_category_opus contain
# preliminary topic labels (wage_hour | healthcare | pension | blank).
# Mapping for comparison: wage_hour -> none-related; blank -> NA.

map_model_topic <- function(x) {
  fcase(
    x == "wage_hour",  "none-related",
    x == "healthcare", "healthcare-related",
    x == "pension",    "pension-related",
    x == "" | is.na(x), NA_character_,
    default = NA_character_
  )
}

cmp <- joined[, .(
  bill_id,
  my_topic       = topic,
  qwen_topic     = map_model_topic(bill_category_qwen),
  fo_topic       = map_model_topic(bill_category_4o),
  opus_topic     = map_model_topic(bill_category_opus),
  official_title,
  short_title
)]

cmp[, qwen_flag  := !is.na(qwen_topic)  & qwen_topic  != my_topic]
cmp[, fo_flag    := !is.na(fo_topic)    & fo_topic    != my_topic]
cmp[, opus_flag  := !is.na(opus_topic)  & opus_topic  != my_topic]
cmp[, any_flag   := qwen_flag | fo_flag | opus_flag]

cat("\nModel conflict summary:\n")
cat("  Bills with Qwen conflict:", cmp[qwen_flag == TRUE, .N], "\n")
cat("  Bills with 4o conflict:  ", cmp[fo_flag   == TRUE, .N], "\n")
cat("  Bills with Opus conflict:", cmp[opus_flag  == TRUE, .N], "\n")
cat("  Bills with any conflict: ", cmp[any_flag   == TRUE, .N], "\n")

# --- Model conflict flags ---------------------------------------------------
model_flags <- cmp[any_flag == TRUE, .(
  bill_id,
  topic         = my_topic,
  qwen_topic,
  fo_topic,
  opus_topic,
  qwen_conflict = qwen_flag,
  fo_conflict   = fo_flag,
  opus_conflict = opus_flag,
  official_title,
  short_title
)]
model_flags[, judgment_call := FALSE]
model_flags[bill_id == "hr6976-115",
  note := "Qwen assigns pension; operative rule conditions executive pay deduction on profit-sharing distributions, not a pension plan. Resolved: none-related by content reading."]
model_flags[bill_id == "s2518-115",
  note := "4o assigns pension; bill is PERBA family (wage-claim priority leads). Resolved: none-related per original batch-6 PERBA precedent."]

# --- Judgment call flags (no model conflict; flagged for PI awareness) ------
judgment_bills <- c("s1549-116", "s2737-116")

judgment_flags <- joined[bill_id %in% judgment_bills, .(
  bill_id,
  topic,
  qwen_topic  = map_model_topic(bill_category_qwen),
  fo_topic    = map_model_topic(bill_category_4o),
  opus_topic  = map_model_topic(bill_category_opus),
  official_title,
  short_title
)]
judgment_flags[, `:=`(
  qwen_conflict = FALSE,
  fo_conflict   = FALSE,
  opus_conflict = FALSE,
  judgment_call = TRUE
)]
judgment_flags[bill_id == "s1549-116",
  note := "No model conflict (all agree healthcare). Judgment call: health coverage continuation during FMLA lockout; operative rule is group health maintenance, not labor-dispute rule."]
judgment_flags[bill_id == "s2737-116",
  note := "No model conflict (all agree pension). Judgment call: pension/wage mixed bill; wage component could support none-related under strict PERBA precedent."]

# --- Combine all flags -------------------------------------------------------
flags <- rbindlist(list(model_flags, judgment_flags), use.names = TRUE, fill = TRUE)
setorder(flags, bill_id)

cat("\nConsistency flags (model conflicts + judgment calls):\n")
cat("  Total flagged:", nrow(flags), "\n")
print(flags[, .(bill_id, topic, qwen_topic, fo_topic, opus_topic,
                judgment_call)])

# ---------------------------------------------------------------------------
# 6.  Compare linked bills within the update and against the original sample
# ---------------------------------------------------------------------------
links <- fread(links_path, encoding = "UTF-8")
hist_status <- fread(hist_status_path, select = c("bill_id", "topic", "scoped_in"),
                     encoding = "UTF-8")
stopifnot(!anyDuplicated(hist_status$bill_id))
comparisons <- links[new_bill_id %in% joined$bill_id & other_set %in% c("main", "new"),
                     .(new_bill_id, other_bill_id, other_set, type)]
comparisons[, topic := joined$topic[match(new_bill_id, joined$bill_id)]]
comparisons[other_set == "main",
            other_topic := hist_status$topic[match(other_bill_id, hist_status$bill_id)]]
comparisons[other_set == "new",
            other_topic := joined$topic[match(other_bill_id, joined$bill_id)]]
comparisons <- comparisons[!is.na(other_topic) & other_topic != ""]
historical <- comparisons[other_set == "main"]
cat("\nIncremental bills linked to original bills with topics:", uniqueN(historical$new_bill_id),
    "\nOf these, linked to scoped-in originals:",
    historical[other_bill_id %in% hist_status[scoped_in == TRUE, bill_id], uniqueN(new_bill_id)],
    "\nHistorical comparisons:", nrow(historical),
    "\nWithin-update comparisons:", comparisons[other_set == "new", .N], "\n")

# Only the two reviewed CARE Act pairs share a short title but cover different
# subjects (child labor vs. miners' benefits). Review every other mismatch.
conflicts <- comparisons[topic != other_topic]
conflicts[, reviewed_collision := other_set == "main" & type %in% "short_title" &
            new_bill_id == "hr3394-116" & other_bill_id %in% c("hr980-113", "s468-113") &
            topic == "none-related" & other_topic == "pension-related"]
cat("Reviewed CARE Act collisions:", conflicts[reviewed_collision == TRUE, .N], "\n")
if (nrow(conflicts)) print(conflicts)
if (any(!conflicts$reviewed_collision)) stop("Review unresolved topic differences above.")

# ---------------------------------------------------------------------------
# 7.  Write outputs
# ---------------------------------------------------------------------------

# Drop temporary summary column before writing
out_dt <- joined[, !c("summary"), with = FALSE]

# Reorder: put topic, topic_basis, topic_reason immediately after bill_id
setcolorder(out_dt, c("bill_id", "topic", "topic_basis", "topic_reason",
                      setdiff(names(out_dt),
                              c("bill_id", "topic", "topic_basis", "topic_reason"))))

fwrite(out_dt, out_bills, bom = TRUE)
fwrite(flags,  out_flags, bom = TRUE)

cat("\nWrote:", out_bills, "\n")
cat("Wrote:", out_flags, "\n")
cat("\nDone.\n")
