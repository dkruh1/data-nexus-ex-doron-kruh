import sys
import os
import json
from unittest.mock import Mock, patch
import pytest

# Add the lambda directory to the path to import the function
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lambda'))
from lambda_function import lambda_handler


class TestLambdaFunction:
    @pytest.fixture
    def mock_s3_event(self):
        """Create a mock S3 event notification."""
        return {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "test-bucket"},
                        "object": {"key": "json/test-file.json"}
                    }
                }
            ]
        }

    @pytest.fixture
    def mock_context(self):
        """Create a mock Lambda context."""
        context = Mock()
        context.get_remaining_time_in_millis.return_value = 30000
        return context

    def create_mock_s3_response(self, json_content):
        """Helper to create a properly structured S3 response mock."""
        mock_s3_obj = Mock()
        mock_body = Mock()
        mock_body.read.return_value = json.dumps(json_content).encode('utf-8')
        # Set the Body attribute directly
        mock_s3_obj.Body = mock_body
        return mock_s3_obj

    @patch('lambda_function.s3')
    @patch('lambda_function.dynamodb')
    def test_lambda_handler_success(self, mock_dynamodb, mock_s3, mock_s3_event, mock_context):
        """Test successful JSON processing and DynamoDB storage."""
        # Mock S3 response
        json_content = {
            "s3_path": "s3://data-apps-ex/json/12345_test.json",
            "message": "JSON uploaded successfully to S3",
            "filename": "json/12345_test.json",
            "bucket": "data-apps-ex"
        }
        mock_s3_obj = self.create_mock_s3_response(json_content)
        mock_s3.get_object.return_value = mock_s3_obj
        
        # Execute lambda
        result = lambda_handler(mock_s3_event, mock_context)
        
        # Verify S3 call
        mock_s3.get_object.assert_called_once_with(
            Bucket="test-bucket", 
            Key="json/test-file.json"
        )
        
        # Verify DynamoDB manager was called correctly
        mock_dynamodb.add_new_json_to_dynamodb.assert_called_once_with(
            "s3://data-apps-ex/json/12345_test.json", json_content
        )
        
        # Verify response
        assert result['statusCode'] == 200
        assert "Processed 1 JSON file(s)" in result['body']

    @patch('lambda_function.s3')
    @patch('lambda_function.dynamodb')
    def test_lambda_handler_missing_s3_path(self, mock_dynamodb, mock_s3, mock_s3_event, mock_context):
        """Test handling of JSON files missing s3_path field."""
        # Mock S3 response with JSON missing s3_path
        json_content = {
            "message": "Some other data",
            "filename": "test.json"
        }
        mock_s3_obj = self.create_mock_s3_response(json_content)
        mock_s3.get_object.return_value = mock_s3_obj
        
        # Execute lambda
        result = lambda_handler(mock_s3_event, mock_context)
        
        # Verify S3 call was made
        mock_s3.get_object.assert_called_once()
        
        # Verify DynamoDB manager was NOT called (due to missing s3_path)
        mock_dynamodb.add_new_json_to_dynamodb.assert_not_called()
        
        # Verify response
        assert result['statusCode'] == 200
        assert "Processed 1 JSON file(s)" in result['body']

    @patch('lambda_function.s3')
    @patch('lambda_function.dynamodb')
    def test_lambda_handler_invalid_json(self, mock_dynamodb, mock_s3, mock_s3_event, mock_context):
        """Test handling of invalid JSON files."""
        # Mock S3 response with invalid JSON
        mock_s3_obj = Mock()
        mock_body = Mock()
        mock_body.read.return_value = b"invalid json content"
        mock_s3_obj.Body = mock_body
        mock_s3.get_object.return_value = mock_s3_obj
        
        # Execute lambda and expect JSONDecodeError
        import json as _json
        with pytest.raises(_json.JSONDecodeError):
            lambda_handler(mock_s3_event, mock_context)
        
        # Verify S3 call was made
        mock_s3.get_object.assert_called_once()
        
        # Verify DynamoDB manager was NOT called (due to JSON parsing error)
        mock_dynamodb.add_new_json_to_dynamodb.assert_not_called()

    @patch('lambda_function.s3')
    @patch('lambda_function.dynamodb')
    def test_lambda_handler_s3_error(self, mock_dynamodb, mock_s3, mock_s3_event, mock_context):
        """Test handling of S3 errors."""
        # Mock S3 error
        mock_s3.get_object.side_effect = Exception("S3 connection failed")
        
        # Execute lambda and expect Exception
        with pytest.raises(Exception, match="S3 connection failed"):
            lambda_handler(mock_s3_event, mock_context)
        
        # Verify S3 call was made
        mock_s3.get_object.assert_called_once()
        
        # Verify DynamoDB manager was NOT called (due to S3 error)
        mock_dynamodb.add_new_json_to_dynamodb.assert_not_called()

    @patch('lambda_function.s3')
    @patch('lambda_function.dynamodb')
    def test_lambda_handler_multiple_records(self, mock_dynamodb, mock_s3, mock_context):
        """Test processing multiple S3 notification records."""
        # Mock S3 event with multiple records
        multi_record_event = {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "bucket1"},
                        "object": {"key": "file1.json"}
                    }
                },
                {
                    "s3": {
                        "bucket": {"name": "bucket2"},
                        "object": {"key": "file2.json"}
                    }
                }
            ]
        }
        
        # Mock S3 responses
        mock_s3_obj1 = self.create_mock_s3_response({"s3_path": "s3://bucket1/file1.json"})
        mock_s3_obj2 = self.create_mock_s3_response({"s3_path": "s3://bucket2/file2.json"})
        
        mock_s3.get_object.side_effect = [mock_s3_obj1, mock_s3_obj2]
        
        # Execute lambda
        result = lambda_handler(multi_record_event, mock_context)
        
        # Verify S3 calls
        assert mock_s3.get_object.call_count == 2
        
        # Verify DynamoDB manager calls
        assert mock_dynamodb.add_new_json_to_dynamodb.call_count == 2
        mock_dynamodb.add_new_json_to_dynamodb.assert_any_call("s3://bucket1/file1.json", {"s3_path": "s3://bucket1/file1.json"})
        mock_dynamodb.add_new_json_to_dynamodb.assert_any_call("s3://bucket2/file2.json", {"s3_path": "s3://bucket2/file2.json"})
        
        # Verify response
        assert result['statusCode'] == 200
        assert "Processed 2 JSON file(s)" in result['body']
