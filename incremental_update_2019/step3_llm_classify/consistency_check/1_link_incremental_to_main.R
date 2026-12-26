# 1_link_incremental_to_main.R
#
# Consistency check (PI request 2026-12-23): are the relevance calls for the
# 2016-2019 incremental bills consistent with how the main Step 0 sample was
# coded? Relevance only - BEFORE the healthcare/pension topic screen (the PI is
# keeping those bills in for now; no topic is assigned to the new bills yet).
#
# Reporting only. Reads existing files; nothing is recoded and no input file is
# modified. Writes only to this folder.
#
# MAIN SAMPLE relevance label (before the topic screen), from
# OUTPUT/4_scoped_in_bills/4_all_bills_scope_status.csv:
#   disagreement bills (step 1)   manual_decision: *-Yes -> relevant, *-No -> not relevant
#   agreement memo bills (step 2) memo decision: include -> relevant, exclude -> not relevant
#   agreed, never flagged (step 3) relevant (both models said relevant, never reviewed)
#   same bill as scoped-in (step 4) relevant (PI decision 2026-09-30)
#   neither model relevant (step 0) not relevant
# Bills Qwen screened out (in the 94,365-bill input but not among the 2,529 sent
# to GPT-4o/Opus) are "not relevant (Qwen screen)"; only their titles are available.
#
# NEW BILLS (241 Qwen candidates): models agree -> that call; the 54 disagreements
# -> manual_decision in manual_review_incremental_4o_opus_with_dates_AS_AR_12.23.26_final.xlsx.
#
# LINKS (same rules as 4b_consistency_check_scoped_in_out.R): identical official
# title or identical short title after dropping years and punctuation, or
# near-identical summary (word-set Jaccard >= 0.85). Main-sample summaries are
# cut at 150 words in the comparison file, so new summaries are cut the same way.
#
# OUTPUTS (this folder):
#   1_links.csv                 every new bill linked to a main or another new bill, with both calls
#   1_nearest_main_bills.csv    for each of the 54, the 5 most similar main-sample bills (TF-IDF cosine on
#                               title + summary) and their calls - precedents to read, not links

suppressWarnings(suppressMessages({ library(data.table); library(Matrix); library(readxl) }))
# Resolve the project from this script. For interactive use, start in consistency_check/.
script_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
script_dir <- if (length(script_arg)) dirname(sub("^--file=", "", script_arg[1])) else getwd()
out <- normalizePath(script_dir, mustWork = TRUE)
root <- normalizePath(file.path(out, "..", "..", ".."), mustWork = TRUE)

norm <- function(x) {
  x <- tolower(ifelse(is.na(x), "", x))
  x <- gsub("\\b(of )?(19|20)[0-9]{2}\\b", "", x)
  trimws(gsub("[^a-z0-9]+", " ", x))
}
first_words <- function(x, n = 150) vapply(strsplit(ifelse(is.na(x), "", x), "\\s+"),
                                            function(w) paste(head(w, n), collapse = " "), "")

# ---- main sample ----
full <- fread(file.path(root, "step3_llm_classify/OUTPUT/0_original_pre_and_post_2010/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv"),
              select = c("bill_id", "short_title", "official_title", "policy_area", "summary"))
st <- fread(file.path(root, "step3_llm_classify/OUTPUT/4_scoped_in_bills/4_all_bills_scope_status.csv"))
main <- merge(full, st, by = "bill_id"); stopifnot(nrow(main) == 2529)
main[, relevant := fcase(step == "1_disagreement_manual_reconciliation", grepl("Yes$", decision),
                         step == "2_agreement_memo_manual_check", decision == "include",
                         step == "3_agreement_not_flagged", TRUE,
                         step == "4_consistency_same_bill_as_scoped_in", TRUE,
                         step == "0_neither_model_relevant", FALSE)]
stopifnot(!anyNA(main$relevant))
main[, how := fcase(step == "1_disagreement_manual_reconciliation", paste0("manual review: ", decision),
                    step == "2_agreement_memo_manual_check", paste0("agreement memo: ", decision),
                    step == "3_agreement_not_flagged", "both models relevant (not reviewed)",
                    step == "4_consistency_same_bill_as_scoped_in", "added: same bill as scoped-in",
                    step == "0_neither_model_relevant", "neither model relevant")]
