# 4b_consistency_check_scoped_in_out.R
#
# Consistency check (PI request 2026-09-30): do scoped-in and scoped-out bills
# include bills that are the same bill, or virtually identical? Typically a
# bill reintroduced in several Congresses, or a House/Senate companion pair.
# Such a group should normally be all-in or all-out.
#
# Universe: all 2,529 classified bills
# (0_original_pre_and_post_2010/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv),
# with each bill's in/out status and reason from 4_all_bills_scope_status.csv
# (written by 4_compile_scoped_in_bills.R - run that first).
#
# Two bills are linked if ANY of these holds:
#   official_title - identical official title after dropping years and punctuation
#   short_title    - identical short title after dropping years and punctuation
#                    (weaker: short titles can be shared by unrelated bills, e.g.
#                    "CARE Act", so these links are labelled and were read by Claude)
#   summary        - near-identical CRS summary: word-set overlap (Jaccard) >= 0.85
#                    after dropping the leading short-title phrase, years and
#                    very common words
# Linked bills are grouped (connected components). A group is reported when it
# mixes scoped-in and scoped-out bills, unless its out bills are known name
# collisions identified by Claude (reviewed_different_bills below). The output files are written
# only when there is something to review; otherwise any old ones are removed.
#
# Reporting only - nothing is recoded, no input file is modified.
#
# OUTPUTS (this folder):
#   4b_mixed_groups.csv   one row per bill in a mixed group, with status, reason, titles and summary
#   4b_group_summary.csv  one row per mixed group: size, in/out counts, link types, out reasons

suppressWarnings(suppressMessages({ library(data.table); library(Matrix) }))

setwd("C:/Users/SCHERF/Dropbox/Legislator_PACs_AR_AS_TN/x__Code/Step_0_bill_sample_selection/step3_llm_classify/OUTPUT")
out_dir <- "4_scoped_in_bills"
jaccard_min <- 0.85

full <- fread("0_original_pre_and_post_2010/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv",
              select = c("bill_id", "short_title", "official_title", "policy_area", "summary"))
status <- fread(file.path(out_dir, "4_all_bills_scope_status.csv"))
b <- merge(full, status, by = "bill_id")
stopifnot(nrow(b) == nrow(full))
cat("Bills:", nrow(b), "| scoped in:", b[scoped_in == TRUE, .N], "| out:", b[scoped_in == FALSE, .N], "\n")

norm <- function(x) {
  x <- tolower(ifelse(is.na(x), "", x))
  x <- gsub("\\b(of )?(19|20)[0-9]{2}\\b", "", x)
  trimws(gsub("[^a-z0-9]+", " ", x))
}
b[, `:=`(k_off = norm(official_title), k_short = norm(short_title))]

# ---- links ----
pairs_by_key <- function(k, type) {
  d <- b[get(k) != "", .(bill_id, key = get(k))]
  d <- d[d[, .N, by = key][N > 1], on = "key", nomatch = NULL]
  d[d, on = "key", allow.cartesian = TRUE, nomatch = NULL][bill_id < i.bill_id, .(a = bill_id, b = i.bill_id, type = type)]
}
e_off <- pairs_by_key("k_off", "official_title")
e_short <- pairs_by_key("k_short", "short_title")

# summary near-duplicates (word-set Jaccard)
b[, s := norm(sub("^[^-]{0,200} - ", "", summary))]          # drop "Short Title Act - " lead-in
tok <- b[, .(w = unique(strsplit(s, " ", fixed = TRUE)[[1]])), by = bill_id][nchar(w) >= 3]
df <- tok[, .N, by = w]
tok <- tok[w %in% df[N <= 0.10 * nrow(b), w]]                  # drop words in >10% of bills
ids <- b$bill_id; words <- unique(tok$w)
M <- sparseMatrix(i = match(tok$bill_id, ids), j = match(tok$w, words), x = 1, dims = c(length(ids), length(words)))
inter <- tcrossprod(M)
sz <- rowSums(M)
ij <- which(inter >= 5, arr.ind = TRUE)
ij <- ij[ij[, 1] < ij[, 2], , drop = FALSE]
jac <- inter[ij] / (sz[ij[, 1]] + sz[ij[, 2]] - inter[ij])
e_sum <- data.table(a = ids[ij[, 1]], b = ids[ij[, 2]], jaccard = round(jac, 3))[jaccard >= jaccard_min]
e_sum[, type := "summary"]
cat("Links: official title", nrow(e_off), "| short title", nrow(e_short), "| summary (Jaccard >=", jaccard_min, ")", nrow(e_sum), "\n")

