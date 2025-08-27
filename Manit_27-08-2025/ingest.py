import csv
import os
from datetime import datetime
from sqlalchemy.orm import Session

from db import SessionLocal, engine
from models import Base, Poll, BusinessHours, StoreTimezone
from time_utils import parse_utc_timestamp

def create_tables():
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)

def ingest_store_status(db: Session):
    """Ingest store_status.csv file."""
    csv_path = r"C:\Users\HP\Downloads\store-monitoring-data\store_status.csv"y
    if not os.path.exists(csv_path):
        print(f"Warning: {csv_path} not found")
        return 0
    
    count = 0
    print("Loading store status data (this may take a while for large files)...")
    with open(csv_path, 'r') as file:
        reader = csv.DictReader(file)
        for row in reader:
            try:
                # Parse timestamp - handle the UTC format in your data
                timestamp_str = row['timestamp_utc']
                if timestamp_str.endswith(' UTC'):
                    timestamp_str = timestamp_str.replace(' UTC', 'Z')
                timestamp_utc = parse_utc_timestamp(timestamp_str)
                
                # Create poll record
                poll = Poll(
                    store_id=row['store_id'],
                    timestamp_utc=timestamp_utc,
                    status=row['status']
                )
                db.add(poll)
                count += 1
                
                # Progress indicator for large files
                if count % 10000 == 0:
                    print(f"Processed {count} records...")
                    
            except Exception as e:
                print(f"Error processing store status row: {row}, error: {e}")
    
    db.commit()
    print(f"Inserted {count} store status records")
    return count

def ingest_business_hours(db: Session):
    """Ingest menu_hours.csv file."""
    csv_path = r"C:\Users\HP\Downloads\store-monitoring-data\menu_hours.csv"
    if not os.path.exists(csv_path):
        print(f"Warning: {csv_path} not found")
        return 0
    
    count = 0
    print("Loading business hours data...")
    with open(csv_path, 'r') as file:
        reader = csv.DictReader(file)
        for row in reader:
            try:
                # Parse time strings
                start_time = datetime.strptime(row['start_time_local'], '%H:%M:%S').time()
                end_time = datetime.strptime(row['end_time_local'], '%H:%M:%S').time()
                
                # Create business hours record
                business_hour = BusinessHours(
                    store_id=row['store_id'],
                    day_of_week=int(row['dayOfWeek']),
                    start_time_local=start_time,
                    end_time_local=end_time
                )
                db.add(business_hour)
                count += 1
                
                # Progress indicator
                if count % 1000 == 0:
                    print(f"Processed {count} business hours records...")
                    
            except Exception as e:
                print(f"Error processing business hours row: {row}, error: {e}")
    
    db.commit()
    print(f"Inserted {count} business hours records")
    return count

def ingest_store_timezones(db: Session):
    """Ingest timezones.csv file."""
    csv_path = r"C:\Users\HP\Downloads\store-monitoring-data\timezones.csv"
    if not os.path.exists(csv_path):
        print(f"Warning: {csv_path} not found")
        return 0
    
    count = 0
    print("Loading timezone data...")
    with open(csv_path, 'r') as file:
        reader = csv.DictReader(file)
        for row in reader:
            try:
                # Create timezone record
                timezone = StoreTimezone(
                    store_id=row['store_id'],
                    timezone_str=row['timezone_str']
                )
                db.add(timezone)
                count += 1
                
                # Progress indicator
                if count % 1000 == 0:
                    print(f"Processed {count} timezone records...")
                    
            except Exception as e:
                print(f"Error processing timezone row: {row}, error: {e}")
    
    db.commit()
    print(f"Inserted {count} store timezone records")
    return count

def main():
    """Main ingestion function."""
    print("Starting data ingestion...")
    
    # Create tables
    create_tables()
    print("Database tables created")
    
    # Get database session
    db = SessionLocal()
    
    try:
        # Ingest all CSV files
        status_count = ingest_store_status(db)
        hours_count = ingest_business_hours(db)
        timezone_count = ingest_store_timezones(db)
        
        print(f"\nIngestion complete!")
        print(f"Total records inserted:")
        print(f"  - Store status: {status_count}")
        print(f"  - Business hours: {hours_count}")
        print(f"  - Store timezones: {timezone_count}")
        
        # Show some sample data
        print(f"\nSample data summary:")
        store_count = db.query(Poll.store_id).distinct().count()
        print(f"  - Unique stores: {store_count}")
        
        if store_count > 0:
            max_timestamp = db.query(Poll.timestamp_utc).order_by(Poll.timestamp_utc.desc()).first()
            if max_timestamp:
                print(f"  - Latest timestamp: {max_timestamp[0]}")
        
    except Exception as e:
        print(f"Error during ingestion: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    main()
