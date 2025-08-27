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
        response = client.get('/dicom-metadata?file_path=s3://bucket/file.dcm')
        
        # Assertions
        assert response.status_code == 200
        assert response.json == mock_metadata
        
        # Verify mocks were called correctly
        mock_s3_mgr.read_file.assert_called_once_with('s3://bucket/file.dcm')
        mock_dicom_mgr.extract_metadata.assert_called_once_with(mock_file_content)

    def test_get_dicom_metadata_missing_file_path(self, client):
        """Test error when file_path parameter is missing."""
        response = client.get('/dicom-metadata')
        
        assert response.status_code == 400
        assert response.json == {'error': 'file_path parameter is required'}

    def test_get_dicom_metadata_empty_file_path(self, client):
        """Test error when file_path parameter is empty."""
        response = client.get('/dicom-metadata?file_path=')
        
        assert response.status_code == 400
        assert response.json == {'error': 'file_path parameter is required'}

    @patch('app.s3_manager')
    def test_get_dicom_metadata_s3_error(self, mock_s3_mgr, client):
        """Test error handling when S3 read fails."""
        # Mock S3 error
        mock_s3_mgr.read_file.side_effect = Exception("S3 connection failed")
        
        response = client.get('/dicom-metadata?file_path=s3://bucket/file.dcm')
        
        assert response.status_code == 500
        assert response.json == {'error': 'Failed to extract DICOM metadata. Please try again later.'}

    @patch('app.s3_manager')
    @patch('app.dicom_manager')
    def test_get_dicom_metadata_dicom_error(self, mock_dicom_mgr, mock_s3_mgr, client):
        """Test error handling when DICOM parsing fails."""
        # Mock S3 success but DICOM error
        mock_s3_mgr.read_file.return_value = b'invalid_dicom_content'
        mock_dicom_mgr.extract_metadata.side_effect = Exception("Invalid DICOM format")
        
        response = client.get('/dicom-metadata?file_path=s3://bucket/file.dcm')
        
        assert response.status_code == 500
        assert response.json == {'error': 'Failed to extract DICOM metadata. Please try again later.'}

    @patch('app.s3_manager')
    def test_get_dicom_metadata_validation_error(self, mock_s3_mgr, client):
        """Test error handling when file path validation fails."""
        # Mock validation error
        mock_s3_mgr.read_file.side_effect = ValueError("Invalid S3 path format")
        
        response = client.get('/dicom-metadata?file_path=invalid_path')
        
        assert response.status_code == 400
        assert response.json == {'error': 'Invalid file path format'}
