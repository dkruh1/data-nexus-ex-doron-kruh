# managers/DynamoDBManager.py

import boto3
import config  # Import the config file
import json
import logging
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

class DynamoDBManager:
    def __init__(self, aws_access_key_id=None, aws_secret_access_key=None, aws_session_token=None):
        """
        Initialize the DynamoDBManager with optional AWS credentials.
        If credentials are not provided, it uses the default IAM role credentials.
        """
        try:
            if aws_access_key_id and aws_secret_access_key:
                # Initialize with provided credentials
                self.dynamodb = boto3.resource(
                    'dynamodb',
                    region_name=config.AWS_REGION,
                    aws_access_key_id=aws_access_key_id,
                    aws_secret_access_key=aws_secret_access_key,
                    aws_session_token=aws_session_token
                )
                logger.info("DynamoDB resource initialized with provided AWS credentials.")
            else:
                # Initialize using IAM role credentials
                self.dynamodb = boto3.resource(
                    'dynamodb',
                    region_name=config.AWS_REGION
                )
                logger.info("DynamoDB resource initialized using IAM role credentials.")
            
            self.table = self.dynamodb.Table(config.DYNAMODB_TABLE_NAME)
            logger.info(f"Connected to DynamoDB table: {config.DYNAMODB_TABLE_NAME}")
        
        except Exception as e:
            logger.error(f"Error initializing DynamoDBManager: {e}")
            raise Exception(f"Error initializing DynamoDBManager: {str(e)}")

    def add_new_json_to_dynamodb(self, s3_path, json_content):
        """
        Add a new JSON file to DynamoDB.
        """
        try:
            self.table.put_item(
                Item={
                    "id": s3_path,
                    "json_content": json_content
                }
            )
            logger.info(f"JSON content saved to DynamoDB with key: {s3_path}")
        except Exception as e:
            logger.error(f"Error adding JSON to DynamoDB: {e}")
            raise Exception(f"Error adding JSON to DynamoDB: {str(e)}")

    def get_json_from_dynamodb(self, s3_path):
        """
        Get a JSON file from DynamoDB.
        """
        try:
            response = self.table.get_item(Key={"id": s3_path})
            item = response.get("Item")
            if not item:
                # Raise a ResourceNotFoundException-like ClientError to signal missing item
                error_response = {
                    'Error': {
                        'Code': 'ResourceNotFoundException',
                        'Message': f'Item not found for key: {s3_path}'
                    }
                }
                raise ClientError(error_response, 'GetItem')
            return item.get("json_content", {})
        except ClientError as ce:
            code = ce.response.get('Error', {}).get('Code')
            if code == 'ResourceNotFoundException':
                logger.warning(f"DynamoDB item not found for key: {s3_path}")
            else:
                logger.error(f"DynamoDB ClientError: {ce}")
            # Re-raise so callers can handle specific not-found vs other errors
            raise
        except Exception as e:
            logger.error(f"Error getting JSON from DynamoDB: {e}")
            raise Exception(f"Error getting JSON from DynamoDB: {str(e)}")