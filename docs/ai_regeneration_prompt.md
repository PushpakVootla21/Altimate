# Prompt Constraints for AI-Assisted Regeneration

Use these constraints when generating or extending this repository with an AI coding assistant:

1. Constraint: Idempotency Verification
   Ensure `make build` is idempotent. Running it twice against the same DuckDB target must produce zero logical state changes across built models.

2. Constraint: Performance Metadata
   Capture per-model execution time from dbt artifacts, compare it against a checked-in runtime baseline, and apply an Action Rigor penalty if runtime increases by more than 20 percent for a changed model.

3. Constraint: Transaction Receipt
   Generate a GitHub Step Summary that renders a markdown "Transaction Receipt" and a code-block plan view that looks like a SQL execution plan for dbt models.

4. Constraint: Repo-Grade Dashboard
   Keep `scripts/report.py` as a clean ASCII dashboard fed entirely by the normalized audit JSON.

5. Constraint: Altimate Superiority
   The local fallback may only report model-level impact. Altimate mode must report column-level impact so the difference is obvious in CI output.
