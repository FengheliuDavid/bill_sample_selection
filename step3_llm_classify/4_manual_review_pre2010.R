# Step 0 / step3_llm_classify: build the pre-2010 companion to
# manual_review_full_08_10_4o_opus_2010plus.xlsx.
#
# manual_review_full_08_10_4o_opus_2010plus.xlsx (302 rows) is the GPT-4o vs
# Claude Opus disagreement subset already manually reviewed, restricted to
# bills introduced 2010+. This script produces the COMPLEMENT: the same
# disagreement logic, applied to bills introduced BEFORE 2010, which were
# never manually reviewed. Confirmed 2026-09-03 (read-only check, no files
# changed) that llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag.csv
# contains all 2,529 Qwen-flagged bills (not just disagreements - its row
# count matches the base ..._4o_opus.csv exactly) with two extra columns
# (bill_category_detail, detail_reason) from a later classification pass;
# and that reproducing the 2010plus file's own disagreement+year filter from
# scratch gives exactly its 302 rows, and the complement (pre-2010
# disagreements) is 340 rows out of 642 total disagreements across all
# years (302 + 340 = 642) - so this script's output should be 340 rows.
#
# UPDATED 2026-09-09: co-author added
# llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv,
# which is the same 2,529-row file with a `summary` column built in - reused
# in place of the original womens_flag file, so the summary text no longer
# needs to be read from the D:\bill_summary\...\{bill_id}_summary.txt files
# (that path doesn't exist on every machine, confirmed 2026-09-03 it wasn't
# present on this one).
#
# Written as a NEW script rather than editing 1_compare_full_sample_bills_
# 08_10_4o_opus.py or 3_regen_manual_review_full_08_10.py (both of which
# already exist and are a co-author's - not modified here), reusing the same
# disagreement definition (`is_flagged`) and manual-review xlsx column
# layout/coloring as script 3, translated to R per PI request 2026-09-03.
#
# Inputs:
#   - OUTPUT/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv
#       (all 2,529 classified bills, with bill_category_detail/detail_reason
#       and a built-in summary column)
#   - OUTPUT/manual_review_full_08_10_4o_opus_2010plus.xlsx
#       (used only as a cross-check that this script's disagreement logic
#       reproduces its exact 302 bill_ids - not merged into the output)
# Output:
#   - OUTPUT/manual_review_full_08_10_4o_opus_2010pre.xlsx

library(data.table)
library(openxlsx)
library(readxl)

setwd("C:/Users/SCHERF/Dropbox/Legislator_PACs_AR_AS_TN/x__Code/Step_0_bill_sample_selection/step3_llm_classify")

WOMENS_FLAG_CSV <- "OUTPUT/llm_bill_VT27_compare_full_08_10_4o_opus_womens_flag_has_summary.csv"
REVIEW_2010PLUS_XLSX <- "OUTPUT/manual_review_full_08_10_4o_opus_2010plus.xlsx"
META_CSV <- "INPUT/llm_input_metadata_no_prefilter.csv"
OUT_XLSX <- "OUTPUT/manual_review_full_08_10_4o_opus_2010pre.xlsx"

# ---- load ----
bills <- fread(WOMENS_FLAG_CSV, encoding = "UTF-8")
cat("Bills in womens_flag file:", nrow(bills), "\n")

meta <- fread(META_CSV, encoding = "UTF-8", select = c("bill_id", "introduced_at"))
bills <- merge(bills, meta, by = "bill_id", all.x = TRUE)
cat("Matched introduced_at for:", sum(!is.na(bills$introduced_at)), "of", nrow(bills), "bills\n")

# ---- same disagreement definition as 3_regen_manual_review_full_08_10.py's
# is_flagged(): flagged unless blank/0/[]/API error ----
is_flagged <- function(x) {
  x <- trimws(as.character(x))
  !(is.na(x) | x %in% c("", "0", "0.0", "[]", "API error", "NA"))
}
bills[, flagged_4o := is_flagged(category_4o)]
bills[, flagged_opus := is_flagged(category_opus)]
bills[, disagree := flagged_4o != flagged_opus]
bills[, intro_year := as.integer(substr(introduced_at, 1, 4))]

cat("Total disagreements (all years):", sum(bills$disagree), "\n")

