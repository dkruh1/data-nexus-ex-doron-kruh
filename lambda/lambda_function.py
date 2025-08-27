import json
import boto3
import config
from managers.DynamoDBManager import DynamoDBManager
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")
dynamodb = DynamoDBManager()

def lambda_handler(event, context):
    """
    Lambda function to process S3 notifications for new JSON files.
    Reads JSON content and stores it in DynamoDB using s3_path as the key.
    """
    logger.info(f"Processing {len(event.get('Records', []))} S3 notification(s)")
    
    for rec in event.get("Records", []):
        bucket = rec["s3"]["bucket"]["name"]
        key = rec["s3"]["object"]["key"]
        logger.info("Processing s3://%s/%s", bucket, key)
        
        try:
            # Get the JSON file from S3
            obj = s3.get_object(Bucket=bucket, Key=key)
            body = obj.Body.read()
            
            # Parse JSON content
            json_content = json.loads(body)
            logger.info(f"Successfully parsed JSON from s3://{bucket}/{key}")
            
            # Extract s3_path from the JSON content
            if 's3_path' not in json_content:
                logger.error(f"JSON file missing 's3_path' field: s3://{bucket}/{key}")
                continue
                
            s3_path = json_content['s3_path']
            logger.info(f"Extracted s3_path: {s3_path}")
            
            # Store in DynamoDB using s3_path as the key
            dynamodb.add_new_json_to_dynamodb(s3_path, json_content)
            logger.info(f"JSON content saved to DynamoDB with key: {s3_path}")
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from s3://{bucket}/{key}: {e}")
            raise e
        except Exception as e:
            logger.error(f"Error processing JSON file s3://{bucket}/{key}: {e}")
            raise e
    
    return {
        "statusCode": 200,
        "body": f"Processed {len(event.get('Records', []))} JSON file(s)"
    }