main[, `:=`(set = "main", topic_main = topic)]
cat("Main sample: relevant", main[relevant == TRUE, .N], "| not relevant", main[relevant == FALSE, .N], "\n")

meta <- fread(file.path(root, "step1_pull_bills/llm_input_metadata_no_prefilter.csv"),
              select = c("bill_id", "official_title", "short_title", "policy_area"))
qs <- meta[!bill_id %in% main$bill_id]
qs[, `:=`(set = "main_qwen_out", relevant = FALSE, how = "Qwen screened out", summary = NA_character_, topic_main = NA_character_)]
cat("Main input bills screened out by Qwen:", nrow(qs), "\n")

# ---- new bills ----
cmp <- fread(file.path(root, "incremental_update_2019/step3_llm_classify/OUTPUT/compare_incremental_4o_opus.csv"))
stopifnot(nrow(cmp) == 241)
mr <- as.data.table(read_excel(file.path(root, "incremental_update_2019/step3_llm_classify/manual_review/manual_review_incremental_4o_opus_with_dates_AS_AR_12.23.26_final.xlsx")))
setnames(mr, "4o", "bill_id")
stopifnot(nrow(mr) == 54, all(mr$bill_id %in% cmp$bill_id), !anyNA(mr$manual_decision))
inc <- fread(file.path(root, "incremental_update_2019/step0_audit/OUTPUT/combined/incremental_bill_ids.csv"))
sumcol <- intersect(c("summary", "summary_text", "selected_summary"), names(inc))[1]
stopifnot(!is.na(sumcol))
new <- merge(cmp[, .(bill_id, official_title, short_title, policy_area, c4o = category_4o, copus = category_opus)],
             inc[, .(bill_id, summary = get(sumcol))], by = "bill_id", all.x = TRUE)
new <- merge(new, mr[, .(bill_id, manual_decision)], by = "bill_id", all.x = TRUE)
new[, `:=`(r4o = !is.na(c4o) & c4o == 1, ropus = !is.na(copus) & copus == 1)]
new[, relevant := fifelse(!is.na(manual_decision), grepl("Yes$", manual_decision), r4o)]
stopifnot(new[is.na(manual_decision), all(r4o == ropus)], new[!is.na(manual_decision), all(r4o != ropus)])
new[, how := fifelse(!is.na(manual_decision), paste0("manual review: ", manual_decision),
                     fifelse(relevant, "both models relevant", "neither model relevant"))]
new[, `:=`(set = "new", topic_main = NA_character_, summary = first_words(summary))]
cat("New bills:", nrow(new), "| manual review", new[!is.na(manual_decision), .N],
    "| relevant", new[relevant == TRUE, .N], "| summaries missing", new[is.na(summary) | summary == "", .N], "\n")

cols <- c("bill_id", "set", "relevant", "how", "topic_main", "official_title", "short_title", "policy_area", "summary")
b <- rbind(new[, ..cols], main[, ..cols], qs[, ..cols])
b[, `:=`(k_off = norm(official_title), k_short = norm(short_title))]

# ---- links: titles ----
pairs_by_key <- function(k, type) {
  d <- b[get(k) != "", .(bill_id, set, key = get(k))]
  d <- d[d[, .N, by = key][N > 1], on = "key", nomatch = NULL]
  p <- d[d, on = "key", allow.cartesian = TRUE, nomatch = NULL][bill_id != i.bill_id & set == "new"]
  p[, .(a = bill_id, b = i.bill_id, type = type)]
}
e <- rbind(pairs_by_key("k_off", "official_title"), pairs_by_key("k_short", "short_title"))

