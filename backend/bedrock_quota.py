import os
import json
from datetime import datetime, timedelta, timezone
from typing import Optional
import boto3
from botocore.exceptions import ClientError


class BedrockQuotaManager:
    """
    Manages per-user Bedrock quota using DynamoDB as a persistent, shared store.
    Quota window is 24 hours (default); entries expire via TTL.
    """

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
        """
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

    def _get_window_key(self, user_id: str) -> str:
        """
        Generate a window-based partition key for the user.
        Window resets every `window_hours` hours from epoch.
        """
        now = datetime.now(timezone.utc)
        epoch = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        elapsed = now - epoch
        windows_elapsed = int(elapsed.total_seconds() / (self.window_hours * 3600))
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

        Returns:
            {
                "allowed": bool,
                "current_count": int,
                "limit": int,
                "reset_at": ISO8601 timestamp
            }
        """
        window_key = self._get_window_key(user_id)
        ttl_timestamp = self._get_ttl_timestamp()

        # Calculate when the current window expires
        now = datetime.now(timezone.utc)
        epoch = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        elapsed = now - epoch
        windows_elapsed = int(elapsed.total_seconds() / (self.window_hours * 3600))
        next_window_start = epoch + timedelta(hours=(windows_elapsed + 1) * self.window_hours)
        reset_at = next_window_start.isoformat()

        try:
            # Atomic update: increment count if below limit
            response = self.table.update_item(
                Key={"pk": window_key},
                UpdateExpression="ADD #count :inc SET #ttl = :ttl",
                ExpressionAttributeNames={"#count": "count", "#ttl": "ttl"},
                ExpressionAttributeValues={
                    ":inc": 1,
                    ":ttl": ttl_timestamp,
                },
                ReturnValues="ALL_NEW",
            )

            new_count = response["Attributes"].get("count", 1)
            allowed = new_count <= self.quota_limit

            return {
                "allowed": allowed,
                "current_count": new_count,
                "limit": self.quota_limit,
                "reset_at": reset_at,
            }
        except ClientError as e:
            # If table does not exist or other error, fail open (allow request)
            # and log for investigation
            print(f"Warning: quota check failed: {e}")
            return {
                "allowed": True,
                "current_count": 0,
                "limit": self.quota_limit,
                "reset_at": reset_at,
            }

    def get_quota_state(self, user_id: str) -> dict:
        """
        Retrieve current quota state for a user without incrementing.

        Returns:
            {
                "current_count": int,
                "limit": int,
                "reset_at": ISO8601 timestamp
            }
        """
        window_key = self._get_window_key(user_id)

        try:
            response = self.table.get_item(Key={"pk": window_key})
            current_count = response.get("Item", {}).get("count", 0)
        except ClientError:
            current_count = 0

        # Calculate reset time
        now = datetime.now(timezone.utc)
        epoch = datetime(2000, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        elapsed = now - epoch
        windows_elapsed = int(elapsed.total_seconds() / (self.window_hours * 3600))
        next_window_start = epoch + timedelta(hours=(windows_elapsed + 1) * self.window_hours)
        reset_at = next_window_start.isoformat()

        return {
            "current_count": current_count,
            "limit": self.quota_limit,
            "reset_at": reset_at,
        }
