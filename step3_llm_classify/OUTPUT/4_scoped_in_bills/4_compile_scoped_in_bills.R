# 4_compile_scoped_in_bills.R
#
# Compiles the full set of SCOPED-IN bills (relevant to wage/labor violations,
# excluding healthcare- and pension-related bills) from the classification and
# manual-review files in folders 0-3 of step3_llm_classify/OUTPUT. Written
# 2026-09-30 at the PI's request. Reads folders 0-3 only; writes only to this
# folder (4_scoped_in_bills). Nothing in 0-3 is modified.
#
# The 2,529 LLM-classified bills split into:
#   - 642 bills where GPT-4o and Opus DISAGREED  -> manually reconciled (folder 2)  -> STEP 1
#   - 1,779 bills where both coded RELEVANT      -> AGREED
#       - 852 flagged in the consistency memo (492 candidates + 360 closer look,
#         manually checked; folder 3)                                          -> STEP 2
#       - 927 never flagged, never manually reviewed                           -> STEP 3
#   - 108 bills neither model coded relevant      -> out of scope, EXCEPT
#       - 14 that are the same bill as a scoped-in version (consistency check) -> STEP 4
#
# In every step a bill is kept only if its topic is "none-related" (i.e. NOT
# "healthcare-related" and NOT "pension-related").
#
# WHO DID WHAT - "manual" in this script means a person on the research team;
# work done by Claude (the AI assistant) is labelled as such:
#   - relevance decisions (manual_decision / manual_check columns in folders
#     2-3): the research team (manual review)
#   - topic column in folders 2-3: assigned by Claude from each bill's pattern,
#     title and summary (2026-09-25)
#   - step-3 topics: assigned by Claude from each bill's CRS summary (2026-09-30)
#   - step-4 bills: matched programmatically by 4b_consistency_check_scoped_in_out.R,
#     checked by Claude against the summaries, added on the PI's decision
#
# STEP 1 - disagreement bills (folder 2, consistency-adjusted files):
#   keep if manual_decision contains "Yes" ("Opus-Yes" / "4o-Yes" = the model
#   that said relevant was right) and topic is none-related.
# STEP 2 - agreement bills flagged by the memo (folder 3,
#   agreement_set_review_memo_AR_9.29.26.xlsx): keep if the manual decision
#   contains "include" and topic is none-related. The decision column is
#   `manual_decision` on the Candidates tab and `manual_check` on the Worth a
#   Closer Look tab.
# STEP 3 - agreement bills never flagged: these have no topic yet, so one is
#   assigned here (see "STEP 3 TOPIC ASSIGNMENT" below), then keep if
#   none-related.
#
# OUTPUTS (this folder):
#   4_scoped_in_bills.csv                  the compiled scoped-in set, one row per bill, with the step
#                                          it came from, the decision, topic and how the topic was set
#   4_all_bills_scope_status.csv           all 2,529 classified bills: in or out, and why
#                                          (counts by step are printed to the run log)
#   (4_step3_topic_calls_notes.txt         Claude's reading notes for the step-3 topics - not
#                                          written by this script; the bill lists live only here
#                                          in the script)

suppressWarnings(suppressMessages({ library(data.table); library(readxl) }))

setwd("C:/Users/SCHERF/Dropbox/Legislator_PACs_AR_AS_TN/x__Code/Step_0_bill_sample_selection/step3_llm_classify/OUTPUT")
out_dir <- "4_scoped_in_bills"

f_full   <- "0_original_pre_and_post_2010/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv"
f_dis_a  <- "2_consistency_adj_manual_check_pre_and_post_2010/manual_review_full_08_10_4o_opus_2010plus_AS_AR_9.16.26_adj_pattern.xlsx"
f_dis_b  <- "2_consistency_adj_manual_check_pre_and_post_2010/manual_review_full_08_10_4o_opus_2010pre_AS_AR_9.18.26_adj_pattern.xlsx"
f_memo   <- "3_consistency_adj_manual_check_original_pre_and_post_2010/agreement_set_review_memo_AR_9.29.26.xlsx"
f_meta   <- "../../step1_pull_bills/llm_input_metadata_no_prefilter.csv"   # for introduced_at only

keep_topic <- "none-related"
topics_ok  <- c("healthcare-related", "pension-related", "none-related")
rd <- function(f, s = 1) as.data.table(read_excel(f, sheet = s))

full <- fread(f_full)
stopifnot(!anyDuplicated(full$bill_id))
cat("Classified bills:", nrow(full), "\n")
cat("  4o x Opus relevance:\n"); print(full[, .N, by = .(category_4o, category_opus)][order(-N)])

