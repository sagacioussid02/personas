"""Constraint Verification Matrix

Automated compliance checks for the nine constraints defined in CHARTER.md.
Each validator is an abstract base for implementation in feature-specific PRs.

Constraints verified:
1. Persona Data Privacy & Isolation (AES-256, tenant isolation)
2. LLM Provider Abstraction (LLMClient interface)
3. Persona Consistency as First-Class Concern (eval harness)
4. Stateless API Layer (no in-memory state)
5. Text-First, Modality-Agnostic Interface (message schema)
6. Dependency Hygiene (OSI licenses, lock files)
7. Secret Management (env-based, never logged)
8. CI Must Stay Green (automated gates)
9. Observability from Sprint 0 (structured logging, tracing, metrics)
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple


@dataclass
class EncryptionAuditResult:
    """Result of AES-256 encryption audit."""
    compliant: bool
    encrypted_fields: List[str]  # Fields found to be encrypted
    unencrypted_fields: List[str]  # Fields that should be encrypted but aren't
    algorithm: str  # "AES-256" if compliant
    timestamp: datetime


class AES256EncryptionValidator(ABC):
    """Verifies that persona data at rest is encrypted with AES-256.
    
    Constraint: Persona Data Privacy & Isolation
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def audit_database_encryption(self, database_id: str) -> EncryptionAuditResult:
        """Audit database to ensure persona data is AES-256 encrypted at rest.
        
        Args:
            database_id: Database/table identifier
        
        Returns:
            EncryptionAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def audit_s3_encryption(self, bucket_name: str) -> EncryptionAuditResult:
        """Audit S3 bucket to ensure persona artifacts are AES-256 encrypted.
        
        Args:
            bucket_name: S3 bucket identifier
        
        Returns:
            EncryptionAuditResult with compliance status
        """
        pass


@dataclass
class TenantIsolationAuditResult:
    """Result of tenant isolation audit."""
    compliant: bool
    twin_per_namespace: bool  # True if each twin has its own namespace
    cross_tenant_readable: List[str]  # Paths readable across tenant boundaries (should be empty)
    missing_isolation: List[str]  # Isolation mechanisms not found
    timestamp: datetime


class TenantIsolationVerifier(ABC):
    """Verifies tenant isolation of persona data (separate namespaces, no leakage).
    
    Constraint: Persona Data Privacy & Isolation
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def verify_vector_store_isolation(self) -> TenantIsolationAuditResult:
        """Verify that vector store namespaces are strictly per-twin/user.
        
        Returns:
            TenantIsolationAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def verify_s3_prefix_isolation(self) -> TenantIsolationAuditResult:
        """Verify S3 storage uses tenant-specific prefixes with appropriate ACLs.
        
        Returns:
            TenantIsolationAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def test_cross_tenant_access(self, user1_id: str, user2_id: str) -> bool:
        """Attempt to access user1's persona as user2. Must fail.
        
        Args:
            user1_id: First user
            user2_id: Second user (attacker scenario)
        
        Returns:
            True if isolation holds (access denied), False if breach found
        """
        pass


@dataclass
class LLMAbstractionAuditResult:
    """Result of LLM provider abstraction audit."""
    compliant: bool
    llm_client_found: bool  # True if LLMClient interface exists
    direct_sdk_calls: List[str]  # List of files with direct SDK usage (should be empty)
    abstraction_violations: List[str]  # Code paths that bypass abstraction
    timestamp: datetime


class LLMClientAbstractionVerifier(ABC):
    """Verifies that all LLM calls go through internal abstraction (LLMClient).
    
    Constraint: LLM Provider Abstraction
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def verify_llm_client_interface_exists(self) -> bool:
        """Check if LLMClient interface is defined.
        
        Returns:
            True if LLMClient interface found in codebase
        """
        pass
    
    @abstractmethod
    def scan_for_direct_sdk_calls(self) -> LLMAbstractionAuditResult:
        """Scan codebase for direct LLM SDK imports (e.g., boto3 bedrock calls).
        
        Returns:
            LLMAbstractionAuditResult with list of violations
        """
        pass


@dataclass
class SecretManagementAuditResult:
    """Result of secret management compliance scan."""
    compliant: bool
    hardcoded_secrets_found: List[str]  # List of files with hardcoded secrets (should be empty)
    env_var_references: List[str]  # List of files using env vars for secrets (expected)
    unlogged_secrets: bool  # True if secrets are not logged
    secrets_manager_used: bool  # True if AWS Secrets Manager or Vault is used
    timestamp: datetime


class SecretManagementComplianceScanner(ABC):
    """Verifies secrets are never hardcoded, logged, or in .env files.
    
    Constraint: Secret Management
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def scan_for_hardcoded_secrets(self) -> SecretManagementAuditResult:
        """Scan codebase for hardcoded secrets (API keys, passwords, tokens).
        
        Returns:
            SecretManagementAuditResult with list of violations
        """
        pass
    
    @abstractmethod
    def verify_env_var_injection(self) -> bool:
        """Verify that all secrets are injected via environment variables.
        
        Returns:
            True if only env vars are used for secrets
        """
        pass
    
    @abstractmethod
    def verify_secrets_manager_integration(self) -> bool:
        """Verify integration with AWS Secrets Manager or Vault.
        
        Returns:
            True if secrets manager is configured and used
        """
        pass
    
    @abstractmethod
    def verify_no_secret_logging(self) -> bool:
        """Verify that secrets are not logged even in debug mode.
        
        Returns:
            True if no secrets found in log output
        """
        pass