pre2010 <- bills[disagree == TRUE & intro_year < 2010]
post2010 <- bills[disagree == TRUE & intro_year >= 2010]
cat("Disagreements before 2010 (this script's output):", nrow(pre2010), "\n")
cat("Disagreements 2010+:", nrow(post2010), "\n")

# ---- cross-check against the existing 2010plus file: same bill_ids, no
# overlap with what we're producing here ----
if (file.exists(REVIEW_2010PLUS_XLSX)) {
  existing_2010plus <- as.data.table(read_excel(REVIEW_2010PLUS_XLSX, sheet = 1))
  n_match <- length(intersect(existing_2010plus$bill_id, post2010$bill_id))
  cat("\nCross-check vs existing 2010plus file:", nrow(existing_2010plus), "rows there,",
      n_match, "of", nrow(post2010), "reproduced bill_ids match\n")
  n_overlap <- length(intersect(existing_2010plus$bill_id, pre2010$bill_id))
  if (n_overlap > 0) {
    cat("WARNING:", n_overlap, "bill_ids in this script's pre-2010 output ALSO appear in the",
        "existing 2010plus file - investigate before trusting the output.\n")
  } else {
    cat("No overlap between this script's pre-2010 output and the existing 2010plus file - good.\n")
  }
} else {
  cat("\nNOTE:", REVIEW_2010PLUS_XLSX, "not found - skipping cross-check.\n")
}

# ---- summary column now comes straight from the _has_summary input file -
# truncate to first 150 words, same preview length script 3 used ----
truncate_150 <- function(txt) {
  txt <- trimws(as.character(txt))
  if (is.na(txt) || txt == "") return("")
  words <- strsplit(txt, "\\s+")[[1]]
  paste(head(words, 150), collapse = " ")
}
pre2010[, summary := vapply(summary, truncate_150, character(1))]
cat("Rows with non-empty summary:", sum(pre2010$summary != ""), "of", nrow(pre2010), "\n")

# ---- build xlsx, same column layout/coloring as script 3's manual review
# format ----
out <- pre2010[, .(
  bill_id, introduced_at, official_title, short_title, policy_area, summary,
  `4o_cat` = category_4o, `4o_type` = bill_type_4o, `4o_bill_cat` = bill_category_4o, `4o_reason` = reason_4o,
  opus_cat = category_opus, opus_type = bill_type_opus, opus_bill_cat = bill_category_opus, opus_reason = reason_opus,
  manual_decision = "", notes = ""
)]
setorder(out, bill_id)

wb <- createWorkbook()
addWorksheet(wb, "Manual Review")

col_widths <- c(14, 14, 60, 30, 20, 60, 7, 14, 12, 60, 8, 14, 12, 60, 16, 40)
setColWidths(wb, "Manual Review", cols = seq_along(col_widths), widths = col_widths)

header_style_meta   <- createStyle(fontColour = "#FFFFFF", fgFill = "#404040", textDecoration = "bold", valign = "center")
header_style_4o     <- createStyle(fontColour = "#FFFFFF", fgFill = "#1F4E79", textDecoration = "bold", valign = "center")
header_style_opus   <- createStyle(fontColour = "#FFFFFF", fgFill = "#3B1A6B", textDecoration = "bold", valign = "center")
header_style_manual <- createStyle(fontColour = "#FFFFFF", fgFill = "#7B2C2C", textDecoration = "bold", valign = "center")
body_style <- createStyle(wrapText = TRUE, valign = "top")

meta_cols   <- 1:6
cols_4o     <- 7:10
cols_opus   <- 11:14
manual_cols <- 15:16

writeData(wb, "Manual Review", out, startRow = 1, headerStyle = header_style_meta)
addStyle(wb, "Manual Review", header_style_4o, rows = 1, cols = cols_4o)
addStyle(wb, "Manual Review", header_style_opus, rows = 1, cols = cols_opus)
addStyle(wb, "Manual Review", header_style_manual, rows = 1, cols = manual_cols)
addStyle(wb, "Manual Review", body_style, rows = 2:(nrow(out) + 1), cols = seq_along(col_widths),
         gridExpand = TRUE, stack = TRUE)
freezePane(wb, "Manual Review", firstActiveRow = 2)
setRowHeights(wb, "Manual Review", rows = 1, heights = 20)

saveWorkbook(wb, OUT_XLSX, overwrite = TRUE)
cat("\nWrote:", OUT_XLSX, "(", nrow(out), "rows )\n")
