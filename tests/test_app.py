import pytest
from unittest.mock import Mock, patch
from app import app


class TestApp:
    @pytest.fixture
    def client(self):
        """Create a test client for the Flask app."""
        app.config['TESTING'] = True
        with app.test_client() as client:
            yield client

    @pytest.fixture
    def mock_s3_manager(self):
        """Mock S3Manager."""
        return Mock()

    @pytest.fixture
    def mock_dicom_manager(self):
        """Mock DicomManager."""
        return Mock()

    @patch('app.s3_manager')
    @patch('app.dicom_manager')
    def test_get_dicom_metadata_success(self, mock_dicom_mgr, mock_s3_mgr, client):
        """Test successful DICOM metadata extraction."""
        # Mock data
        mock_file_content = b'mock_dicom_content'
        mock_metadata = {
            'PatientID': '12345',
            'StudyDate': '20240101',
            'Modality': 'CT'
        }
        
        # Setup mocks
        mock_s3_mgr.read_file.return_value = mock_file_content
        mock_dicom_mgr.extract_metadata.return_value = mock_metadata
        
        # Make request
        s3_path = 's3://bucket/file.dcm'
        response = client.get(f'/dicom-metadata?s3_path={s3_path}')
        
        # Assertions
        assert response.status_code == 200
        response_data = response.json
        
        # Verify that s3_path is added to the metadata
        assert 's3_path' in response_data
        assert response_data['s3_path'] == s3_path
        
        # Verify that all original metadata fields are preserved
        assert response_data['PatientID'] == '12345'
        assert response_data['StudyDate'] == '20240101'
        assert response_data['Modality'] == 'CT'
        
        # Verify mocks were called correctly
        mock_s3_mgr.read_file.assert_called_once_with(s3_path)
        mock_dicom_mgr.extract_metadata.assert_called_once_with(mock_file_content)

    def test_get_dicom_metadata_missing_file_path(self, client):
        """Test error when s3_path parameter is missing."""
        response = client.get('/dicom-metadata')
        
        assert response.status_code == 400
        assert response.json == {'error': 's3_path parameter is required'}

    def test_get_dicom_metadata_empty_file_path(self, client):
        """Test error when s3_path parameter is empty."""
        response = client.get('/dicom-metadata?s3_path=')
        
        assert response.status_code == 400
        assert response.json == {'error': 's3_path parameter is required'}

    @patch('app.s3_manager')
    def test_get_dicom_metadata_s3_error(self, mock_s3_mgr, client):
        """Test error handling when S3 read fails."""
        # Mock S3 error
        mock_s3_mgr.read_file.side_effect = Exception("S3 connection failed")
        
        response = client.get('/dicom-metadata?s3_path=s3://bucket/file.dcm')
        
        assert response.status_code == 500
        assert response.json == {'error': 'Failed to extract DICOM metadata. Please try again later.'}

    @patch('app.s3_manager')
    @patch('app.dicom_manager')
    def test_get_dicom_metadata_dicom_error(self, mock_dicom_mgr, mock_s3_mgr, client):
        """Test error handling when DICOM parsing fails."""
        # Mock S3 success but DICOM error
        mock_s3_mgr.read_file.return_value = b'invalid_dicom_content'
        mock_dicom_mgr.extract_metadata.side_effect = Exception("Invalid DICOM format")
        
        response = client.get('/dicom-metadata?s3_path=s3://bucket/file.dcm')
        
        assert response.status_code == 500
        assert response.json == {'error': 'Failed to extract DICOM metadata. Please try again later.'}

    @patch('app.s3_manager')
    def test_get_dicom_metadata_validation_error(self, mock_s3_mgr, client):
        """Test error handling when file path validation fails."""
        # Mock validation error
        mock_s3_mgr.read_file.side_effect = ValueError("Invalid S3 path format")
        
        response = client.get('/dicom-metadata?s3_path=invalid_path')
        
        assert response.status_code == 400
        assert response.json == {'error': 'Invalid file path format'}

    @patch('app.s3_manager')
    @patch('requests.put')
    def test_upload_json_to_s3_success(self, mock_requests_put, mock_s3_mgr, client):
        """Test successful JSON upload to S3."""
        # Mock data
        mock_presigned_url = "https://presigned-url-for-upload.com"
        mock_s3_mgr.get_presign_put_url.return_value = mock_presigned_url
        
        # Mock successful S3 upload response
        mock_upload_response = Mock()
        mock_upload_response.status_code = 200
        mock_requests_put.return_value = mock_upload_response
        
        # Test JSON payload
        json_payload = {"key": "value", "data": "test"}
        
        # Make request
        response = client.post('/upload-json-to-s3', json=json_payload)
        
        # Assertions
        assert response.status_code == 200
        response_data = response.json
        assert 'message' in response_data
        assert 'filename' in response_data
        assert 'bucket' in response_data
        assert 's3_path' in response_data
        assert 'size_bytes' in response_data
        assert 'upload_timestamp' in response_data
        
        # Verify response content
        assert response_data['message'] == 'JSON uploaded successfully to S3'
        assert response_data['bucket'] == 'data-apps-ex'
        assert response_data['s3_path'].startswith('s3://data-apps-ex/json/')
        
        # Verify filename format
        filename = response_data['filename']
        assert filename.startswith('json/')
        assert filename.endswith('.json')
        assert '_' in filename  # timestamp_id format
        
        # Verify S3 manager was called
        mock_s3_mgr.get_presign_put_url.assert_called_once()
        call_args = mock_s3_mgr.get_presign_put_url.call_args
        assert call_args[0][0] == 'data-apps-ex'  # bucket
        assert call_args[0][1].startswith('json/')  # key starts with prefix
        assert call_args[0][1].endswith('.json')  # key ends with .json
        
        # Verify requests.put was called with correct parameters
        mock_requests_put.assert_called_once()
        put_call_args = mock_requests_put.call_args
        assert put_call_args[0][0] == mock_presigned_url  # URL
        assert put_call_args[1]['headers']['Content-Type'] == 'application/json'

    def test_upload_json_to_s3_no_json_content(self, client):
        """Test error when request doesn't contain JSON content."""
        response = client.post('/upload-json-to-s3', data="not json")
        
        assert response.status_code == 400
        assert response.json == {'error': 'Request must contain JSON data'}

    def test_upload_json_to_s3_empty_json(self, client):
        """Test error when JSON payload is empty."""
        response = client.post('/upload-json-to-s3', json={})
        
        assert response.status_code == 400
        assert response.json == {'error': 'Empty JSON payload'}

    def test_upload_json_to_s3_no_content_type(self, client):
        """Test error when no content type is specified."""
        response = client.post('/upload-json-to-s3', data='{"key": "value"}')
        
        assert response.status_code == 400
        assert response.json == {'error': 'Request must contain JSON data'}

    @patch('app.s3_manager')
    @patch('requests.put')
    def test_upload_json_to_s3_s3_error(self, mock_requests_put, mock_s3_mgr, client):
        """Test error handling when S3 presigned URL generation fails."""
        # Mock S3 error
        mock_s3_mgr.get_presign_put_url.side_effect = Exception("S3 connection failed")
        
        json_payload = {"key": "value"}
        response = client.post('/upload-json-to-s3', json=json_payload)
        
        assert response.status_code == 500
        assert response.json == {'error': 'Failed to upload JSON to S3. Please try again later.'}

    @patch('app.s3_manager')
    @patch('requests.put')
    def test_upload_json_to_s3_upload_failure(self, mock_requests_put, mock_s3_mgr, client):
        """Test error handling when S3 upload fails."""
        # Mock successful presigned URL generation
        mock_presigned_url = "https://presigned-url-for-upload.com"
        mock_s3_mgr.get_presign_put_url.return_value = mock_presigned_url
        
        # Mock failed S3 upload response
        mock_upload_response = Mock()
        mock_upload_response.status_code = 500
        mock_upload_response.text = "Internal Server Error"
        mock_requests_put.return_value = mock_upload_response
        
        json_payload = {"key": "value"}
        response = client.post('/upload-json-to-s3', json=json_payload)
        
        assert response.status_code == 500
        assert response.json == {'error': 'Failed to upload JSON to S3'}

    @patch('app.dynamodb_manager')
    def test_fetch_dicom_metadata_success(self, mock_ddb, client):
        s3_path = 's3://bucket/file.json'
        expected = {'PatientID': '123', 's3_path': s3_path}
        mock_ddb.get_json_from_dynamodb.return_value = expected

        resp = client.get(f'/fetch-dicom-metadata?s3_path={s3_path}')
        assert resp.status_code == 200
        assert resp.json == expected
        mock_ddb.get_json_from_dynamodb.assert_called_once_with(s3_path)

    def test_fetch_dicom_metadata_missing_param(self, client):
        resp = client.get('/fetch-dicom-metadata')
        assert resp.status_code == 400
        assert resp.json == {'error': 's3_path parameter is required'}

    @patch('app.dynamodb_manager')
    def test_fetch_dicom_metadata_not_found(self, mock_ddb, client):
        from botocore.exceptions import ClientError
        s3_path = 's3://bucket/missing.json'
        mock_ddb.get_json_from_dynamodb.side_effect = ClientError(
            {'Error': {'Code': 'ResourceNotFoundException', 'Message': 'missing'}}, 'GetItem')

        resp = client.get(f'/fetch-dicom-metadata?s3_path={s3_path}')
        assert resp.status_code == 404
        assert resp.json == {'error': 'Item not found'}
        mock_ddb.get_json_from_dynamodb.assert_called_once_with(s3_path)

    @patch('app.dynamodb_manager')
    def test_fetch_dicom_metadata_ddb_error(self, mock_ddb, client):
        s3_path = 's3://bucket/file.json'
        mock_ddb.get_json_from_dynamodb.side_effect = Exception('ddb down')

        resp = client.get(f'/fetch-dicom-metadata?s3_path={s3_path}')
        assert resp.status_code == 500
        assert resp.json == {'error': 'Failed to fetch item from DynamoDB. Please try again later.'}
