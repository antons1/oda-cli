import json
from datetime import date, datetime


def output(data):
    """Print data as JSON to stdout."""
    print(json.dumps(data, indent=2, default=_serializer))


def _serializer(obj):
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(f"Not JSON serializable: {type(obj)}")
