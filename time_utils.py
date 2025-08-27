from datetime import datetime, time, timedelta, date
from typing import List, Tuple
import pytz
from dateutil import parser

def parse_utc_timestamp(timestamp_str: str) -> datetime:
    """Parse UTC timestamp string to datetime object."""
    dt = parser.parse(timestamp_str)
    if dt.tzinfo is None:
        dt = pytz.UTC.localize(dt)
    return dt

def get_store_timezone(store_id: str, db_session, default_timezone: str = "America/Chicago") -> str:
    """Get timezone for a store, defaulting to America/Chicago if not found."""
    timezone_record = db_session.query(StoreTimezone).filter(StoreTimezone.store_id == store_id).first()
    return timezone_record.timezone_str if timezone_record else default_timezone

def get_business_hours_for_store(store_id: str, db_session) -> List[Tuple[int, time, time]]:
    """Get business hours for a store. Returns empty list if 24x7."""
    hours = db_session.query(BusinessHours).filter(BusinessHours.store_id == store_id).all()
    return [(h.day_of_week, h.start_time_local, h.end_time_local) for h in hours]

def convert_local_to_utc(local_date: date, local_time: time, timezone_str: str) -> datetime:
    """Convert local date/time to UTC datetime."""
    tz = pytz.timezone(timezone_str)
    local_dt = datetime.combine(local_date, local_time)
    local_dt = tz.localize(local_dt)
    return local_dt.astimezone(pytz.UTC)

def split_cross_midnight_interval(day_of_week: int, start_time: time, end_time: time) -> List[Tuple[int, time, time]]:
    """Split cross-midnight business hours into two intervals."""
    if start_time < end_time:
        # Normal interval within same day
        return [(day_of_week, start_time, end_time)]
    else:
        # Cross-midnight interval
        next_day = (day_of_week + 1) % 7
        return [
            (day_of_week, start_time, time(23, 59, 59)),
            (next_day, time(0, 0, 0), end_time)
        ]

def get_business_intervals_for_date(target_date: date, business_hours: List[Tuple[int, time, time]], timezone_str: str) -> List[Tuple[datetime, datetime]]:
    """Get UTC business intervals for a specific date."""
    intervals = []
    day_of_week = target_date.weekday()
    
    for bh_day, bh_start, bh_end in business_hours:
        if bh_day == day_of_week:
            # Handle cross-midnight intervals
            split_intervals = split_cross_midnight_interval(bh_day, bh_start, bh_end)
            
            for split_day, split_start, split_end in split_intervals:
                if split_day == day_of_week:
                    # Convert to UTC
                    start_utc = convert_local_to_utc(target_date, split_start, timezone_str)
                    end_utc = convert_local_to_utc(target_date, split_end, timezone_str)
                    intervals.append((start_utc, end_utc))
    
    return intervals

def get_business_intervals_for_window(window_start: datetime, window_end: datetime, business_hours: List[Tuple[int, time, time]], timezone_str: str) -> List[Tuple[datetime, datetime]]:
    """Get all business intervals that overlap with the given time window."""
    intervals = []
    current_date = window_start.date()
    end_date = window_end.date()
    
    while current_date <= end_date:
        date_intervals = get_business_intervals_for_date(current_date, business_hours, timezone_str)
        
        for interval_start, interval_end in date_intervals:
            # Intersect with window
            intersection_start = max(interval_start, window_start)
            intersection_end = min(interval_end, window_end)
            
            if intersection_start < intersection_end:
                intervals.append((intersection_start, intersection_end))
        
        current_date += timedelta(days=1)
    
    return intervals

# Import models for type hints
from models import StoreTimezone, BusinessHours
