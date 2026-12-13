import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

def get_system_timezone() -> str:
	"""Return the system timezone."""
	return "Africa/Lagos"

def now_datetime_tz() -> datetime.datetime:
	"""Return the current datetime in system timezone."""
	return datetime.datetime.now(ZoneInfo(get_system_timezone()))