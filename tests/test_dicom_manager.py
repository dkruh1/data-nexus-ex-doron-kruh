import os
import pytest
from managers.DicomManager import DicomManager


class TestDicomManager:
    @pytest.fixture
    def sample_dicom_bytes(self):
        sample_path = os.path.join(os.path.dirname(__file__), 'sample.dcm')
        with open(sample_path, 'rb') as f:
            return f.read()

    @pytest.fixture
    def dicom_manager(self):
        return DicomManager()

    def test_extract_metadata_returns_expected_keys(self, dicom_manager, sample_dicom_bytes):
        metadata = dicom_manager.extract_metadata(sample_dicom_bytes)
        expected_keys = {
            'PatientID', 'StudyDate', 'StudyTime', 'Modality', 'InstitutionName', 'StudyDescription'
        }
        assert isinstance(metadata, dict)
        assert expected_keys.issubset(set(metadata.keys()))

    def test_extract_metadata_value_types(self, dicom_manager, sample_dicom_bytes):
        metadata = dicom_manager.extract_metadata(sample_dicom_bytes)
        for key, value in metadata.items():
            assert value is None or isinstance(value, (str, bytes, int, float)), f"Unexpected type for {key}: {type(value)}"


