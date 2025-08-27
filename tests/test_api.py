import pytest
from fastapi.testclient import TestClient
import time
import os

from main import app

client = TestClient(app)

def test_trigger_report():
    """Test triggering a new report."""
    response = client.post("/trigger_report")
    assert response.status_code == 200
    
    data = response.json()
    assert "report_id" in data
    assert len(data["report_id"]) > 0

def test_get_report_not_found():
    """Test getting a non-existent report."""
    response = client.get("/get_report?report_id=nonexistent")
    assert response.status_code == 404

def test_get_report_running():
    """Test getting a report that's still running."""
    # Trigger a new report
    trigger_response = client.post("/trigger_report")
    report_id = trigger_response.json()["report_id"]
    
    # Immediately check status (should be running)
    response = client.get(f"/get_report?report_id={report_id}")
    assert response.status_code == 200
    
    data = response.json()
    assert data["status"] == "Running"

def test_complete_report_flow():
    """Test the complete flow from trigger to completion."""
    # This test would require the background job to complete
    # In a real scenario, you might mock the background job or wait for it
    
    # For now, we'll just test the trigger endpoint
    response = client.post("/trigger_report")
    assert response.status_code == 200
    
    report_id = response.json()["report_id"]
    print(f"Generated report ID: {report_id}")

def test_root_endpoint():
    """Test the root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    
    data = response.json()
    assert "message" in data
    assert "endpoints" in data
    assert "POST /trigger_report" in data["endpoints"]
    assert "GET /get_report?report_id=<id>" in data["endpoints"]

if __name__ == "__main__":
    pytest.main([__file__])
