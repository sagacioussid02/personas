"""Unit tests for BedrockQuotaManager."""

import pytest
from datetime import datetime, timedelta, timezone
from threading import Thread
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch, MagicMock
from botocore.exceptions import ClientError
from moto import mock_dynamodb
import boto3

from bedrock_quota import BedrockQuotaManager


@mock_dynamodb
def test_check_and_increment_allows_up_to_limit():
    """Test that quota allows requests up to and including the limit."""
    # Create table
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=5)

    # First 5 requests should be allowed
    for i in range(5):
        result = manager.check_and_increment("user123")
        assert result["allowed"] is True
        assert result["current_count"] == i + 1
        assert result["limit"] == 5


@mock_dynamodb
def test_check_and_increment_blocks_over_limit():
    """Test that quota blocks requests over the limit without writing."""
    # Create table
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=3)

    # Increment up to limit
    for i in range(3):
        result = manager.check_and_increment("user456")
        assert result["allowed"] is True

    # Next request should be blocked
    result = manager.check_and_increment("user456")
    assert result["allowed"] is False
    assert result["current_count"] == 3  # Should not increment past limit
    assert result["limit"] == 3


@mock_dynamodb
def test_concurrent_increments():
    """Test that concurrent requests cannot exceed quota due to atomic ConditionExpression."""
    # Create table
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=5)
    allowed_count = 0
    lock = __import__("threading").Lock()

    def increment():
        nonlocal allowed_count
        result = manager.check_and_increment("user789")
        if result["allowed"]:
            with lock:
                allowed_count += 1

    # Simulate 10 concurrent requests
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(increment) for _ in range(10)]
        for future in futures:
            future.result()

    # Only 5 should be allowed; the rest should be rejected by ConditionExpression
    assert allowed_count == 5


@mock_dynamodb
def test_window_rollover():
    """Test that quota window resets at the correct time."""
    # Create table
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    # Manager with 1-hour window
    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=2, window_hours=1)

    # Use up quota in current window
    result1 = manager.check_and_increment("user_window")
    result2 = manager.check_and_increment("user_window")
    result3 = manager.check_and_increment("user_window")
    assert result1["allowed"] is True
    assert result2["allowed"] is True
    assert result3["allowed"] is False  # Over limit

    reset_time_1 = result3["reset_at"]

    # Simulate time passing: 1 hour forward
    with patch("bedrock_quota.datetime") as mock_datetime:
        future_time = datetime.now(timezone.utc) + timedelta(hours=1, seconds=1)
        mock_datetime.now.return_value = future_time
        mock_datetime.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

        # Create new manager to get updated window calculation
        manager2 = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=2, window_hours=1)
        with patch("bedrock_quota.datetime") as mock_dt2:
            mock_dt2.now.return_value = future_time
            mock_dt2.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)
            # In a new window, quota should reset (but DynamoDB table still has old entry)
            # Window keys are different now, so it's a fresh quota window
            result_new = manager2.check_and_increment("user_window")
            assert result_new["allowed"] is True  # Fresh window


@mock_dynamodb
def test_ttl_set_correctly():
    """Test that TTL is set for automatic record expiry."""
    # Create table with TTL
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=10, window_hours=24)
    result = manager.check_and_increment("user_ttl")
    assert result["allowed"] is True

    # Retrieve the item to verify TTL was set
    window_key = manager._get_window_key("user_ttl")
    response = table.get_item(Key={"pk": window_key})
    item = response["Item"]
    assert "ttl" in item
    assert isinstance(item["ttl"], (int, float))
    # TTL should be roughly 25 hours in the future (24-hour window + 1-hour buffer)
    now_ts = int(datetime.now(timezone.utc).timestamp())
    expected_ttl = now_ts + (25 * 3600)
    # Allow 5-minute tolerance
    assert abs(item["ttl"] - expected_ttl) < 300


@mock_dynamodb
def test_get_quota_state():
    """Test retrieving quota state without incrementing."""
    # Create table
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=100)

    # Increment a couple times
    manager.check_and_increment("user_state")
    manager.check_and_increment("user_state")

    # Get state without incrementing
    state1 = manager.get_quota_state("user_state")
    assert state1["current_count"] == 2
    assert state1["limit"] == 100
    assert "reset_at" in state1

    # State should not change on second call
    state2 = manager.get_quota_state("user_state")
    assert state2["current_count"] == 2

    # But check_and_increment should still work
    result = manager.check_and_increment("user_state")
    assert result["current_count"] == 3


