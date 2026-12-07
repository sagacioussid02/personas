"""Success Metrics Acceptance Test Harness

This module provides frameworks to measure the five success metrics defined in CHARTER.md:
1. Persona consistency score (≥80% rater agreement or cosine similarity ≥0.85)
2. Time-to-first-twin (≤10 minutes)
3. Retention rate (60% at 30 days)
4. Topic coverage breadth (N distinct domains)
5. Response latency p95 (≤3 seconds)

Each evaluator is a scaffold for acceptance test implementation. Actual implementations
will be added in feature-specific PRs once the corresponding assumptions are confirmed.
"""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional


@dataclass
class ConsistencyResult:
    """Result of persona consistency evaluation."""
    rater_agreement: float  # 0.0 to 1.0
    embedding_similarity: float  # 0.0 to 1.0
    passed: bool  # True if either metric meets threshold
    timestamp: datetime


class PersonaConsistencyEvaluator(ABC):
    """Evaluates whether twin responses match the configured persona's style and knowledge.
    
    Success Metric: Persona consistency score ≥80% rater agreement OR cosine similarity ≥0.85
    Status: Awaiting operator confirmation of thresholds
    """
    
    def __init__(self, rater_agreement_threshold: float = 0.80, 
                 embedding_similarity_threshold: float = 0.85):
        self.rater_agreement_threshold = rater_agreement_threshold
        self.embedding_similarity_threshold = embedding_similarity_threshold
    
    @abstractmethod
    def evaluate_blind_rater_agreement(self, persona_id: str, 
                                      prompt: str, 
                                      twin_response: str,
                                      reference_responses: List[str]) -> float:
        """Measure how often human raters agree a response matches the persona.
        
        Args:
            persona_id: The twin/persona being evaluated
            prompt: The input prompt given to the twin
            twin_response: The response from the twin
            reference_responses: Reference responses from the persona creator or experts
        
        Returns:
            Agreement ratio (0.0 to 1.0)
        """
        pass
    
    @abstractmethod
    def evaluate_embedding_similarity(self, persona_id: str,
                                     twin_response: str,
                                     reference_responses: List[str]) -> float:
        """Measure semantic similarity between twin response and reference.
        
        Uses embedding cosine similarity. Requires embedding model (e.g., OpenAI Ada,
        Bedrock Titan).
        
        Args:
            persona_id: The twin/persona being evaluated
            twin_response: The response from the twin
            reference_responses: Reference responses to compare against
        
        Returns:
            Maximum cosine similarity to any reference (0.0 to 1.0)
        """
        pass
    
    def evaluate(self, persona_id: str, prompt: str, 
                twin_response: str, reference_responses: List[str]) -> ConsistencyResult:
        """Run full consistency evaluation.
        
        Args:
            persona_id: The twin/persona
            prompt: Input prompt
            twin_response: Twin's response
            reference_responses: Reference responses
        
        Returns:
            ConsistencyResult with both rater agreement and embedding similarity
        """
        rater_agreement = self.evaluate_blind_rater_agreement(
            persona_id, prompt, twin_response, reference_responses
        )
        embedding_similarity = self.evaluate_embedding_similarity(
            persona_id, twin_response, reference_responses
        )
        
        passed = (
            rater_agreement >= self.rater_agreement_threshold or
            embedding_similarity >= self.embedding_similarity_threshold
        )
        
        return ConsistencyResult(
            rater_agreement=rater_agreement,
            embedding_similarity=embedding_similarity,
            passed=passed,
            timestamp=datetime.utcnow()
        )


@dataclass
class OnboardingMetrics:
    """Metrics for time-to-first-twin measurement."""
    signup_time: datetime
    setup_complete_time: datetime
    first_response_time: datetime
    total_duration_seconds: float
    passed: bool  # True if total_duration <= 600 seconds (10 minutes)


class OnboardingLatencyMeter(ABC):
    """Measures how long it takes a new user to get their first on-persona response.
    
    Success Metric: Time-to-first-twin ≤10 minutes
    Status: Awaiting operator confirmation of target
    """
    
    def __init__(self, target_seconds: int = 600):
        """Initialize with target time.
        
        Args:
            target_seconds: Maximum allowed time (default 600 = 10 minutes)
        """
        self.target_seconds = target_seconds
    
    @abstractmethod
    def measure_signup_to_first_response(self, user_id: str) -> OnboardingMetrics:
        """Measure end-to-end onboarding latency.
        
        Args:
            user_id: User undergoing onboarding
        
        Returns:
            OnboardingMetrics with timestamps and pass/fail
        """
        pass