# ---- links: near-identical summaries (new vs main sample and new vs new) ----
bs <- b[set != "main_qwen_out"]
bs[, s := norm(sub("^[^-]{0,200} - ", "", summary))]
tok <- bs[, .(w = unique(strsplit(s, " ", fixed = TRUE)[[1]])), by = bill_id][nchar(w) >= 3]
df  <- tok[, .N, by = w]
tok <- tok[w %in% df[N <= 0.10 * nrow(bs), w]]
ids <- bs$bill_id; words <- unique(tok$w)
M <- sparseMatrix(i = match(tok$bill_id, ids), j = match(tok$w, words), x = 1, dims = c(length(ids), length(words)))
isnew <- bs$set == "new"
inter <- as.matrix(tcrossprod(M[isnew, , drop = FALSE], M))
sz <- rowSums(M)
ij <- which(inter >= 5, arr.ind = TRUE)
jac <- inter[ij] / (sz[which(isnew)][ij[, 1]] + sz[ij[, 2]] - inter[ij])
es <- data.table(a = ids[which(isnew)][ij[, 1]], b = ids[ij[, 2]], jaccard = round(jac, 3))[a != b]
e <- rbind(e[, jaccard := NA_real_], es[jaccard >= 0.85, .(a, b, type = "summary", jaccard)])
e <- e[, .(type = paste(sort(unique(type)), collapse = "+"), jaccard = suppressWarnings(max(jaccard, na.rm = TRUE))), by = .(a, b)]
e[!is.finite(jaccard), jaccard := NA]
# summary similarity for every linked pair, where both summaries exist
e <- merge(e, es[, .(a, b, jac_any = jaccard)], by = c("a", "b"), all.x = TRUE)
e[is.na(jaccard), jaccard := jac_any][, jac_any := NULL]

li <- b[, .(bill_id, set, relevant, how, topic_main, official_title, short_title, summary)]
L <- merge(e, setnames(copy(li), paste0("new_", names(li))), by.x = "a", by.y = "new_bill_id")
L <- merge(L, setnames(copy(li), paste0("other_", names(li))), by.x = "b", by.y = "other_bill_id")
L[, conflict := new_relevant != other_relevant]
L[, manual_new := grepl("^manual", new_how)]
setcolorder(L, c("a", "b", "type", "jaccard", "conflict", "manual_new"))
setnames(L, c("a", "b"), c("new_bill_id", "other_bill_id"))
setorder(L, -manual_new, -conflict, new_bill_id, other_set, other_bill_id)
cat("\nLinked pairs involving a new bill:", nrow(L), "| new bills with a link:", uniqueN(L$new_bill_id), "\n")
print(L[, .N, by = .(manual_new, other_set, conflict)][order(-manual_new, other_set, conflict)])
fwrite(L, file.path(out, "1_links.csv"))

# ---- nearest main-sample bills for the 54 (precedents to read) ----
bt <- b[set != "main_qwen_out"]
bt[, s := norm(paste(official_title, short_title, sub("^[^-]{0,200} - ", "", summary)))]
tok <- bt[, .(w = strsplit(s, " ", fixed = TRUE)[[1]]), by = bill_id][nchar(w) >= 3][, .N, by = .(bill_id, w)]
df <- tok[, .(df = uniqueN(bill_id)), by = w][df >= 2 & df <= 0.10 * nrow(bt)]
tok <- tok[df, on = "w", nomatch = NULL][, x := (1 + log(N)) * log(nrow(bt) / df)]
ids <- bt$bill_id; words <- unique(tok$w)
X <- sparseMatrix(i = match(tok$bill_id, ids), j = match(tok$w, words), x = tok$x, dims = c(length(ids), length(words)))
X <- Diagonal(x = 1 / pmax(sqrt(rowSums(X^2)), 1e-9)) %*% X
q <- match(new[!is.na(manual_decision), bill_id], ids); m <- which(bt$set == "main")
S <- as.matrix(tcrossprod(X[q, , drop = FALSE], X[m, , drop = FALSE]))
nn <- rbindlist(lapply(seq_along(q), function(k) {
  o <- order(-S[k, ])[1:5]
  data.table(new_bill_id = ids[q[k]], rank = 1:5, main_bill_id = ids[m][o], cosine = round(S[k, o], 3))
}))
nn <- merge(nn, new[, .(new_bill_id = bill_id, new_how = how, new_relevant = relevant, new_title = official_title)], by = "new_bill_id")
nn <- merge(nn, main[, .(main_bill_id = bill_id, main_how = how, main_relevant = relevant, main_topic = topic,
                         main_short = short_title, main_title = official_title, main_summary = summary)], by = "main_bill_id")
nn[, same_call := new_relevant == main_relevant]
setorder(nn, new_bill_id, rank)
cat("\nNearest main bills (top 5) agreeing with the new call:", round(100 * mean(nn$same_call)), "%\n")
print(nn[rank <= 3, .(share_same = round(mean(same_call), 2)), by = .(new_bill_id, new_how)][order(share_same)][1:20])
fwrite(nn, file.path(out, "1_nearest_main_bills.csv"))
cat("\nWrote 1_links.csv and 1_nearest_main_bills.csv\n")
