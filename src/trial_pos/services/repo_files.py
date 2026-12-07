"""The file names the pipeline writes and reads, in one place (D-121, 2026-12-06).

These were constants in the scripts that write each file, and other scripts imported them
from those scripts (or redefined them: LABELS_FILE and PURPLEBOOK_FILE had two copies). The
scripts now take their constants from here under their old names, so existing imports keep
working; new code imports this module, never a script."""
from __future__ import annotations

# scripts/pull_aact_results.py
TRIAL_LABELS = "trial_labels.csv"
# scripts/pull_aact_fields.py
REGISTRATION_FIELDS = "trial_registration_fields.csv"
REGISTRATION_TEXT = "trial_registration_text.csv"
REGISTRATION_PROVENANCE = "trial_registration_fields.provenance.csv"
REGISTRATION_MANIFEST = "trial_registration_fields.manifest.json"
# scripts/resolve_trial_drugs.py
DRUGCENTRAL_MANIFEST = "drugcentral.manifest.json"
DRUG_AGENTS = "trial_drug_agents.csv"
DRUG_RESOLUTION = "trial_drug_resolution.csv"
LEARNED_CODES = "learned_codes.csv"
UNII_IDENTITIES = "unii_identities.csv"
# data\purplebook\ (the owner's export)
PURPLEBOOK_EXPORT = "Advanced_Search.csv"
# scripts/match_form_approvals.py
FORM_APPROVALS = "trial_drug_form_approvals.csv"
FORM_APPROVALS_MANIFEST = "trial_drug_form_approvals.manifest.json"
# scripts/build_drug_first_approvals.py
FIRST_APPROVALS = "drug_first_approvals.csv"
FIRST_APPROVALS_MANIFEST = "drug_first_approvals.manifest.json"
# scripts/build_targets.py
TARGETS = "trial_targets.csv"
TARGETS_MANIFEST = "trial_targets.manifest.json"
# scripts/build_features.py
FEATURES = "trial_features.csv"
FEATURES_MANIFEST = "trial_features.manifest.json"
# scripts/train_target.py (one folder per target under the models directory)
SERVED_MODEL = "final_model.pkl"
