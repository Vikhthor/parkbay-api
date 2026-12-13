import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

def get_system_timezone() -> str:
	"""Return the system timezone."""
	return "Africa/Lagos"

def now_datetime_tz(datetime_obj = None) -> datetime.datetime:
    """Return the current datetime in system timezone."""
    if not datetime_obj:
        return datetime.datetime.now(ZoneInfo(get_system_timezone()))
    else:
        if(isinstance(datetime_obj, str)):
            datetime_obj = datetime.datetime.fromisoformat(datetime_obj)
        return datetime_obj.replace(tzinfo=ZoneInfo(get_system_timezone()))