# ==========================================================================
# STEP 1 - bills where 4o and Opus disagreed (manual reconciliation)
# ==========================================================================
dis <- rbind(rd(f_dis_a)[, .(bill_id, manual_decision, topic, file = basename(f_dis_a))],
             rd(f_dis_b)[, .(bill_id, manual_decision, topic, file = basename(f_dis_b))])
stopifnot(!anyDuplicated(dis$bill_id), all(dis$topic %in% topics_ok))
# every disagreement bill is one where exactly one model coded relevant
stopifnot(setequal(dis$bill_id, full[xor(category_4o %in% 1, category_opus %in% 1), bill_id]))
dis[, relevant := grepl("Yes", manual_decision, fixed = TRUE)]
dis[, scoped_in := relevant & topic == keep_topic]
cat("\n==== STEP 1: disagreement bills ====", nrow(dis), "\n")
print(dis[, .N, by = .(manual_decision, topic)][order(manual_decision, topic)])
cat("Scoped in:", dis[scoped_in == TRUE, .N], "\n")
step1 <- dis[scoped_in == TRUE, .(bill_id, step = "1_disagreement_manual_reconciliation", source = file,
                                  decision = manual_decision, topic,
                                  topic_basis = "folder 2 topic column (assigned by Claude)")]

# ==========================================================================
# STEP 2 - agreed bills flagged in the consistency memo (manual check)
# ==========================================================================
cand <- rd(f_memo, "Candidates")[, .(bill_id, decision = manual_decision, topic, tab = "Candidates")]
clos <- rd(f_memo, "Worth a Closer Look")[, .(bill_id, decision = manual_check, topic, tab = "Worth a Closer Look")]
memo <- rbind(cand, clos)
stopifnot(!anyDuplicated(memo$bill_id), all(memo$topic %in% topics_ok), !any(is.na(memo$decision)))
stopifnot(all(memo$bill_id %in% full[category_4o %in% 1 & category_opus %in% 1, bill_id]))
memo[, include := grepl("include", decision, ignore.case = TRUE)]
memo[, scoped_in := include & topic == keep_topic]
cat("\n==== STEP 2: memo-flagged agreed bills ====", nrow(memo), "\n")
print(memo[, .N, by = .(tab, decision, topic)][order(tab, decision, topic)])
cat("Scoped in:", memo[scoped_in == TRUE, .N], "\n")
step2 <- memo[scoped_in == TRUE, .(bill_id, step = "2_agreement_memo_manual_check",
                                   source = paste0(basename(f_memo), " [", tab, "]"),
                                   decision, topic, topic_basis = "folder 3 topic column (assigned by Claude)")]

# ==========================================================================
# STEP 3 - agreed bills never flagged (no manual review, no topic yet)
# ==========================================================================
rem <- full[category_4o %in% 1 & category_opus %in% 1 & !bill_id %in% memo$bill_id]
cat("\n==== STEP 3: agreed bills never flagged ====", nrow(rem), "\n")

# ---- STEP 3 TOPIC ASSIGNMENT ----
# Topic definitions follow the ones already used in folders 2-3:
#   healthcare-related: group health coverage and its market rules, ACA /
#     employer-mandate bills, small-business health plans and health-insurance
#     tax credits, retiree health benefits (incl. coal/steel retiree health),
#     COBRA-style continuation, public-program bills with a group-plan piece.
#   pension-related: pension plans, ERISA retirement-plan rules, PBGC,
#     retirement-savings vehicles, pension claims in bankruptcy.
#   none-related: everything else - wage, hour, overtime, minimum wage, equal
#     pay, child labor, family/medical and paid sick LEAVE (leave is a labor
#     standard, not health coverage), USERRA, H-visa wage rules, training,
#     misclassification, and multi-topic bills with substantial wage content.
#
# HOW: Claude (the AI assistant) read the CRS summary of every one of the 927
# bills (2026-09-30, at the PI's request - the same basis Claude used for the
# folder 2-3 topics) and listed each healthcare- or pension-related bill below
# by bill_id, grouped with a comment. Any bill NOT listed is none-related.
# These are Claude's calls, not a manual (research-team) review. Claude's
# per-batch reading notes, including every judgment call, are in
# 4_step3_topic_calls_notes.txt in this folder.
#
# CROSS-CHECK (does not change the topic): a bill that is a reintroduction of
# a bill already coded in folders 2-3 (identical official title after dropping
# years and punctuation - short titles are NOT used, they collide across
# unrelated bills: "CARE Act" is both a child-labor bill and a miners'
# health/pension bill, and "Employee Retirement Preservation Act" is both a
# pension-in-bankruptcy bill and a mental-health-parity bill) gets that bill's
# topic in `reintroduction_topic`, and any disagreement is printed.

