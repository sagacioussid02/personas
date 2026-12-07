# Charter v1 — Twin

## Goal

Twin is an AI persona / digital twin platform that enables users to create, configure, and interact with persistent AI representations of themselves or defined personas — capturing voice, style, knowledge, and behavior so that the twin can respond on their behalf or serve as an interactive stand-in.

## Non-goals

- **Not a general-purpose chatbot or LLM wrapper.** Twin is not building yet another generic AI assistant; the core value is persona fidelity and persistence, not raw model capability.
- **Not a social media or content-publishing platform.** Twin does not aim to distribute or broadcast persona output to audiences; it is infrastructure for persona definition and interaction, not a consumer social product.
- **Not a real-time voice/video avatar system (at launch).** Lip-sync, deepfake video, or live voice cloning are out of scope unless explicitly added to the roadmap.
- **Not a data-harvesting or surveillance product.** Twin will not aggregate user data for sale or third-party profiling; persona data exists solely to power the user's own twin.

## Success Metrics

**Measurement Framework:** See [`tests/metrics/success_metrics_test.py`](./tests/metrics/success_metrics_test.py) for acceptance test harness. All metrics below are measurable and gated on operator confirmation of thresholds.

1. **Persona Consistency Score**  
   A defined evaluation (e.g., blind A/B test or automated embedding similarity) shows that twin responses match the configured persona's style and knowledge at a measurable threshold.  
   **Target:** ≥ 80% rater agreement or cosine similarity ≥ 0.85 on held-out prompts.  
   **Status:** Awaiting operator confirmation.  
   ✓ *Measured by: `tests/metrics/success_metrics_test.py::PersonaConsistencyEvaluator`*

2. **Time-to-First-Twin**  
   A new user can configure a functional persona and receive their first on-persona response within a defined time window of signup.  
   **Target:** ≤ 10 minutes.  
   **Status:** Awaiting operator confirmation (10-minute target).  
   ✓ *Measured by: `tests/metrics/success_metrics_test.py::OnboardingLatencyMeter`*

3. **Retention / Active Twin Rate**  
   Percentage of created twins queried at least once per week at a specified window post-creation, indicating ongoing utility rather than one-time curiosity.  
   **Target:** At least 60% of created twins.  
   **Window:** 30 days post-creation.  
   **Status:** Awaiting operator confirmation (60% threshold, 30-day window).  
   ✓ *Measured by: `tests/metrics/success_metrics_test.py::RetentionRateTracker`*

4. **Persona Coverage Breadth**  
   Each twin can accurately answer questions across distinct topic domains seeded during configuration, measurable via a standard topic-coverage evaluation suite.  
   **Target:** N distinct topic domains (operator must define N and the eval suite).  
   **Status:** Awaiting operator definition of N and eval suite.  
   ✓ *Measured by: `tests/metrics/success_metrics_test.py::TopicCoverageEvaluator`*

5. **End-to-End Response Latency (p95)**  
   Response time for a twin query in text interactions.  
   **Target:** ≤ 3 seconds.  
   **Scope:** Text interactions at launch.  
   ✓ *Measured by: `tests/metrics/success_metrics_test.py::LatencyMonitor`*

## Constraints

**Verification:** See [`tests/constraints/constraint_verification.py`](./tests/constraints/constraint_verification.py) for automated compliance checks. All constraints listed below are enforced by CI on every merge to main.

### Persona Data Privacy & Isolation

Each user's persona data must be strictly tenant-isolated with:
- Separate vector store namespaces per twin/user
- AES-256 encryption at rest
- Complete verifiable data deletion (GDPR/CCPA readiness from day one)

✓ *Verified by: `tests/constraints/constraint_verification.py::AES256EncryptionValidator`, `tests/constraints/constraint_verification.py::TenantIsolationVerifier`*

### LLM Provider Abstraction

The system must not be hard-coupled to a single LLM provider. All LLM calls go through an internal abstraction layer (`LLMClient` interface). No direct SDK calls scattered across business logic.

✓ *Verified by: `tests/constraints/constraint_verification.py::LLMClientAbstractionVerifier`*

### Persona Consistency as a First-Class Concern

Offline evaluation pipelines must be supported from the start. Every persona configuration change must be testable against a held-out prompt suite before it affects live twin behavior. Evaluation harness must be part of the repo.

✓ *Verified by: `tests/metrics/success_metrics_test.py::PersonaConsistencyEvaluator`*

### Stateless API Layer, Stateful Persona Store

The API/application tier must be horizontally scalable and stateless. All persona state lives in dedicated persistence layers (vector DB + relational DB), never in application memory or local disk.

✓ *Verified by: `tests/constraints/constraint_verification.py::StatelessnessValidator`*

### Text-First, Modality-Agnostic Interface Contract

All persona interaction APIs must be designed around a modality-agnostic message schema from day one (e.g., `{ role, content, content_type, metadata }`). The contract must not bake in text-only assumptions.

