import csv
import os
import threading
from datetime import datetime, timedelta
from typing import List, Tuple, Dict
from sqlalchemy.orm import Session
import pandas as pd

from models import Poll, BusinessHours, StoreTimezone, Report
from time_utils import (
    get_store_timezone, get_business_hours_for_store, 
    get_business_intervals_for_window, parse_utc_timestamp
)

def get_max_timestamp(db_session: Session) -> datetime:
    """Get the maximum timestamp from all polls to use as 'now'."""
    max_poll = db_session.query(Poll).order_by(Poll.timestamp_utc.desc()).first()
    if not max_poll:
        raise ValueError("No polls found in database")
    return max_poll.timestamp_utc

def get_polls_for_interval(store_id: str, interval_start: datetime, interval_end: datetime, db_session: Session) -> List[Poll]:
    """Get polls relevant for interpolation within an interval."""
    # Get latest poll before interval start
    latest_before = db_session.query(Poll).filter(
        Poll.store_id == store_id,
        Poll.timestamp_utc <= interval_start
    ).order_by(Poll.timestamp_utc.desc()).first()
    
    # Get all polls within interval
    polls_inside = db_session.query(Poll).filter(
        Poll.store_id == store_id,
        Poll.timestamp_utc > interval_start,
        Poll.timestamp_utc < interval_end
    ).order_by(Poll.timestamp_utc).all()
    
    # Get earliest poll after interval end
    earliest_after = db_session.query(Poll).filter(
        Poll.store_id == store_id,
        Poll.timestamp_utc >= interval_end
    ).order_by(Poll.timestamp_utc).first()
    
    # Build timeline points
    timeline = []
    
    # Add initial state
    if latest_before:
        timeline.append((interval_start, latest_before.status))
    elif polls_inside:
        # Carry back the earliest poll inside
        timeline.append((interval_start, polls_inside[0].status))
    elif earliest_after:
        # Carry back the earliest poll after
        timeline.append((interval_start, earliest_after.status))
    else:
        # No polls at all - treat as inactive
        timeline.append((interval_start, 'inactive'))
    
    # Add all polls inside the interval
    for poll in polls_inside:
        timeline.append((poll.timestamp_utc, poll.status))
    
    # Add final state
    if polls_inside:
        timeline.append((interval_end, polls_inside[-1].status))
    elif latest_before:
        timeline.append((interval_end, latest_before.status))
    elif earliest_after:
        timeline.append((interval_end, earliest_after.status))
    else:
        timeline.append((interval_end, 'inactive'))
    
    return timeline

def compute_interval_uptime_downtime(store_id: str, interval_start: datetime, interval_end: datetime, db_session: Session) -> Tuple[timedelta, timedelta]:
    """Compute uptime and downtime for a specific business interval using step/hold interpolation."""
    timeline = get_polls_for_interval(store_id, interval_start, interval_end, db_session)
    
    uptime = timedelta()
    downtime = timedelta()
    
    # Process timeline pieces
    for i in range(len(timeline) - 1):
        piece_start, status = timeline[i]
        piece_end = timeline[i + 1][0]
        
        piece_duration = piece_end - piece_start
        
        if status == 'active':
            uptime += piece_duration
        else:
            downtime += piece_duration
    
    return uptime, downtime

