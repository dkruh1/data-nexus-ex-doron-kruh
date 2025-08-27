import boto3
import json
import config  # Import the config file
from urllib.parse import urlparse, unquote
from botocore.exceptions import ClientError
import logging

logger = logging.getLogger(__name__)

with open('secrets.json') as r:
    try:
        aws_secrets = json.loads(r.read())
    except FileNotFoundError:
        print("Error: 'secrets.json' file not found.")
        aws_secrets = None

class S3Manager:
    def __init__(self):
        if aws_secrets:
            try:
                self.s3 = boto3.client('s3', region_name=config.AWS_REGION,
                                       aws_access_key_id=aws_secrets["AWS_ACCESS_KEY_ID"],
                                       aws_secret_access_key=aws_secrets["AWS_SECRET_ACCESS_KEY"],
                                       aws_session_token=aws_secrets["AWS_SESSION_TOKEN"])
            except KeyError:
                raise Exception("Error: Missing required AWS credentials in 'secrets.json'")
        else:
            raise Exception("Error: AWS credentials not found. Please provide a valid 'secrets.json'.")

    def read_file(self, s3_path:str):
        """Read and return file content from S3 for the given path.

        Supports paths like:
        - s3://bucket/key
        - bucket/key
        """
        logger.info(f"Reading file from S3: {s3_path}")
        if not s3_path or not isinstance(s3_path, str):
            raise ValueError("s3_path must be a non-empty string")

        bucket = None
        key = None

        if s3_path.startswith("s3://"):
            parsed = urlparse(s3_path)
            bucket = parsed.netloc
            key = parsed.path.lstrip('/')
        else:
            parts = s3_path.split('/', 1)
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise ValueError("s3_path must be in the form 's3://bucket/key' or 'bucket/key'")
            bucket, key = parts[0], parts[1]

        bucket = unquote(bucket)
        key = unquote(key)

        try:
            response = self.s3.get_object(Bucket=bucket, Key=key)
            logger.info(f"File read successfully from S3: {s3_path}")
            return response['Body'].read()
        except ClientError as e:
            logger.error(f"Failed to read S3 object s3://{bucket}/{key}: {e}")
            code = e.response.get('Error', {}).get('Code', 'Unknown')
            message = e.response.get('Error', {}).get('Message', str(e))
            raise Exception(f"Failed to read S3 object s3://{bucket}/{key}: {code} - {message}") from e

    def get_presign_put_url(self, bucket, key, expires=900, content_type="application/json"):
        """Generate a presigned URL for uploading content to S3.
        
        Args:
            bucket (str): S3 bucket name
            key (str): S3 object key
            expires (int): URL expiration time in seconds (default: 900)
            content_type (str): Content type for the upload (default: application/json)
        
        Returns:
            str: Presigned URL for PUT operation
        """
        logger.info(f"Generating presigned PUT URL for s3://{bucket}/{key} with content-type: {content_type}")
        try:
            presigned_url = self.s3.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": bucket, 
                    "Key": key, 
                    "ContentType": content_type
                },
                ExpiresIn=expires
            )
            logger.info(f"Presigned PUT URL generated successfully for s3://{bucket}/{key}")
            return presigned_url
        except Exception as e:
            logger.error(f"Failed to generate presigned PUT URL for s3://{bucket}/{key}: {e}")
            raise Exception(f"Failed to generate presigned PUT URL: {str(e)}") from e