claude_healthcare <- c(
  # employer continuation of health coverage for reservists
  "hr2572-109", "hr3202-108",
  # retiree health benefits (coal, steel, ERISA retiree-health protection, bankruptcy,
  # service-contract retirees, retiree-health tax credit)
  "s594-109", "hr299-109", "hr5383-108", "s162-109", "s3004-108", "hr4574-107",
  "hr1322-107", "hr1322-108", "hr1322-109", "hr1322-110", "hr1322-111", "hr1322-112", "hr2425-113",
  "hr5405-106", "s2904-107", "hr1856-114", "hr2578-115", "hr5523-113", "s2418-113", "s3745-109",
  # health benefits for federal-contract / service-contract workers, union members
  "hr1691-107", "hr4028-108", "hr2349-114",
  # small-business health plans (association health plans) and health-insurance tax credits
  "hr1050-112", "hr1101-115", "hr1774-107", "hr241-110", "hr2607-111", "hr2868-114", "hr4281-108",
  "hr525-109", "hr660-108", "hr2850-108", "hr3056-109", "hr2073-109", "hr4356-108",
  "hr6582-110", "hr850-111", "hr859-111", "s1697-114", "s2679-107", "s3554-110",
  "hr1802-110", "hr5174-107", "hr5447-114", "hr6422-110", "hr762-114", "s1329-109", "s2359-108",
  "s2457-109", "s2994-106", "s3060-114", "s53-108", "s86-108",
  # employer health-insurance mandate: repeal, extension, auto-enrollment
  "hr1744-112", "hr248-114", "hr903-113", "s20-112", "s305-114", "s3501-111", "s399-113", "s1750-115",
  "hr285-115", "hr519-114", "hr582-113", "hr6048-112", "s157-114", "hr675-113",
  "hr1254-113", "hr2206-112", "hr3112-114", "s2546-113",
  # health benefits for workers / employer health-coverage duties and disclosure
  "hr3528-106", "hr5726-107", "s2639-107", "hr2197-109", "hr3100-108", "hr3917-109", "hr5440-106",
  "s2629-113", "hr4082-115", "hr5051-113",
  # benefit-portability and domestic-partner benefit bills (mainly health coverage)
  "hr515-107", "hr6467-114",
  # Older Worker Opportunity Act family (credit tied to health benefits / COBRA extension;
  # the team coded s150-112 healthcare-related)
  "s1826-109", "hr4591-111", "s145-112", "s502-111", "s709-110",
  # insurance coverage for jockeys (team coded hr6158-109 healthcare-related)
  "hr2175-110")

claude_pension <- c(
  # pension treatment of military service (HERO Act)
  "hr2540-110",
  # miners' CARE Act: main provision funds the UMWA pension plan
  "s468-113",
  # pensions in bankruptcy (incl. employer stock held in pension plans)
  "hr3969-115", "s1963-115", "s2267-115", "s3139-107", "s3028-107", "hr5221-107",
  "hr4590-109", "hr5664-107",
  # ERISA pension-plan rules, PBGC, retirement savings
  "hr1058-109", "hr1397-108", "hr2657-110", "hr4962-106", "s2946-106",
  "hr1677-108", "hr4052-109", "s1304-109", "s825-108",
  "hr3361-110", "hr6143-110", "hr6382-110", "hr7327-110", "s1974-110",
  "hr3623-108", "s2875-107", "hr4029-114", "s2147-114", "s489-115", "s833-116",
  "hr4126-111", "hr4181-107", "hr4274-109", "hr4778-107", "hr5397-108", "hr7195-110",
  "hr4235-114", "hr7026-115", "s2110-114", "s3436-115", "s1617-108", "s2707-107",
  "s1270-110", "s1569-108", "s685-109", "s998-112",
  "s1616-108", "s1725-110", "s1872-107", "s744-108", "s2511-113", "s2741-114",
  "s3275-114", "s3447-112", "s607-109", "s608-109",
  "hr1938-116", "hr3902-115", "s3338-114", "hr4143-112")

