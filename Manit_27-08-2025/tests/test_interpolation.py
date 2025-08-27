import pytest
from datetime import datetime, time, timedelta
from unittest.mock import Mock

from report_generator import get_polls_for_interval, compute_interval_uptime_downtime
from time_utils import get_business_intervals_for_window

class MockPoll:
    def __init__(self, timestamp, status):
        self.timestamp_utc = timestamp
        self.status = status

def test_no_polls_treat_as_inactive():
    """Test that stores with no polls are treated as inactive."""
    mock_session = Mock()
    mock_session.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    mock_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
    
    interval_start = datetime(2025, 8, 27, 9, 0, 0)
    interval_end = datetime(2025, 8, 27, 17, 0, 0)
    
    timeline = get_polls_for_interval("S1", interval_start, interval_end, mock_session)
    
    assert len(timeline) == 2
    assert timeline[0] == (interval_start, 'inactive')
    assert timeline[1] == (interval_end, 'inactive')

def test_carry_back_earliest_poll():
    """Test carrying back the earliest poll inside the interval."""
    mock_session = Mock()
    mock_session.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    
    # Mock polls inside interval
    polls_inside = [
        MockPoll(datetime(2025, 8, 27, 10, 14, 0), 'active'),
        MockPoll(datetime(2025, 8, 27, 11, 15, 0), 'inactive')
    ]
    mock_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = polls_inside
    
    interval_start = datetime(2025, 8, 27, 9, 0, 0)
    interval_end = datetime(2025, 8, 27, 12, 0, 0)
    
    timeline = get_polls_for_interval("S1", interval_start, interval_end, mock_session)
    
    assert len(timeline) == 4
    assert timeline[0] == (interval_start, 'active')  # Carried back
    assert timeline[1] == (datetime(2025, 8, 27, 10, 14, 0), 'active')
    assert timeline[2] == (datetime(2025, 8, 27, 11, 15, 0), 'inactive')
    assert timeline[3] == (interval_end, 'inactive')  # Last known status

def test_cross_midnight_business_hours():
    """Test business hours that cross midnight."""
    business_hours = [(2, time(22, 0, 0), time(2, 0, 0))]  # Wed 22:00 to Thu 02:00
    
    # Test for Wednesday
    wednesday = datetime(2025, 8, 27, 0, 0, 0)  # Wednesday
    intervals = get_business_intervals_for_window(
        wednesday, 
        wednesday + timedelta(days=1), 
        business_hours, 
        "America/New_York"
    )
    
    # Should have one interval from 22:00 to 23:59:59
    assert len(intervals) == 1
    start, end = intervals[0]
    assert start.hour == 22
    assert end.hour == 23 and end.minute == 59

def test_uptime_downtime_calculation():
    """Test uptime/downtime calculation with step/hold interpolation."""
    mock_session = Mock()
    
    # Mock timeline: 9:00-10:14 active, 10:14-11:15 active, 11:15-12:00 inactive
    def mock_get_polls_for_interval(store_id, start, end, session):
        return [
            (datetime(2025, 8, 27, 9, 0, 0), 'active'),
            (datetime(2025, 8, 27, 10, 14, 0), 'active'),
            (datetime(2025, 8, 27, 11, 15, 0), 'inactive'),
            (datetime(2025, 8, 27, 12, 0, 0), 'inactive')
        ]
    
    # Patch the function
    import report_generator
    original_func = report_generator.get_polls_for_interval
    report_generator.get_polls_for_interval = mock_get_polls_for_interval
    
    try:
        interval_start = datetime(2025, 8, 27, 9, 0, 0)
        interval_end = datetime(2025, 8, 27, 12, 0, 0)
        
        uptime, downtime = compute_interval_uptime_downtime("S1", interval_start, interval_end, mock_session)
        
        # Expected calculations:
        # 9:00-10:14 = 1h 14m = 74 minutes uptime
        # 10:14-11:15 = 1h 1m = 61 minutes uptime  
        # 11:15-12:00 = 45 minutes downtime
        # Total: 135 minutes uptime, 45 minutes downtime
        
        expected_uptime = timedelta(minutes=135)
        expected_downtime = timedelta(minutes=45)
        
        assert uptime == expected_uptime
        assert downtime == expected_downtime
        
    finally:
        # Restore original function
        report_generator.get_polls_for_interval = original_func

if __name__ == "__main__":
    pytest.main([__file__])