edges <- rbind(e_off, e_short, e_sum[, .(a, b, type)])
edges <- edges[, .(type = paste(sort(unique(type)), collapse = "+")), by = .(a, b)]

# ---- connected components ----
comp <- setNames(seq_along(ids), ids)
find <- function(x) { while (comp[x] != x) x <- comp[x]; x }
for (r in seq_len(nrow(edges))) {
  ra <- find(match(edges$a[r], ids)); rb <- find(match(edges$b[r], ids))
  if (ra != rb) comp[max(ra, rb)] <- min(ra, rb)
}
b[, grp := vapply(seq_along(ids), function(i) find(i), 1L)[match(bill_id, ids)]]
g <- b[, .(n = .N, n_in = sum(scoped_in)), by = grp][n > 1]
cat("Groups of linked bills:", nrow(g), "| all in:", g[n_in == n, .N], "| all out:", g[n_in == 0, .N],
    "| MIXED:", g[n_in > 0 & n_in < n, .N], "\n")

mixed <- g[n_in > 0 & n_in < n]

# Known name collisions, identified by Claude from the summaries 2026-09-30
# (not a research-team review): these bills share a title with
# scoped-in bills but are different legislation, so their different outcome is
# correct. Groups whose out bills are all listed here are not reported.
reviewed_different_bills <- c(
  "hr980-113", "s468-113",   # "CARE Act" = Coal Accountability and Retired Employee Act (miners' pension),
                             #   not the child-labor CARE Act
  "hr3460-112")              # "American Jobs First Act of 2011" = foreign-dividend tax bill, not the H-1B bills
known <- b[grp %in% mixed$grp & scoped_in == FALSE, .(all_known = all(bill_id %in% reviewed_different_bills)), by = grp]
cat("Mixed groups explained by reviewed name collisions (not reported):", known[all_known == TRUE, .N], "\n")
mixed <- mixed[!grp %in% known[all_known == TRUE, grp]]
cat("Mixed groups to review:", nrow(mixed), "\n")
if (nrow(mixed) == 0) {
  # nothing inconsistent: remove any output left from an earlier run so it can't be mistaken for current
  unlink(file.path(out_dir, c("4b_mixed_groups.csv", "4b_group_summary.csv")))
  cat("No inconsistencies - no output files written.\n")
  quit(save = "no")
}
mb <- b[grp %in% mixed$grp]
# link types within each group, and the bill's own links
grp_of <- setNames(b$grp, b$bill_id)
gl <- edges[, .(grp = grp_of[a], type)][grp %in% mixed$grp,
            .(link_types = paste(sort(unique(unlist(strsplit(type, "\\+")))), collapse = "+")), by = grp]
mixed <- merge(mixed, gl, by = "grp")
mixed <- merge(mixed, mb[scoped_in == FALSE, .(out_reasons = paste(sort(unique(out_reason)), collapse = "; ")), by = grp], by = "grp")
mixed <- mixed[order(-n)][, group_id := sprintf("G%03d", .I)]
mb <- merge(mb, mixed[, .(grp, group_id, link_types)], by = "grp")
mb[, congress := as.integer(sub(".*-", "", bill_id))]
setorder(mb, group_id, -scoped_in, congress, bill_id)
cat("Mixed groups by link type:\n"); print(mixed[, .N, by = link_types][order(-N)])
cat("Out reasons in mixed groups:\n"); print(mb[scoped_in == FALSE, .N, by = out_reason][order(-N)])

fwrite(mb[, .(group_id, link_types, bill_id, congress, scoped_in, step, decision, topic, out_reason,
              short_title, official_title, policy_area, summary = substr(summary, 1, 1500))],
       file.path(out_dir, "4b_mixed_groups.csv"))
fwrite(mixed[, .(group_id, n_bills = n, n_in, n_out = n - n_in, link_types, out_reasons)],
       file.path(out_dir, "4b_group_summary.csv"))
cat("\nWrote 4b_mixed_groups.csv (", nrow(mb), "bills in", nrow(mixed), "mixed groups ) and 4b_group_summary.csv\n")
