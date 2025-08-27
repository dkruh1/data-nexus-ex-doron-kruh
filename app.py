from flask import Flask, request, jsonify
import config
import logging
from managers.S3Manager import S3Manager
from managers.DicomManager import DicomManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

s3_manager = S3Manager()
dicom_manager = DicomManager()


app = Flask(__name__)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"message": "The server is running"}), 200

@app.route('/dicom-metadata', methods=['GET'])
def get_dicom_metadata():
    try:
        logger.info(f"Getting DICOM metadata for file: {request.args.get('file_path')}")
        file_path = request.args.get('file_path')
        
        if not file_path:
            logger.error("file_path parameter is missing")
            return jsonify({'error': 'file_path parameter is required'}), 400
        
        file_content = s3_manager.read_file(file_path)
        metadata = dicom_manager.extract_metadata(file_content)
        return jsonify(metadata), 200
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        return jsonify({'error': 'Invalid file path format'}), 400
    except Exception as e:
        logger.error(f"Error extracting DICOM metadata: {str(e)}", exc_info=True)
        return jsonify({'error': 'Failed to extract DICOM metadata. Please try again later.'}), 500

@app.route('/upload-json-to-s3', methods=['POST'])
def upload_json_to_s3():
    raise NotImplementedError("This method is not implemented yet")

@app.route('/fetch-dicom-metadata', methods=['GET'])
def fetch_dicom_metadata_from_dynamo():
    raise NotImplementedError("This method is not implemented yet")

if __name__ == '__main__':
    app.run(debug=True)
