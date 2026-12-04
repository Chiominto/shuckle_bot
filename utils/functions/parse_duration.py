import re
from datetime import timedelta


MIN_DURATION_SECONDS = 60
MAX_DURATION_SECONDS = 2 * 60 * 60


def parse_duration(duration_str: str) -> tuple[str, int]:
    """Parse a jail duration from one minute through two hours."""
    normalized_input = duration_str.lower().replace(" ", "")
    match = re.fullmatch(
        r"(?:(\d+)h(?:ours?)?)?(?:(\d+)m(?:in(?:ute)?s?)?)?",
        normalized_input,
    )
    if not match or not any(match.groups()):
        raise ValueError(
            "Invalid format. Examples: `1m`, `30 minutes`, `1h`, `1h30m`."
        )

    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    total_seconds = int(timedelta(hours=hours, minutes=minutes).total_seconds())

    if total_seconds < MIN_DURATION_SECONDS:
        raise ValueError("Minimum duration is **1 minute**.")
    if total_seconds > MAX_DURATION_SECONDS:
        raise ValueError("Maximum duration is **2 hours**.")

    total_minutes = total_seconds // 60
    normalized_parts = []
    normalized_hours, remaining_minutes = divmod(total_minutes, 60)
    if normalized_hours:
        normalized_parts.append(
            f"{normalized_hours} hour{'s' if normalized_hours != 1 else ''}"
        )
    if remaining_minutes:
        normalized_parts.append(
            f"{remaining_minutes} minute{'s' if remaining_minutes != 1 else ''}"
        )

    return " ".join(normalized_parts), total_seconds