stopifnot(!anyDuplicated(c(claude_healthcare, claude_pension)))
stray <- setdiff(c(claude_healthcare, claude_pension), rem$bill_id)
if (length(stray)) stop("Claude-assigned ids not in the step-3 set: ", paste(stray, collapse = ", "))

# cross-check against coded reintroductions
norm_title <- function(x) {
  x <- tolower(ifelse(is.na(x), "", x))
  x <- gsub("\\b(of )?(19|20)[0-9]{2}\\b", "", x)
  x <- gsub("[^a-z0-9 ]", " ", x)
  trimws(gsub("\\s+", " ", x))
}
coded <- rbind(dis[, .(bill_id, topic)], memo[, .(bill_id, topic)])
coded <- merge(coded, full[, .(bill_id, official_title)], by = "bill_id")
coded[, key := norm_title(official_title)]
inh <- coded[key != "", .(reintroduction_topic = paste(sort(unique(topic)), collapse = "/"),
                          reintroduction_of = paste(sort(bill_id), collapse = ";")), by = key]
rem[, key := norm_title(official_title)]
rem <- merge(rem, inh, by = "key", all.x = TRUE)

# topic from Claude's summary reading
rem[, topic := fifelse(bill_id %in% claude_healthcare, "healthcare-related",
               fifelse(bill_id %in% claude_pension, "pension-related", "none-related"))]
rem[, topic_basis := "assigned by Claude from the CRS summary, 2026-09-30 (lists in this script; reasoning in 4_step3_topic_calls_notes.txt)"]
cat("Step-3 topics:\n"); print(rem[, .N, by = topic][order(topic)])
cat("Reintroductions of coded bills (official-title match):", rem[!is.na(reintroduction_of), .N], "\n")
conf <- rem[!is.na(reintroduction_topic) & reintroduction_topic != topic]
cat("Topic differs from the coded reintroduction:", nrow(conf), "\n")
if (nrow(conf)) print(conf[, .(bill_id, topic, reintroduction_topic, reintroduction_of, official_title = substr(official_title, 1, 70))])
rem[, scoped_in := topic == keep_topic]
cat("Scoped in:", rem[scoped_in == TRUE, .N], "\n")
step3 <- rem[scoped_in == TRUE, .(bill_id, step = "3_agreement_not_flagged",
                                  source = basename(f_full), decision = "both models relevant; not manually reviewed",
                                  topic, topic_basis)]

# ==========================================================================
# STEP 4 - consistency additions (PI decision 2026-09-30)
# ==========================================================================
# Bills neither GPT-4o nor Opus coded relevant (so never reviewed by the
# research team) that are the same bill as a version scoped in above.
# Who found them: 4b_consistency_check_scoped_in_out.R linked 13 of them
# programmatically (same title and/or near-identical CRS summary), and Claude
# read the linked summaries to confirm each is the same bill. s2945-110 was
# matched by Claude alone: it shares a title with the Fair Pay Acts but its
# summary is a Lilly Ledbetter-type bill, so Claude matched it to the
# scoped-in Ledbetter bills. The PI decided (2026-09-30) to bring all 14 in
# so every version of a bill is treated alike (group A in
# 4b_consistency_check_findings.txt). Topic: none-related, per Claude's reading.
consistency_adds <- data.table(bill_id = c(
  "s393-115", "hr1660-116", "hr1774-116", "hr4238-116",   # LEAP Act - same as hr5579-113 etc.
  "s327-109", "hr3016-110", "hr1957-112",                 # cosmetology tip credit - same as hr2133-108 etc.
  "hr4008-114",                                           # POWER Act - same as hr5908-115
  "hr2296-109",                                           # Guard and Reserve Financial Stability Act - same as hr7155-110
  "s624-109",                                             # Patriot Penalty Elimination Act - same as hr1102-109
  "hr199-113",                                            # Income Equity Act - same as hr2888-108
  "hr3194-110",                                           # H1B SAFE Act - same as hr6238-109
  "s2371-114",                                            # Physician Shortage Minimization Act - same as hr6276-114
  "s2945-110"),                                           # Ledbetter-type pay-discrimination bill - same as hr2831-110 etc.
  same_as = c(rep("hr5579-113", 4), rep("hr2133-108", 3), "hr5908-115", "hr7155-110", "hr1102-109",
              "hr2888-108", "hr6238-109", "hr6276-114", "hr2831-110"))
stopifnot(all(consistency_adds$bill_id %in% full[is.na(category_4o) & is.na(category_opus), bill_id]),
          all(consistency_adds$same_as %in% c(step1$bill_id, step2$bill_id, step3$bill_id)))
