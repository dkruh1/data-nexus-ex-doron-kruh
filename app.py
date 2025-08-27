from flask import Flask, request, jsonify
import config
import logging
import time
import uuid
import requests
import json as json_module
from managers.DynamoDBManager import DynamoDBManager
from managers.S3Manager import S3Manager
from managers.DicomManager import DicomManager
from botocore.exceptions import ClientError

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

s3_manager = S3Manager()
dicom_manager = DicomManager()
dynamodb_manager = DynamoDBManager()


BUCKET = "data-apps-ex"
JSON_PREFIX = "json/"

app = Flask(__name__)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"message": "The server is running"}), 200

@app.route('/dicom-metadata', methods=['GET'])
def get_dicom_metadata():
    try:
        logger.info(f"Getting DICOM metadata for file: {request.args.get('s3_path')}")
        s3_path = request.args.get('s3_path')
        
        if not s3_path:
            logger.error("s3_path parameter is missing")
            return jsonify({'error': 's3_path parameter is required'}), 400
        
        file_content = s3_manager.read_file(s3_path)
        metadata = dicom_manager.extract_metadata(file_content)
        metadata['s3_path'] = s3_path
        return jsonify(metadata), 200
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        return jsonify({'error': 'Invalid file path format'}), 400
    except Exception as e:
        logger.error(f"Error extracting DICOM metadata: {str(e)}", exc_info=True)
        return jsonify({'error': 'Failed to extract DICOM metadata. Please try again later.'}), 500

@app.route('/upload-json-to-s3', methods=['POST'])
def upload_json_to_s3():
    try:
        # Get JSON payload from request
        if not request.is_json:
            logger.error("Request must contain JSON data")
            return jsonify({'error': 'Request must contain JSON data'}), 400
        
        json_data = request.get_json()
        if not json_data:
            logger.error("Empty JSON payload received")
            return jsonify({'error': 'Empty JSON payload'}), 400
        
        # Generate unique filename with timestamp
        timestamp = int(time.time())
        unique_id = str(uuid.uuid4())[:8]
        filename = f"{JSON_PREFIX}{timestamp}_{unique_id}.json"
        
        logger.info(f"Uploading JSON to S3: {filename}")
        
        # Get presigned URL for PUT operation
        presigned_url = s3_manager.get_presign_put_url(BUCKET, filename)
        
        # Upload JSON data to S3 using the presigned URL
        # Convert JSON data to string and encode to bytes
        json_string = json_module.dumps(json_data)
        json_bytes = json_string.encode('utf-8')
        
        # Upload to S3 using presigned URL
        upload_response = requests.put(
            presigned_url,
            data=json_bytes,
            headers={'Content-Type': 'application/json'}
        )
        
        if upload_response.status_code != 200:
            logger.error(f"Failed to upload to S3. Status: {upload_response.status_code}, Response: {upload_response.text}")
            return jsonify({'error': 'Failed to upload JSON to S3'}), 500
        
        logger.info(f"JSON uploaded successfully to S3: s3://{BUCKET}/{filename}")
        
        return jsonify({
            'message': 'JSON uploaded successfully to S3',
            'filename': filename,
            'bucket': BUCKET,
            's3_path': f"s3://{BUCKET}/{filename}",
            'size_bytes': len(json_bytes),
            'upload_timestamp': timestamp
        }), 200
        
    except Exception as e:
        logger.error(f"Error uploading JSON to S3: {str(e)}", exc_info=True)
        return jsonify({'error': 'Failed to upload JSON to S3. Please try again later.'}), 500

@app.route('/fetch-dicom-metadata', methods=['GET'])
def fetch_dicom_metadata_from_dynamo():
    try:
        s3_path = request.args.get('s3_path')
        logger.info(f"Fetching DICOM metadata from DynamoDB for s3_path: {s3_path}")
        if not s3_path:
            logger.error("s3_path parameter is missing")
            return jsonify({'error': 's3_path parameter is required'}), 400
        result = dynamodb_manager.get_json_from_dynamodb(s3_path)
        return jsonify(result), 200
    except Exception as e:
        # Handle boto3 ClientError with ResourceNotFoundException code
        
        if isinstance(e, ClientError) and e.response.get('Error', {}).get('Code') == 'ResourceNotFoundException':
            logger.warning(f"No item found in DynamoDB for key: {s3_path}")
            return jsonify({'error': 'Item not found'}), 404
        logger.error(f"Error fetching DICOM metadata from DynamoDB: {str(e)}", exc_info=True)
        return jsonify({'error': 'Failed to fetch item from DynamoDB. Please try again later.'}), 500

if __name__ == '__main__':
    app.run(debug=True)
