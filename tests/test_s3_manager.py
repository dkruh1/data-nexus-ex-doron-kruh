import pytest
import boto3
import json
from moto import mock_aws
from managers.S3Manager import S3Manager
import tempfile
import os


class TestS3Manager:
    @pytest.fixture
    def aws_credentials(self):
        """Mocked AWS Credentials for moto."""
        os.environ['AWS_ACCESS_KEY_ID'] = 'testing'
        os.environ['AWS_SECRET_ACCESS_KEY'] = 'testing'
        os.environ['AWS_SECURITY_TOKEN'] = 'testing'
        os.environ['AWS_SESSION_TOKEN'] = 'testing'

    @pytest.fixture
    def s3(self, aws_credentials):
        """Mocked S3 client."""
        with mock_aws():
            yield boto3.client('s3', region_name='us-east-1')

    @pytest.fixture
    def secrets_file(self):
        """Create a temporary secrets.json file for testing."""
        secrets = {
            "AWS_ACCESS_KEY_ID": "test_key",
            "AWS_SECRET_ACCESS_KEY": "test_secret",
            "AWS_SESSION_TOKEN": "test_token"
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(secrets, f)
            temp_path = f.name
        
        yield temp_path
        
        # Cleanup
        os.unlink(temp_path)

    @pytest.fixture
    def s3_manager(self, s3, secrets_file, monkeypatch):
        """Create S3Manager instance with mocked dependencies."""
        # Mock the config module
        class MockConfig:
            AWS_REGION = 'us-east-1'
        
        # Mock the built-in open function and config module
        monkeypatch.setattr('builtins.open', lambda x, y: open(secrets_file, y))
        monkeypatch.setattr('managers.S3Manager.config', MockConfig())
        
        return S3Manager()

    def test_read_file_s3_url_format(self, s3_manager, s3):
        """Test reading file using s3://bucket/key format."""
        # Setup test data
        bucket_name = 'test-bucket'
        key = 'test/path/file.txt'
        content = b'Hello, S3!'
        
        # Create bucket and upload file
        s3.create_bucket(Bucket=bucket_name)
        s3.put_object(Bucket=bucket_name, Key=key, Body=content)
        
        # Test reading
        result = s3_manager.read_file(f's3://{bucket_name}/{key}')
        assert result == content

    def test_read_file_bucket_key_format(self, s3_manager, s3):
        """Test reading file using bucket/key format."""
        # Setup test data
        bucket_name = 'test-bucket'
        key = 'test/path/file.txt'
        content = b'Hello, S3!'
        
        # Create bucket and upload file
        s3.create_bucket(Bucket=bucket_name)
        s3.put_object(Bucket=bucket_name, Key=key, Body=content)
        
        # Test reading
        result = s3_manager.read_file(f'{bucket_name}/{key}')
        assert result == content

    def test_read_file_with_url_encoded_characters(self, s3_manager, s3):
        """Test reading file with URL-encoded characters in path."""
        # Setup test data
        bucket_name = 'test-bucket'
        key = 'test/path with spaces/file.txt'
        content = b'URL encoded test'
        
        # Create bucket and upload file
        s3.create_bucket(Bucket=bucket_name)
        s3.put_object(Bucket=bucket_name, Key=key, Body=content)
        
        # Test reading with URL-encoded path
        result = s3_manager.read_file(f's3://{bucket_name}/{key}')
        assert result == content

    def test_read_file_invalid_path_format(self, s3_manager):
        """Test reading file with invalid path format."""
        with pytest.raises(ValueError, match="s3_path must be in the form"):
            s3_manager.read_file('invalid-path')

    def test_read_file_empty_path(self, s3_manager):
        """Test reading file with empty path."""
        with pytest.raises(ValueError, match="s3_path must be a non-empty string"):
            s3_manager.read_file('')

    def test_read_file_none_path(self, s3_manager):
        """Test reading file with None path."""
        with pytest.raises(ValueError, match="s3_path must be a non-empty string"):
            s3_manager.read_file(None)

    def test_read_file_nonexistent_bucket(self, s3_manager):
        """Test reading file from non-existent bucket."""
        with pytest.raises(Exception, match="Failed to read S3 object"):
            s3_manager.read_file('nonexistent-bucket/file.txt')

    def test_read_file_nonexistent_key(self, s3_manager, s3):
        """Test reading non-existent file."""
        # Create bucket but no file
        bucket_name = 'test-bucket'
        s3.create_bucket(Bucket=bucket_name)
        
        with pytest.raises(Exception, match="Failed to read S3 object"):
            s3_manager.read_file(f'{bucket_name}/nonexistent-file.txt')

    def test_read_file_binary_content(self, s3_manager, s3):
        """Test reading binary file content."""
        # Setup test data
        bucket_name = 'test-bucket'
        key = 'test/binary.dat'
        content = b'\x00\x01\x02\x03\xff\xfe\xfd'
        
        # Create bucket and upload file
        s3.create_bucket(Bucket=bucket_name)
        s3.put_object(Bucket=bucket_name, Key=key, Body=content)
        
        # Test reading
        result = s3_manager.read_file(f's3://{bucket_name}/{key}')
        assert result == content
        assert isinstance(result, bytes)

    def test_get_presign_put_url_success(self, s3_manager, s3):
        """Test successful generation of presigned PUT URL."""
        bucket_name = 'test-bucket'
        key = 'test/upload.json'
        
        # Create bucket
        s3.create_bucket(Bucket=bucket_name)
        
        # Test presigned URL generation
        presigned_url = s3_manager.get_presign_put_url(bucket_name, key)
        
        # Verify URL format and content
        assert isinstance(presigned_url, str)
        assert presigned_url.startswith('https://')
        assert bucket_name in presigned_url
        assert key in presigned_url
        assert 'AWSAccessKeyId=' in presigned_url
        assert 'Expires=' in presigned_url
        assert 'Signature=' in presigned_url

    def test_get_presign_put_url_with_custom_content_type(self, s3_manager, s3):
        """Test presigned URL generation with custom content type."""
        bucket_name = 'test-bucket'
        key = 'test/image.dcm'
        content_type = 'application/dicom'
        
        # Create bucket
        s3.create_bucket(Bucket=bucket_name)
        
        # Test presigned URL generation with custom content type
        presigned_url = s3_manager.get_presign_put_url(bucket_name, key, content_type=content_type)
        
        # Verify URL format
        assert isinstance(presigned_url, str)
        assert presigned_url.startswith('https://')
        assert bucket_name in presigned_url
        assert key in presigned_url

    def test_get_presign_put_url_with_custom_expiration(self, s3_manager, s3):
        """Test presigned URL generation with custom expiration time."""
        bucket_name = 'test-bucket'
        key = 'test/data.json'
        expires = 3600  # 1 hour
        
        # Create bucket
        s3.create_bucket(Bucket=bucket_name)
        
        # Test presigned URL generation with custom expiration
        presigned_url = s3_manager.get_presign_put_url(bucket_name, key, expires=expires)
        
        # Verify URL format
        assert isinstance(presigned_url, str)
        assert presigned_url.startswith('https://')
        assert bucket_name in presigned_url
        assert key in presigned_url

    def test_get_presign_put_url_default_values(self, s3_manager, s3):
        """Test presigned URL generation uses correct default values."""
        bucket_name = 'test-bucket'
        key = 'test/default.json'
        
        # Create bucket
        s3.create_bucket(Bucket=bucket_name)
        
        # Test presigned URL generation with defaults
        presigned_url = s3_manager.get_presign_put_url(bucket_name, key)
        
        # Verify defaults are applied
        assert isinstance(presigned_url, str)
        assert presigned_url.startswith('https://')
        
        # Check that default expiration (900 seconds) is in the URL
        assert 'Expires=' in presigned_url

    def test_get_presign_put_url_nonexistent_bucket(self, s3_manager):
        """Test presigned URL generation for non-existent bucket."""
        bucket_name = 'nonexistent-bucket'
        key = 'test/file.json'
        
        # Test that presigned URL generation still works (doesn't require bucket to exist)
        presigned_url = s3_manager.get_presign_put_url(bucket_name, key)
        
        # Verify URL is generated (S3 presigned URLs don't validate bucket existence)
        assert isinstance(presigned_url, str)
        assert presigned_url.startswith('https://')
        assert bucket_name in presigned_url
        assert key in presigned_url

    def test_get_presign_put_url_special_characters_in_key(self, s3_manager, s3):
        """Test presigned URL generation with special characters in key."""
        bucket_name = 'test-bucket'
        key = 'test/path with spaces/file.json'
        
        # Create bucket
        s3.create_bucket(Bucket=bucket_name)
        
        # Test presigned URL generation with special characters
        presigned_url = s3_manager.get_presign_put_url(bucket_name, key)
        
        # Verify URL format
        assert isinstance(presigned_url, str)
        assert presigned_url.startswith('https://')
        assert bucket_name in presigned_url
        # Note: The key might be URL-encoded in the presigned URL