def compute_store_metrics(store_id: str, now: datetime, db_session: Session) -> Dict[str, float]:
    """Compute uptime/downtime metrics for a store across all time windows."""
    # Get store configuration
    timezone_str = get_store_timezone(store_id, db_session)
    business_hours = get_business_hours_for_store(store_id, db_session)
    
    # Define time windows
    last_hour_start = now - timedelta(hours=1)
    last_day_start = now - timedelta(days=1)
    last_week_start = now - timedelta(days=7)
    
    # Initialize metrics
    metrics = {
        'uptime_last_hour': timedelta(),
        'downtime_last_hour': timedelta(),
        'uptime_last_day': timedelta(),
        'downtime_last_day': timedelta(),
        'uptime_last_week': timedelta(),
        'downtime_last_week': timedelta()
    }
    
    # Process each time window
    windows = [
        ('last_hour', last_hour_start, now),
        ('last_day', last_day_start, now),
        ('last_week', last_week_start, now)
    ]
    
    for window_name, window_start, window_end in windows:
        if business_hours:
            # Get business intervals for this window
            intervals = get_business_intervals_for_window(window_start, window_end, business_hours, timezone_str)
            
            for interval_start, interval_end in intervals:
                uptime, downtime = compute_interval_uptime_downtime(store_id, interval_start, interval_end, db_session)
                metrics[f'uptime_{window_name}'] += uptime
                metrics[f'downtime_{window_name}'] += downtime
        else:
            # 24x7 store - use full window
            uptime, downtime = compute_interval_uptime_downtime(store_id, window_start, window_end, db_session)
            metrics[f'uptime_{window_name}'] += uptime
            metrics[f'downtime_{window_name}'] += downtime
    
    # Convert to final units
    result = {}
    for key, value in metrics.items():
        if 'last_hour' in key:
            # Convert to minutes
            result[key] = int(value.total_seconds() / 60)
        else:
            # Convert to hours with 2 decimal places
            result[key] = round(value.total_seconds() / 3600, 2)
    
    return result

def generate_report_csv(report_id: str, db_session: Session) -> str:
    """Generate the uptime report CSV and return the file path."""
    # Get all unique stores
    stores = db_session.query(Poll.store_id).distinct().all()
    store_ids = [store[0] for store in stores]
    
    # Get 'now' timestamp
    now = get_max_timestamp(db_session)
    
    # Create reports directory if it doesn't exist
    os.makedirs('reports', exist_ok=True)
    
    # Generate CSV
    csv_path = f'reports/{report_id}.csv'
    with open(csv_path, 'w', newline='') as csvfile:
        fieldnames = [
            'store_id',
            'uptime_last_hour(in minutes)',
            'uptime_last_day(in hours)',
            'uptime_last_week(in hours)',
            'downtime_last_hour(in minutes)',
            'downtime_last_day(in hours)',
            'downtime_last_week(in hours)'
        ]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        
        for store_id in store_ids:
            try:
                metrics = compute_store_metrics(store_id, now, db_session)
                row = {
                    'store_id': store_id,
                    'uptime_last_hour(in minutes)': metrics['uptime_last_hour'],
                    'uptime_last_day(in hours)': metrics['uptime_last_day'],
                    'uptime_last_week(in hours)': metrics['uptime_last_week'],
                    'downtime_last_hour(in minutes)': metrics['downtime_last_hour'],
                    'downtime_last_day(in hours)': metrics['downtime_last_day'],
                    'downtime_last_week(in hours)': metrics['downtime_last_week']
                }
                writer.writerow(row)
            except Exception as e:
                print(f"Error processing store {store_id}: {e}")
                # Write row with zeros for failed stores
                row = {
                    'store_id': store_id,
                    'uptime_last_hour(in minutes)': 0,
                    'uptime_last_day(in hours)': 0.0,
                    'uptime_last_week(in hours)': 0.0,
                    'downtime_last_hour(in minutes)': 0,
                    'downtime_last_day(in hours)': 0.0,
                    'downtime_last_week(in hours)': 0.0
                }
                writer.writerow(row)
    
    return csv_path

def run_report_generation(report_id: str):
    """Background function to generate the report."""
    from db import SessionLocal
    
    db = SessionLocal()
    try:
        # Update status to Running
        report = db.query(Report).filter(Report.report_id == report_id).first()
        if report:
            report.status = 'Running'
            db.commit()
        
        # Generate the report
        csv_path = generate_report_csv(report_id, db)
        
        # Update status to Complete
        report = db.query(Report).filter(Report.report_id == report_id).first()
        if report:
            report.status = 'Complete'
            report.csv_path = csv_path
            report.completed_at = datetime.utcnow()
            db.commit()
            
    except Exception as e:
        # Update status to Failed
        report = db.query(Report).filter(Report.report_id == report_id).first()
        if report:
            report.status = 'Failed'
            db.commit()
        print(f"Error generating report {report_id}: {e}")
    finally:
        db.close()

def trigger_report_generation(report_id: str):
    """Start background thread to generate report."""
    thread = threading.Thread(target=run_report_generation, args=(report_id,))
    thread.daemon = True
    thread.start()