✓ *Verified by: `tests/constraints/constraint_verification.py::ModalityAgnosticSchemaChecker`*

### Dependency Hygiene

- No dependency may be added without a corresponding Decision Record entry.
- All third-party packages must have an OSI-approved license.
- Lock files are committed and CI enforces reproducible builds.

✓ *Enforced by: PR template, `CONTRIBUTING.md`, lock file validation*

### Secret Management

Secrets are:
- Never hardcoded
- Never in committed `.env` files
- Never logged
- Always injected via environment variables sourced from a secrets manager (e.g., AWS Secrets Manager, Vault)

✓ *Verified by: `tests/constraints/constraint_verification.py::SecretManagementComplianceScanner`*

### CI Must Stay Green

`main` is always releasable. No PR merges unless:
- All automated tests pass
- Linting/type-checking passes
- No new high/critical CVEs are introduced
- At least one peer agent review is approved

✓ *Enforced by: `.github/workflows/`, branch protection rules*

### Observability from Sprint 0

Structured logging (JSON), distributed tracing (OpenTelemetry), and key metrics (request latency, persona retrieval hit rate, LLM error rate) must be instrumented before any feature is considered done.

✓ *Instrumented by: observability layer (TBD in feature PRs)*

## Risky Areas (Never Auto-Approved)

**Coverage enforcement:** `.github/workflows/risk-area-coverage.yml` automatically blocks any PR that touches risky directories without meeting minimum test-coverage thresholds: 90% for CRITICAL, 85% for HIGH.

### 🔴 CRITICAL

- **`infra/**`** — Cloud infrastructure definitions (IaC). Wrong change = data loss, outage, runaway cost. *Minimum coverage: 90%*
- **`**/migrations/**`** — Database schema migrations are irreversible in production; a bad migration can corrupt all persona data. *Minimum coverage: 90%*
- **`**/auth/**`** — Authentication and authorization logic. Flaw = full account takeover or cross-tenant data leak. *Minimum coverage: 90%*
- **`.github/workflows/**`** — CI/CD pipeline config. Compromise here = supply chain attack vector. *Manual review required*
- **`**/secrets/**`** — Any secrets configuration, rotation scripts, or vault policy files. *Manual review required*
- **`**/billing/**`** — Billing integration and metering logic. Flaw = revenue loss or customer overcharge. *Minimum coverage: 90%*

### 🟠 HIGH

- **`**/persona/store/**`** — Core persona persistence layer — bugs here corrupt the primary product asset. *Minimum coverage: 85%*
- **`**/persona/eval/**`** — Evaluation harness — changes here can silently invalidate our consistency metrics. *Minimum coverage: 85%*
- **`**/llm/client/**`** — LLM abstraction layer — changes affect every twin interaction system-wide. *Minimum coverage: 85%*
- **`**/api/routes/**`** — Public API surface — breaking changes affect all integrators and clients. *Minimum coverage: 85%*
- **`docker-compose*.yml`, `Dockerfile*`** — Container definitions affect reproducibility and production parity. *Manual review required*
- **`**/config/production*`** — Production configuration files — wrong value = silent misbehavior at scale. *Minimum coverage: 85%*

## Assumptions (Operator Confirmation Required)

**⚠️ See [`ASSUMPTIONS_GATE.md`](./ASSUMPTIONS_GATE.md) for operator sign-off checklist and enforcement.** Code that depends on unconfirmed assumptions is blocked by PR merge gates until assumptions are explicitly confirmed by the operator.

| Item | Assumption | Status | Operator Confirmation Required |
|------|-----------|--------|--------------------------------|
| 1 | Interaction modality is text-first at launch | Pending | Yes — blocks text-only API design |
| 2 | Persona data source is user-provided input (writing samples, Q&A, documents) | Pending | Yes — blocks data ingestion pipeline |
| 3 | Target user is individual professionals or creators | Pending | Yes — affects UX/onboarding scope |
| 4 | Hosting/deployment is Cloud SaaS | Pending | Yes — blocks infra IaC decision |
| 5 | Persona consistency score threshold is ≥ 80% rater agreement or cosine similarity ≥ 0.85 | Pending | Yes — blocks eval suite implementation |
| 6 | Time-to-first-twin target is ≤ 10 minutes | Pending | Yes — blocks onboarding flow design |
| 7 | Active twin retention threshold is 60% at 30 days | Pending | Yes — blocks analytics/retention logic |
| 8 | Persona coverage breadth metric uses 'N distinct topic domains' | Pending | Yes — operator must define N and eval suite |

**Merge-blocking check:** PRs that add code depending on unconfirmed assumptions are automatically blocked; see `.github/workflows/assumptions-gate.yml`.

---

**Charter Status:** ✓ Drafted — pending operator assumption confirmations (see [ASSUMPTIONS_GATE.md](./ASSUMPTIONS_GATE.md))  
**Effective Date:** [Operator confirmation required]  
**Last Updated:** 2026-01-01  
**Maintained By:** Twin Engineering Team