@dataclass
class StatelessnessAuditResult:
    """Result of statelessness audit."""
    compliant: bool
    stateless_routes: List[str]  # Routes confirmed to be stateless
    stateful_violations: List[str]  # Routes with in-memory or local disk state
    global_state_found: bool  # True if module-level state detected
    timestamp: datetime


class StatelessnessValidator(ABC):
    """Verifies API layer is stateless (no in-memory or local disk state).
    
    Constraint: Stateless API Layer, Stateful Persona Store
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def scan_for_global_state(self) -> StatelessnessAuditResult:
        """Scan codebase for module-level or class-level state variables.
        
        Returns:
            StatelessnessAuditResult with list of violations
        """
        pass
    
    @abstractmethod
    def verify_persistence_layer_usage(self) -> bool:
        """Verify that all state is stored in DB/cache, not application memory.
        
        Returns:
            True if only persistence layers are used for state
        """
        pass
    
    @abstractmethod
    def verify_horizontal_scalability(self) -> bool:
        """Test that multiple instances can run simultaneously without conflicts.
        
        Returns:
            True if horizontal scaling is possible
        """
        pass


@dataclass
class MessageSchemaAuditResult:
    """Result of message schema audit."""
    compliant: bool
    has_modality_agnostic_schema: bool  # True if content_type field exists
    text_only_assumptions: List[str]  # List of files assuming text-only
    schema_version: str  # Version of message schema
    timestamp: datetime


class ModalityAgnosticSchemaChecker(ABC):
    """Verifies API message schema is modality-agnostic (supports text, voice, video).
    
    Constraint: Text-First, Modality-Agnostic Interface Contract
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def verify_message_schema(self) -> MessageSchemaAuditResult:
        """Verify message schema includes modality-agnostic fields.
        
        Expected schema fields:
        - role: "user" | "assistant"
        - content: string (actual message)
        - content_type: "text" | "audio" | "video" | ...
        - metadata: dict (optional)
        
        Returns:
            MessageSchemaAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def scan_for_text_only_assumptions(self) -> MessageSchemaAuditResult:
        """Scan codebase for text-only assumptions (e.g., len(msg) checks).
        
        Returns:
            MessageSchemaAuditResult with list of violations
        """
        pass


@dataclass
class DependencyAuditResult:
    """Result of dependency hygiene audit."""
    compliant: bool
    all_licenses_osi: bool  # True if all licenses are OSI-approved
    non_osi_licenses: List[Tuple[str, str]]  # List of (package, license) violating OSI
    lock_files_committed: List[bool]  # True for each lock file committed
    missing_decision_records: List[str]  # Dependencies added without Decision Records
    timestamp: datetime


class DependencyHygieneValidator(ABC):
    """Verifies all dependencies have OSI licenses, lock files committed, Decision Records.
    
    Constraint: Dependency Hygiene
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def verify_osi_licenses(self) -> DependencyAuditResult:
        """Verify all dependencies have OSI-approved licenses.
        
        Returns:
            DependencyAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def verify_lock_files_committed(self) -> DependencyAuditResult:
        """Verify package-lock.json, requirements.lock, uv.lock are committed.
        
        Returns:
            DependencyAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def verify_decision_records_for_new_deps(self) -> DependencyAuditResult:
        """Verify new dependencies are covered by Decision Records.
        
        Returns:
            DependencyAuditResult with list of undocumented deps
        """
        pass


@dataclass
class ObservabilityAuditResult:
    """Result of observability audit."""
    compliant: bool
    has_structured_logging: bool  # True if JSON logging is used
    has_distributed_tracing: bool  # True if OpenTelemetry or similar is configured
    has_key_metrics: bool  # True if request latency, hit rate, error rate are tracked
    missing_instrumentation: List[str]  # List of modules/routes lacking observability
    timestamp: datetime


class ObservabilityValidator(ABC):
    """Verifies observability is instrumented from Sprint 0.
    
    Constraint: Observability from Sprint 0
    Status: Awaiting implementation
    """
    
    @abstractmethod
    def verify_structured_logging(self) -> ObservabilityAuditResult:
        """Verify all logs are JSON-structured (not plain text).
        
        Returns:
            ObservabilityAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def verify_distributed_tracing(self) -> ObservabilityAuditResult:
        """Verify OpenTelemetry or equivalent is configured and used.
        
        Returns:
            ObservabilityAuditResult with compliance status
        """
        pass
    
    @abstractmethod
    def verify_key_metrics(self) -> ObservabilityAuditResult:
        """Verify key metrics are instrumented:
        - Request latency (histogram)
        - Persona retrieval hit rate (gauge)
        - LLM error rate (counter)
        
        Returns:
            ObservabilityAuditResult with compliance status
        """
        pass