@dataclass
class RetentionMetrics:
    """Metrics for active twin retention measurement."""
    twin_id: str
    created_at: datetime
    evaluation_date: datetime
    days_since_creation: int
    queries_last_7_days: int
    queried_at_least_once_per_week: bool
    twin_active: bool  # True if meets retention criteria


class RetentionRateTracker(ABC):
    """Tracks what percentage of created twins remain active over time.
    
    Success Metric: 60% of created twins queried at least once per week at 30 days
    Status: Awaiting operator confirmation of threshold and window
    """
    
    def __init__(self, retention_target: float = 0.60, 
                evaluation_days: int = 30,
                query_frequency_days: int = 7):
        """Initialize with retention criteria.
        
        Args:
            retention_target: Target retention rate (default 60%)
            evaluation_days: Days post-creation to measure (default 30)
            query_frequency_days: Frequency of queries required (default 7 = weekly)
        """
        self.retention_target = retention_target
        self.evaluation_days = evaluation_days
        self.query_frequency_days = query_frequency_days
    
    @abstractmethod
    def measure_retention_cohort(self, cohort_start_date: datetime) -> float:
        """Measure retention rate for a cohort of twins created on a given date.
        
        Args:
            cohort_start_date: Date the twins were created
        
        Returns:
            Retention rate (0.0 to 1.0) for the cohort at evaluation_days
        """
        pass
    
    @abstractmethod
    def track_twin_activity(self, twin_id: str, evaluation_date: datetime) -> RetentionMetrics:
        """Check if a specific twin meets retention criteria at a given date.
        
        Args:
            twin_id: The twin to check
            evaluation_date: Date to evaluate at (typically creation_date + 30 days)
        
        Returns:
            RetentionMetrics with activity status
        """
        pass


@dataclass
class TopicCoverageResult:
    """Result of topic coverage evaluation."""
    twin_id: str
    topics_attempted: List[str]
    topics_succeeded: List[str]
    coverage_score: float  # (succeeded / attempted) * 100
    min_domains_required: int
    domains_met: bool  # True if coverage_score >= min_domains_required
    timestamp: datetime


class TopicCoverageEvaluator(ABC):
    """Evaluates breadth of topics a twin can answer about.
    
    Success Metric: Twin can answer across N distinct topic domains
    Status: Awaiting operator definition of N and eval suite
    """
    
    def __init__(self, min_domains: Optional[int] = None):
        """Initialize with minimum domain requirement.
        
        Args:
            min_domains: Minimum number of topic domains required (operator must set)
        """
        self.min_domains = min_domains or 5  # Placeholder; operator will set
    
    @abstractmethod
    def build_topic_eval_suite(self) -> Dict[str, List[str]]:
        """Build or load the topic evaluation suite.
        
        Returns:
            Dict mapping topic domain names to lists of test prompts
            Example: {
                "leadership": ["How do you handle conflict?", ...],
                "finance": ["What is your investment philosophy?", ...],
                ...
            }
        """
        pass
    
    @abstractmethod
    def evaluate_topic_coverage(self, twin_id: str, eval_suite: Dict[str, List[str]]) -> TopicCoverageResult:
        """Evaluate how many topic domains the twin handles well.
        
        Args:
            twin_id: The twin to evaluate
            eval_suite: Topic evaluation suite
        
        Returns:
            TopicCoverageResult with pass/fail
        """
        pass


@dataclass
class LatencyMetrics:
    """Latency measurement results."""
    query_id: str
    total_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    met_target: bool  # True if p95 <= 3000 ms
    timestamp: datetime


class LatencyMonitor(ABC):
    """Monitors end-to-end response latency for twin queries.
    
    Success Metric: p95 latency ≤3 seconds
    Status: Measurement framework ready
    """
    
    def __init__(self, p95_target_ms: float = 3000.0):
        """Initialize with latency target.
        
        Args:
            p95_target_ms: Target p95 latency in milliseconds (default 3000 = 3s)
        """
        self.p95_target_ms = p95_target_ms
    
    @abstractmethod
    def measure_query_latency(self, twin_id: str, prompt: str) -> float:
        """Measure latency of a single query end-to-end.
        
        Args:
            twin_id: The twin being queried
            prompt: The user prompt
        
        Returns:
            Latency in milliseconds
        """
        pass
    
    @abstractmethod
    def calculate_percentiles(self, latencies: List[float]) -> LatencyMetrics:
        """Calculate latency percentiles from a sample.
        
        Args:
            latencies: List of latency measurements in milliseconds
        
        Returns:
            LatencyMetrics with p50, p95, p99 and pass/fail
        """
        pass
