from sqlalchemy import Column, Integer, String, DateTime, Time, Index
from sqlalchemy.sql import func
from db import Base

class Poll(Base):
    __tablename__ = "polls"
    
    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(String, index=True, nullable=False)
    timestamp_utc = Column(DateTime, nullable=False)
    status = Column(String, nullable=False)  # 'active' or 'inactive'
    
    __table_args__ = (
        Index('idx_store_timestamp', 'store_id', 'timestamp_utc'),
    )

class BusinessHours(Base):
    __tablename__ = "business_hours"
    
    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(String, index=True, nullable=False)
    day_of_week = Column(Integer, nullable=False)  # 0=Monday, 6=Sunday
    start_time_local = Column(Time, nullable=False)
    end_time_local = Column(Time, nullable=False)

class StoreTimezone(Base):
    __tablename__ = "store_timezones"
    
    store_id = Column(String, primary_key=True, index=True)
    timezone_str = Column(String, nullable=False)

class Report(Base):
    __tablename__ = "reports"
    
    report_id = Column(String, primary_key=True, index=True)
    status = Column(String, nullable=False)  # 'Running', 'Complete', 'Failed'
    csv_path = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now())
    completed_at = Column(DateTime, nullable=True)