@mock_dynamodb
def test_error_handling_condition_failed():
    """Test that ConditionalCheckFailedException is handled as 'over-limit'."""
    # Create table
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=1)

    # First increment succeeds
    result1 = manager.check_and_increment("user_error1")
    assert result1["allowed"] is True

    # Second should fail due to condition
    result2 = manager.check_and_increment("user_error1")
    assert result2["allowed"] is False
    assert result2["current_count"] == 1  # Over limit


@mock_dynamodb
def test_error_handling_other_errors():
    """Test that other ClientErrors result in fail-closed (allowed=False)."""
    # Create table
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=100)

    # Mock a table access error (e.g., throttling, permissions)
    with patch.object(manager.table, "update_item") as mock_update:
        error_response = {"Error": {"Code": "ThrottlingException"}}
        mock_update.side_effect = ClientError(error_response, "UpdateItem")

        result = manager.check_and_increment("user_error2")
        # Should fail closed (allow=False) on unknown errors
        assert result["allowed"] is False
        assert result["limit"] == 100


@mock_dynamodb
def test_invalid_user_id_empty():
    """Test that empty user_id is rejected."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=5)

    # Empty string should raise ValueError
    with pytest.raises(ValueError, match="non-empty string"):
        manager.check_and_increment("")

    # None should raise ValueError
    with pytest.raises(ValueError, match="non-empty string"):
        manager.check_and_increment(None)


@mock_dynamodb
def test_invalid_user_id_too_long():
    """Test that oversized user_id is rejected."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=5)

    # User ID exceeding max length should raise ValueError
    long_user_id = "a" * 257
    with pytest.raises(ValueError, match="exceeds maximum length"):
        manager.check_and_increment(long_user_id)


@mock_dynamodb
def test_invalid_user_id_invalid_chars():
    """Test that user_id with invalid characters is rejected."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=5)

    # Test various invalid characters
    invalid_ids = [
        "user@example.com",  # @ not allowed
        "user/id",  # / not allowed
        "user id",  # space not allowed
        "user#1",  # # not allowed
        "user$name",  # $ not allowed
        "user`id",  # backtick not allowed
    ]

    for invalid_id in invalid_ids:
        with pytest.raises(ValueError, match="invalid characters"):
            manager.check_and_increment(invalid_id)


@mock_dynamodb
def test_valid_user_id_formats():
    """Test that valid user_id formats are accepted."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=5)

    # Valid user IDs should be accepted
    valid_ids = [
        "user123",  # alphanumeric
        "user-id",  # with hyphen
        "user_id",  # with underscore
        "user.id",  # with dot
        "USER123",  # uppercase
        "a",  # single character
        "user-123_test.name",  # combination
    ]

    for valid_id in valid_ids:
        result = manager.check_and_increment(valid_id)
        assert result["allowed"] is True
        assert result["current_count"] == 1


@mock_dynamodb
def test_multiple_users_isolated_quota():
    """Test that quota is properly isolated between different users."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=3)

    # User 1 uses 3 requests
    for _ in range(3):
        result = manager.check_and_increment("user1")
        assert result["allowed"] is True

    # User 1 is now at limit
    result = manager.check_and_increment("user1")
    assert result["allowed"] is False

    # User 2 should still have full quota available (not affected by user1)
    for i in range(3):
        result = manager.check_and_increment("user2")
        assert result["allowed"] is True
        assert result["current_count"] == i + 1

    # User 2 is now at limit
    result = manager.check_and_increment("user2")
    assert result["allowed"] is False

    # User 1's quota should still show as over limit
    result = manager.check_and_increment("user1")
    assert result["allowed"] is False


@mock_dynamodb
def test_quota_state_nonexistent_user():
    """Test reading quota state for a user with no quota entry."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.create_table(
        TableName="bedrock-quota",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    manager = BedrockQuotaManager(table_name="bedrock-quota", quota_limit=100)

    # Get state for user who has never made a request
    state = manager.get_quota_state("user_new")
    assert state["current_count"] == 0
    assert state["limit"] == 100
    assert "reset_at" in state

    # Making a request should increment from 0
    result = manager.check_and_increment("user_new")
    assert result["allowed"] is True
    assert result["current_count"] == 1
