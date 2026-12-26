import os
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
import boto3
from botocore.exceptions import ClientError


class BedrockQuotaManager:
    """
    Manages per-user Bedrock quota using DynamoDB as a persistent, shared store.
    Quota window is 24 hours (default); entries expire via TTL.

    Security: User IDs are validated and sanitized to prevent injection attacks.
    All public methods enforce strict input validation and fail-closed error handling.
    """

    # Allowed characters in user_id: alphanumeric, hyphen, underscore, dot
    # Prevents DynamoDB key injection and other attacks
    USER_ID_PATTERN = re.compile(r'^[a-zA-Z0-9._-]+$')
    MAX_USER_ID_LENGTH = 256

    def __init__(
        self,
        table_name: str = "bedrock-quota",
        quota_limit: int = 100,
        window_hours: int = 24,
        region: Optional[str] = None,
    ):
        """
        Initialize the quota manager.

        Args:
            table_name: DynamoDB table name for quota records
            quota_limit: Maximum requests per user per window
            window_hours: Quota window duration in hours
            region: AWS region (defaults to env or us-east-1)

        Raises:
            ValueError: If configuration is invalid
        """
        if quota_limit <= 0:
            raise ValueError("quota_limit must be positive")
        if window_hours <= 0:
            raise ValueError("window_hours must be positive")
        if not table_name or not isinstance(table_name, str):
            raise ValueError("table_name must be a non-empty string")

        self.table_name = table_name
        self.quota_limit = quota_limit
        self.window_hours = window_hours

        # Support local DynamoDB for testing
        dynamodb_endpoint = os.getenv("DYNAMODB_ENDPOINT_URL")
        if dynamodb_endpoint:
            self.dynamodb = boto3.resource(
                "dynamodb", endpoint_url=dynamodb_endpoint, region_name=region or "us-east-1"
            )
        else:
            self.dynamodb = boto3.resource("dynamodb", region_name=region)

        self.table = self.dynamodb.Table(table_name)

    def _validate_user_id(self, user_id: str) -> None:
        """
        Validate and sanitize user_id to prevent injection attacks.

        Args:
            user_id: The user ID to validate

        Raises:
            ValueError: If user_id is invalid
        """
        if not user_id or not isinstance(user_id, str):
            raise ValueError("user_id must be a non-empty string")
        if len(user_id) > self.MAX_USER_ID_LENGTH:
            raise ValueError(f"user_id exceeds maximum length of {self.MAX_USER_ID_LENGTH}")
        if not self.USER_ID_PATTERN.match(user_id):
            raise ValueError(
                "user_id contains invalid characters. "
                "Allowed: alphanumeric, hyphen, underscore, dot"
            )

    def _get_windows_elapsed(self) -> int:
        """
        Calculate number of windows elapsed since epoch.
        Window resets every `window_hours` hours from epoch.
        """
        now = datetime.now(timezone.utc)
        epoch = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        elapsed = now - epoch
        return int(elapsed.total_seconds() / (self.window_hours * 3600))

    def _get_window_key(self, user_id: str) -> str:
        """
        Generate a window-based partition key for the user.
        Window resets every `window_hours` hours from epoch.

        Args:
            user_id: The validated user ID

        Returns:
            A unique key combining user_id and current window
        """
        windows_elapsed = self._get_windows_elapsed()
        return f"{user_id}#{windows_elapsed}"

    def _get_ttl_timestamp(self) -> int:
        """
        Return Unix timestamp for DynamoDB TTL (window expiry + 1 hour buffer).
        """
        expiry = datetime.now(timezone.utc) + timedelta(hours=self.window_hours + 1)
        return int(expiry.timestamp())

    def check_and_increment(self, user_id: str) -> dict:
        """
        Atomically check quota and increment if below limit.
        Uses a ConditionExpression to ensure the increment only succeeds
        if the user is still below their quota limit.

        Args:
            user_id: The user ID to check quota for

        Returns:
            {
                "allowed": bool,
                "current_count": int,
                "limit": int,
                "reset_at": ISO8601 timestamp
            }

        Raises:
            ValueError: If user_id is invalid
        """
        # Validate user_id before any DynamoDB operation
        self._validate_user_id(user_id)

        window_key = self._get_window_key(user_id)
        ttl_timestamp = self._get_ttl_timestamp()

        # Calculate when the current window expires
        windows_elapsed = self._get_windows_elapsed()
        epoch = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        next_window_start = epoch + timedelta(hours=(windows_elapsed + 1) * self.window_hours)
        reset_at = next_window_start.isoformat()

        try:
            # Atomic update: increment count ONLY if below limit.
            # ConditionExpression ensures write fails if count >= quota_limit.
            response = self.table.update_item(
                Key={"pk": window_key},
                UpdateExpression="ADD #count :inc SET #ttl = :ttl",
                ConditionExpression="attribute_not_exists(#count) OR #count < :limit",
                ExpressionAttributeNames={"#count": "count", "#ttl": "ttl"},
                ExpressionAttributeValues={
                    ":inc": 1,
                    ":ttl": ttl_timestamp,
                    ":limit": self.quota_limit,
                },
                ReturnValues="ALL_NEW",
            )

            new_count = response["Attributes"].get("count", 1)
            return {
                "allowed": True,
                "current_count": new_count,
                "limit": self.quota_limit,
                "reset_at": reset_at,
            }
        except ClientError as e:
            # ConditionalCheckFailedException means user is at or over limit
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                # Read current count to include in response
                try:
                    get_response = self.table.get_item(Key={"pk": window_key})
                    current_count = get_response.get("Item", {}).get("count", self.quota_limit)
                except ClientError:
                    current_count = self.quota_limit
                return {
                    "allowed": False,
                    "current_count": current_count,
                    "limit": self.quota_limit,
                    "reset_at": reset_at,
                }
            # Other errors (table not found, permissions, throttling, network) → fail closed
            # Log the error for investigation
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Quota check error for user {user_id}: {e}")
            return {
                "allowed": False,
                "current_count": self.quota_limit,
                "limit": self.quota_limit,
                "reset_at": reset_at,
            }

    def get_quota_state(self, user_id: str) -> dict:
        """
        Retrieve current quota state for a user without incrementing.

        Args:
            user_id: The user ID to retrieve quota state for

        Returns:
            {
                "current_count": int,
                "limit": int,
                "reset_at": ISO8601 timestamp
            }

        Raises:
            ValueError: If user_id is invalid
        """
        # Validate user_id before any DynamoDB operation
        self._validate_user_id(user_id)

        window_key = self._get_window_key(user_id)

        try:
            response = self.table.get_item(Key={"pk": window_key})
            current_count = response.get("Item", {}).get("count", 0)
        except ClientError:
            current_count = 0

        # Calculate reset time
        windows_elapsed = self._get_windows_elapsed()
        epoch = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        next_window_start = epoch + timedelta(hours=(windows_elapsed + 1) * self.window_hours)
        reset_at = next_window_start.isoformat()

        return {
            "current_count": current_count,
            "limit": self.quota_limit,
            "reset_at": reset_at,
        }
