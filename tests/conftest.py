import pytest
from ped.ontology_loader import load_kb

@pytest.fixture(scope="session")
def kb():
    return load_kb()

@pytest.fixture
def store(tmp_path):
    from ped.storage import LearnerStore
    return LearnerStore(tmp_path)
