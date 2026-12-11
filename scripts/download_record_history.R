# D-128 (2026-12-09): version 0 -- the record AS FIRST REGISTERED -- of each trial's
# ClinicalTrials.gov entry, through the cthist package (Carlisle 2022, PLOS ONE
# doi:10.1371/journal.pone.0270909; CRAN, AGPL >= 3, used here only as a downloader).
# AACT keeps only each record's CURRENT dates, so the planned primary completion is
# overwritten by the actual one; version 0 holds the plan, which is what a prediction made
# before readout can know (D-118).
# Resumable: cthist keeps the rows already downloaded in the output file and fetches the rest.
#
# Usage (from the repo root):
#   Rscript scripts\download_record_history.R <ids.txt or NCT1,NCT2,...> <output.csv>
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2) {
  stop("usage: Rscript scripts/download_record_history.R <ids file or comma list> <output.csv>")
}
if (!requireNamespace("cthist", quietly = TRUE)) {
  stop("cthist is not installed: in R, install.packages('cthist')")
}
ids <- if (file.exists(args[1])) readLines(args[1], warn = FALSE) else strsplit(args[1], ",")[[1]]
ids <- unique(trimws(ids))
ids <- ids[grepl("^NCT[0-9]{8}$", ids)]
if (length(ids) == 0) stop("no well-formed NCT IDs")
cat("cthist", as.character(utils::packageVersion("cthist")), "|", R.version.string,
    "| trials", length(ids), "| output", args[2], "\n")
cthist::clinicaltrials_gov_download(ids, output_filename = args[2], earliest = TRUE)
hv <- utils::read.csv(args[2], stringsAsFactors = FALSE)
cat("\nrows", nrow(hv), "| trials", length(unique(hv[[1]])), "\ncolumns:\n")
print(names(hv))
show <- intersect(c("nctid", "version_number", "total_versions", "version_date",
                    "study_start_date", "primary_completion_date",
                    "primary_completion_date_type", "enrolment", "enrolment_type"), names(hv))
cat("\nfirst rows of the key columns:\n")
print(utils::head(hv[, show, drop = FALSE], 5))
