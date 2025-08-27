from io import BytesIO
from pydicom import dcmread
import logging

class DicomManager:

    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def extract_metadata(self, file_content):
        self.logger.info("Extracting metadata from DICOM bytes")
        ds = dcmread(BytesIO(file_content), stop_before_pixels=True, force=True)
        self.logger.info("DICOM dataset parsed successfully")
        return self._get_metadata_from_dicom(ds)

    def _get_metadata_from_dicom(self, ds):
        metadata = {}
        metadata['PatientID'] = self.get_from_dicom(ds, 'PatientID')
        metadata['StudyDate'] = self.get_from_dicom(ds, 'StudyDate')
        metadata['StudyTime'] = self.get_from_dicom(ds, 'StudyTime')
        metadata['Modality'] = self.get_from_dicom(ds, 'Modality')
        metadata['InstitutionName'] = self.get_from_dicom(ds, 'InstitutionName')
        metadata['StudyDescription'] = self.get_from_dicom(ds, 'StudyDescription')
        return metadata
    
    def get_from_dicom(self, ds, tag, default=None):
        value = getattr(ds, tag, default)
        # Handle None values by using default
        return default if value is None else value
