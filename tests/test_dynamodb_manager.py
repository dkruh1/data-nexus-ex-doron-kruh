import os
import json
import pytest
import boto3
from moto import mock_aws
from unittest import mock

from managers.DynamoDBManager import DynamoDBManager


class TestDynamoDBManager:
    @pytest.fixture
    def aws_region(self):
        return 'us-east-1'

    @pytest.fixture
    def table_name(self):
        return 'test-dynamodb-table'

    @pytest.fixture
    def mock_config(self, aws_region, table_name):
        class MockConfig:
            AWS_REGION = aws_region
            DYNAMODB_TABLE_NAME = table_name
        return MockConfig()

    @pytest.fixture
    def dynamodb_setup(self, aws_region, table_name, mock_config, monkeypatch):
        with mock_aws():
            # Patch config used by DynamoDBManager
            monkeypatch.setattr('managers.DynamoDBManager.config', mock_config)

            # Create the table in mocked DynamoDB
            ddb = boto3.resource('dynamodb', region_name=aws_region)
            ddb.create_table(
                TableName=table_name,
                KeySchema=[{'AttributeName': 'id', 'KeyType': 'HASH'}],
                AttributeDefinitions=[{'AttributeName': 'id', 'AttributeType': 'S'}],
                BillingMode='PAY_PER_REQUEST'
            )
            yield

    @pytest.fixture
    def manager(self, dynamodb_setup):
        return DynamoDBManager()

    def test_add_and_get_json(self, manager):
        s3_path = 's3://bucket/key.json'
        payload = {'a': 1, 'b': 'two'}

        manager.add_new_json_to_dynamodb(s3_path, payload)
        result = manager.get_json_from_dynamodb(s3_path)

        assert result == payload

    def test_get_nonexistent_raises_resource_not_found(self, manager):
        from botocore.exceptions import ClientError
        with pytest.raises(ClientError) as exc:
            manager.get_json_from_dynamodb('s3://bucket/missing.json')
        assert exc.value.response['Error']['Code'] == 'ResourceNotFoundException'

    def test_init_with_explicit_credentials(self, aws_region, table_name, mock_config, monkeypatch):
        with mock_aws():
            # Ensure environment is clean and table exists
            monkeypatch.setattr('managers.DynamoDBManager.config', mock_config)
            ddb = boto3.resource('dynamodb', region_name=aws_region)
            ddb.create_table(
                TableName=table_name,
                KeySchema=[{'AttributeName': 'id', 'KeyType': 'HASH'}],
                AttributeDefinitions=[{'AttributeName': 'id', 'AttributeType': 'S'}],
                BillingMode='PAY_PER_REQUEST'
            )

            mgr = DynamoDBManager(
                aws_access_key_id='test',
                aws_secret_access_key='test',
                aws_session_token='test'
            )

            s3_path = 's3://bucket/creds.json'
            payload = {'ok': True}
            mgr.add_new_json_to_dynamodb(s3_path, payload)
            assert mgr.get_json_from_dynamodb(s3_path) == payload