cat("\n==== STEP 4: consistency additions ====", nrow(consistency_adds), "\n")
step4 <- consistency_adds[, .(bill_id, step = "4_consistency_same_bill_as_scoped_in",
                              source = "4b_consistency_check_findings.txt (group A)",
                              decision = paste0("neither model relevant; same bill as scoped-in ", same_as,
                                                " (match confirmed by Claude; added on PI decision)"),
                              topic = "none-related",
                              topic_basis = "assigned by Claude: same as the matching scoped-in bill")]

# ==========================================================================
# COMBINE
# ==========================================================================
scoped <- rbind(step1, step2, step3, step4)
stopifnot(!anyDuplicated(scoped$bill_id))
meta <- fread(f_meta, select = c("bill_id", "introduced_at"))
scoped <- merge(scoped, full[, .(bill_id, official_title, short_title, policy_area)], by = "bill_id")
scoped <- merge(scoped, meta, by = "bill_id", all.x = TRUE)
scoped[, congress := as.integer(sub(".*-", "", bill_id))]
setcolorder(scoped, c("bill_id", "congress", "introduced_at", "short_title", "official_title", "policy_area",
                      "step", "source", "decision", "topic", "topic_basis"))
setorder(scoped, step, congress, bill_id)

counts <- rbind(
  dis[, .(step = "1_disagreement_manual_reconciliation", bills = .N, scoped_in = sum(scoped_in),
          out_not_relevant = sum(!relevant), out_healthcare_or_pension = sum(relevant & topic != keep_topic))],
  memo[, .(step = "2_agreement_memo_manual_check", bills = .N, scoped_in = sum(scoped_in),
           out_not_relevant = sum(!include), out_healthcare_or_pension = sum(include & topic != keep_topic))],
  rem[, .(step = "3_agreement_not_flagged", bills = .N, scoped_in = sum(scoped_in),
          out_not_relevant = 0L, out_healthcare_or_pension = sum(!scoped_in))],
  data.table(step = "4_consistency_same_bill_as_scoped_in", bills = nrow(step4), scoped_in = nrow(step4),
             out_not_relevant = 0L, out_healthcare_or_pension = 0L))
counts <- rbind(counts, counts[, .(step = "TOTAL", bills = sum(bills), scoped_in = sum(scoped_in),
                                   out_not_relevant = sum(out_not_relevant),
                                   out_healthcare_or_pension = sum(out_healthcare_or_pension))])
cat("\n==== SCOPED-IN BILLS ====\n"); print(counts)
cat("Scoped-in bills introduced 2010 or later:", scoped[introduced_at >= "2010-01-01", .N], "\n")

fwrite(scoped, file.path(out_dir, "4_scoped_in_bills.csv"))

# ---- scope status of ALL 2,529 classified bills (in or out, and why) ----
# used by 4b_consistency_check_scoped_in_out.R
status <- rbind(
  dis[, .(bill_id, step = "1_disagreement_manual_reconciliation", decision = manual_decision, topic,
          scoped_in, out_reason = fifelse(scoped_in, NA_character_,
                                  fifelse(!relevant, "manual review: not relevant", paste0("topic: ", topic))))],
  memo[, .(bill_id, step = "2_agreement_memo_manual_check", decision, topic,
           scoped_in, out_reason = fifelse(scoped_in, NA_character_,
                                   fifelse(!include, "memo check: exclude", paste0("topic: ", topic))))],
  rem[, .(bill_id, step = "3_agreement_not_flagged", decision = "both models relevant; not manually reviewed", topic,
          scoped_in, out_reason = fifelse(scoped_in, NA_character_, paste0("topic: ", topic)))],
  step4[, .(bill_id, step, decision, topic, scoped_in = TRUE, out_reason = NA_character_)],
  full[is.na(category_4o) & is.na(category_opus) & !bill_id %in% step4$bill_id,
       .(bill_id, step = "0_neither_model_relevant", decision = "neither GPT-4o nor Opus coded relevant",
         topic = NA_character_, scoped_in = FALSE, out_reason = "neither model relevant")])
stopifnot(!anyDuplicated(status$bill_id), setequal(status$bill_id, full$bill_id),
          setequal(status[scoped_in == TRUE, bill_id], scoped$bill_id))
fwrite(status, file.path(out_dir, "4_all_bills_scope_status.csv"))
cat("\nWrote 4_scoped_in_bills.csv (", nrow(scoped), "bills ) and 4_all_bills_scope_status.csv (",
    nrow(status), "bills ) to", out_dir, "\n")
