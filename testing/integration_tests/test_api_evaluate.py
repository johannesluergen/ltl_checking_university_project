import pathlib
import pandas as pd
import json

import backend.services.globalstate as globalstate
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
TEST_DIR = pathlib.Path(__file__).parents[1] / "test_files"
ENDPOINT = "/api/evaluate/"

def test_error_msg_on_no_log_uploaded():
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 400
    
def test_error_msg_on_no_column_mapping():
    # simulate a log has been uploaded successfully by reading
    # a test file into current_log
    globalstate.current_log = pd.read_csv(TEST_DIR / "example.csv")
    
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 400
    
    # reset log so tests stay independent
    globalstate.current_log = pd.DataFrame()
    
def test_successful_call():
    # simulate a log has been uploaded successfully by reading
    # a test file into current_log
    globalstate.current_log = pd.read_csv(TEST_DIR / "example.csv")
    
    # provide mapping based on known columns of the test file
    globalstate.log_column_mapping = {
        "case_id" : "caseNumber",
        "activity" : "action",
        "timestamp" : "point_in_time",
        "resource" : "actor"
    }
    
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    
    # assert successful return
    assert response.status_code == 200
    
    # response body has the correct format
    # data should be a JSON-formatted string of a list of Python dicts, so we check
    # by de-stringifying and looping through them
    data = json.loads(data)
    
    for row in data:
        assert set(row.keys()) == {"caseNumber", "Satisfied?"}
    
    # the example csv should only contain nine unique case_ids
    assert len(data) == 9
    
    # clean up
    globalstate.current_log = pd.DataFrame()
    globalstate.log_column_mapping = {}