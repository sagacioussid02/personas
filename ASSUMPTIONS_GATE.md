# Assumptions Gate — Operator Confirmation Required

This document tracks operator sign-off on the eight unconfirmed assumptions listed in [`CHARTER.md`](./CHARTER.md). No code implementation may proceed on paths that depend on these assumptions until the operator has explicitly confirmed them in this checklist.

## Purpose

- **Prevent implementation waste**: Code built on unconfirmed assumptions is rework when assumptions change.
- **Enforce operator agency**: The operator (not engineers) confirms the foundational decisions.
- **Gate feature PRs**: CI blocks any feature PR that touches code paths gated on an unconfirmed assumption.

## Checklist — Operator Sign-Off Required

### Assumption 1: Interaction Modality is Text-First at Launch

**Statement:** The primary user interaction channel for twins is text (chat) at launch. Voice and video are out of scope.

**Code Paths Gated On This:**
- API schema design (`backend/api/routes/*`)
- Frontend chat UI (`frontend/app/chat/`)
- Message model (`backend/models/message.py`)
- LLM client text processing (`backend/llm/client/*`)

**Status:** ⏳ Awaiting operator confirmation

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Notes:** _________________________________________________________________

---

### Assumption 2: Persona Data Source is User-Provided Input

**Statement:** Users provide persona context via text input, documents, and Q&A. No data crawling, social media scraping, or external data sources are used.

**Code Paths Gated On This:**
- Data ingestion pipeline (`backend/data/ingest/`)
- Context loader (`backend/context.py`)
- Document upload handler (`backend/api/routes/upload`)
- S3 storage layer (`backend/resources.py`)

**Status:** ⏳ Awaiting operator confirmation

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Notes:** _________________________________________________________________

---

### Assumption 3: Target User is Individual Professionals or Creators

**Statement:** Primary users are individual experts, founders, or public figures, not enterprises or B2B teams.

**Code Paths Gated On This:**
- User onboarding flow (`frontend/app/create/`)
- Persona model (`backend/models/persona.py`)
- Pricing/billing logic (if applicable)
- Authentication scopes (`backend/auth/`)

**Status:** ⏳ Awaiting operator confirmation

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Notes:** _________________________________________________________________

---

### Assumption 4: Hosting/Deployment is Cloud SaaS

**Statement:** The primary deployment target is AWS Lambda/Bedrock/S3 as a managed SaaS. On-premises or self-hosted deployments are not a launch requirement.

**Code Paths Gated On This:**
- Infrastructure as Code (`terraform/*`, `backend/deploy.py`)
- Lambda handler (`backend/lambda_handler.py`)
- S3 integration (`backend/resources.py`)
- CloudFront configuration (if applicable)

**Status:** ⏳ Awaiting operator confirmation

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Notes:** _________________________________________________________________

---

### Assumption 5: Persona Consistency Score Threshold is ≥ 80% or Cosine Similarity ≥ 0.85

**Statement:** A persona passes consistency evaluation if blind raters agree with on-persona responses ≥ 80% of the time, OR embedding similarity between twin and reference responses ≥ 0.85.

**Code Paths Gated On This:**
- Evaluation harness (`backend/persona/eval/`)
- Success metrics dashboard (if applicable)
- Acceptance test suite (`tests/metrics/success_metrics_test.py::PersonaConsistencyEvaluator`)
- Production gating (if consistency gates deployments)

**Status:** ⏳ Awaiting operator confirmation

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Notes:** _________________________________________________________________

---

### Assumption 6: Time-to-First-Twin Target is ≤ 10 Minutes

**Statement:** A new user can complete persona setup and receive their first on-persona response within 10 minutes of signup.

**Code Paths Gated On This:**
- Onboarding flow (`frontend/app/create/form/page.tsx`)
- Persona initialization (`backend/models/persona.py`)
- First-call latency optimization (`backend/llm/client/*`)
- Analytics/monitoring (`backend/observability/`)

**Status:** ⏳ Awaiting operator confirmation

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Notes:** _________________________________________________________________

---

### Assumption 7: Active Twin Retention is 60% at 30 Days

**Statement:** Success means 60% of created twins are queried at least once per week, measured at 30 days post-creation.

**Code Paths Gated On This:**
- Retention tracking (`backend/observability/metrics.py`)
- Engagement notifications (if applicable)
- Dashboard queries (`backend/api/routes/analytics`)
- Product decisions (feature prioritization, churn intervention)

**Status:** ⏳ Awaiting operator confirmation

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Notes:** _________________________________________________________________

---

### Assumption 8: Persona Coverage Breadth Uses N Distinct Topic Domains

**Statement:** Personas are evaluated on how many distinct topic areas they can answer questions about (e.g., "leadership", "finance", "ethics"). The operator must define N (minimum topic domains) and the evaluation suite.

**Code Paths Gated On This:**
- Topic taxonomy definition (operator-provided)
- Evaluation dataset (`backend/data/eval/topics/`)
- Coverage scorer (`backend/persona/eval/coverage.py`)
- Dashboard/reporting (`backend/api/routes/eval`)

**Status:** ⏳ Awaiting operator confirmation (N = ____, eval suite = ____)

**Operator Confirmation:** [ ] Approved | [ ] Rejected  
**Operator Name:** ________________  
**Date:** ________________  
**Topic Domains (N):** ____________________  
**Eval Suite Reference:** ____________________  
**Notes:** _________________________________________________________________

---

## Merge Gate Enforcement

**CI Workflow:** `.github/workflows/assumptions-gate.yml`

Any PR that touches the code paths listed above will be blocked from merge unless:
1. The corresponding assumption row in this document shows **"Approved"** and is signed by the operator, OR
2. The PR includes a **Decision Record** that explicitly re-confirms or rejects the assumption

**How to unlock a blocked PR:**
1. Have the operator review this gate and sign off on the relevant assumption(s)
2. Push a commit to the PR branch that updates this document with the operator's confirmation
3. CI will re-run and pass if all assumptions are confirmed

---

## Audit Trail

| Date | Assumption(s) | Action | Operator | Notes |
|------|---|---|---|---|
| (none yet) | — | — | — | Waiting for operator review |

---

## References

- **Charter Document:** [`CHARTER.md`](./CHARTER.md) — Full governance document
- **Success Metrics Harness:** [`tests/metrics/success_metrics_test.py`](./tests/metrics/success_metrics_test.py) — Measurement framework
- **Constraint Verification:** [`tests/constraints/constraint_verification.py`](./tests/constraints/constraint_verification.py) — Automated compliance checks
