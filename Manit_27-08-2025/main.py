import uuid
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import Optional

from db import get_db, engine
from models import Base, Report
from report_generator import trigger_report_generation

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Uptime Report API", description="API for generating store uptime reports")

@app.post("/trigger_report")
def trigger_report(db: Session = Depends(get_db)):
    """Trigger a new uptime report generation."""
    # Generate unique report ID
    report_id = str(uuid.uuid4())
    
    # Create report record
    report = Report(
        report_id=report_id,
        status="Running"
    )
    db.add(report)
    db.commit()
    
    # Start background generation
    trigger_report_generation(report_id)
    
    return {"report_id": report_id}

@app.get("/get_report")
def get_report(report_id: str, db: Session = Depends(get_db)):
    """Get report status or download completed report."""
    # Find the report
    report = db.query(Report).filter(Report.report_id == report_id).first()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    if report.status == "Running":
        return {"status": "Running"}
    
    elif report.status == "Failed":
        return {"status": "Failed", "error": "Report generation failed"}
    
    elif report.status == "Complete":
        # Check if CSV file exists
        if not report.csv_path or not os.path.exists(report.csv_path):
            return {"status": "Failed", "error": "CSV file not found"}
        
        # Return the CSV file
        return FileResponse(
            path=report.csv_path,
            filename=f"uptime_report_{report_id}.csv",
            media_type="text/csv"
        )

@app.get("/")
def root():
    """Root endpoint with API information."""
    return {
        "message": "Uptime Report API",
        "endpoints": {
            "POST /trigger_report": "Start a new report generation",
            "GET /get_report?report_id=<id>": "Get report status or download CSV"
        }
    }

# Import os for file operations
import os
