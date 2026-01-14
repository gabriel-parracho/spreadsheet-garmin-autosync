"""
Workout DSL Parser - Converts workout structure strings to Garmin API format.

DSL Syntax:
- Separator: `+` separates blocks (e.g., `10' Aq + 5km Z2`)
- Repeats: `Nx` denotes loops. Inside loops, `/` separates Work/Rest (e.g., `6x 400m Z5 / 1' Rec`)
- Keywords: aq, warmup (Warmup), des, cool (Cooldown), rec, rest, trote, caminhada (Recovery)
- Targets: Z1-Z5 (Heart Rate Zones), MM:SS (Pace in min/km)
"""
import re
from datetime import datetime
from typing import Optional


# Heart Rate Zone mappings (typical 5-zone system)
HR_ZONES = {
    "Z1": {"zoneNumber": 1},
    "Z2": {"zoneNumber": 2},
    "Z3": {"zoneNumber": 3},
    "Z4": {"zoneNumber": 4},
    "Z5": {"zoneNumber": 5},
}

# Step type keywords
WARMUP_KEYWORDS = {"aq", "warmup", "aquecimento"}
COOLDOWN_KEYWORDS = {"des", "cool", "cooldown", "desaquecimento"}
RECOVERY_KEYWORDS = {"rec", "rest", "trote", "caminhada", "recovery"}


def validate_date(date_str: str) -> datetime:
    """
    Validate date string is in ISO 8601 format (YYYY-MM-DD).
    
    Args:
        date_str: Date string to validate
        
    Returns:
        datetime: Parsed datetime object
        
    Raises:
        ValueError: If date format is invalid
    """
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d")
    except ValueError:
        raise ValueError(
            f"Invalid date format: '{date_str}'. Expected YYYY-MM-DD (ISO 8601)."
        )


def pace_to_speed(pace_str: str) -> float:
    """
    Convert pace (min:sec per km) to speed (meters per second).
    
    Args:
        pace_str: Pace in MM:SS format (e.g., "5:00" for 5 min/km)
        
    Returns:
        float: Speed in meters per second
        
    Example:
        "5:00" (5 min/km) -> 3.33 m/s (1000m / 300s)
    """
    parts = pace_str.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid pace format: '{pace_str}'. Expected MM:SS.")
    
    try:
        minutes = int(parts[0])
        seconds = int(parts[1])
    except ValueError:
        raise ValueError(f"Invalid pace format: '{pace_str}'. Expected MM:SS with numbers.")
    
    total_seconds = minutes * 60 + seconds
    if total_seconds <= 0:
        raise ValueError(f"Pace must be positive: '{pace_str}'")
    
    # 1 km = 1000 meters, pace is time per km
    speed_mps = 1000.0 / total_seconds
    return round(speed_mps, 2)


def parse_duration(value: str) -> dict:
    """
    Parse duration value (e.g., "10'" for 10 minutes, "30\"" for 30 seconds).
    
    Args:
        value: Duration string
        
    Returns:
        dict: Garmin API duration target
        
    Raises:
        ValueError: If no valid duration pattern is found
    """
    value = value.strip()
    
    # Check for minutes with apostrophe (e.g., "10'")
    min_apostrophe = re.search(r"(\d+(?:\.\d+)?)\s*'", value)
    if min_apostrophe:
        seconds = float(min_apostrophe.group(1)) * 60
        return {
            "endCondition": {
                "conditionTypeKey": "time",
                "conditionTypeId": 2
            },
            "endConditionValue": int(seconds)
        }
    
    # Check for explicit "min" keyword (e.g., "10min", "10 min")
    min_keyword = re.search(r"(\d+(?:\.\d+)?)\s*min", value, re.IGNORECASE)
    if min_keyword:
        seconds = float(min_keyword.group(1)) * 60
        return {
            "endCondition": {
                "conditionTypeKey": "time",
                "conditionTypeId": 2
            },
            "endConditionValue": int(seconds)
        }
    
    # Check for seconds with quote (e.g., '30"')
    sec_quote = re.search(r"(\d+(?:\.\d+)?)\s*\"", value)
    if sec_quote:
        return {
            "endCondition": {
                "conditionTypeKey": "time",
                "conditionTypeId": 2
            },
            "endConditionValue": int(float(sec_quote.group(1)))
        }
    
    # Check for explicit "sec" or "s" keyword (but not followed by other letters)
    sec_keyword = re.search(r"(\d+(?:\.\d+)?)\s*(?:sec|s)(?![a-zA-Z])", value, re.IGNORECASE)
    if sec_keyword:
        return {
            "endCondition": {
                "conditionTypeKey": "time",
                "conditionTypeId": 2
            },
            "endConditionValue": int(float(sec_keyword.group(1)))
        }
    
    raise ValueError(f"Could not parse duration: '{value}'")


def parse_distance(value: str) -> dict:
    """
    Parse distance value (e.g., "5km", "400m").
    
    Args:
        value: Distance string
        
    Returns:
        dict: Garmin API distance target
    """
    value = value.strip().lower()
    
    # Check for kilometers
    km_match = re.search(r"(\d+(?:\.\d+)?)\s*km", value)
    if km_match:
        meters = float(km_match.group(1)) * 1000
        return {
            "endCondition": {
                "conditionTypeKey": "distance",
                "conditionTypeId": 3
            },
            "endConditionValue": int(meters)
        }
    
    # Check for meters
    m_match = re.search(r"(\d+(?:\.\d+)?)\s*m(?!in)", value)
    if m_match:
        meters = float(m_match.group(1))
        return {
            "endCondition": {
                "conditionTypeKey": "distance",
                "conditionTypeId": 3
            },
            "endConditionValue": int(meters)
        }
    
    raise ValueError(f"Could not parse distance: '{value}'")


def parse_target(block: str) -> Optional[dict]:
    """
    Parse target (HR zone or pace) from a block.
    
    Args:
        block: Workout block string
        
    Returns:
        dict or None: Target specification for Garmin API
    """
    block_upper = block.upper()
    
    # Check for HR zones (Z1-Z5)
    for zone, zone_data in HR_ZONES.items():
        if zone in block_upper:
            return {
                "targetType": {
                    "workoutTargetTypeKey": "heart.rate.zone",
                    "workoutTargetTypeId": 4
                },
                "targetValueOne": 0,
                "targetValueTwo": 0,
                "zoneNumber": zone_data["zoneNumber"]
            }
    
    # Check for pace (MM:SS format, possibly with @)
    pace_match = re.search(r"@?\s*(\d{1,2}:\d{2})", block)
    if pace_match:
        speed = pace_to_speed(pace_match.group(1))
        # Garmin expects speed range, we use ±5% tolerance
        speed_low = round(speed * 0.95, 2)
        speed_high = round(speed * 1.05, 2)
        return {
            "targetType": {
                "workoutTargetTypeKey": "speed.zone",
                "workoutTargetTypeId": 6
            },
            "targetValueOne": speed_low,
            "targetValueTwo": speed_high
        }
    
    return None


def determine_step_type(block: str) -> dict:
    """
    Determine the step type based on keywords in the block.
    
    Args:
        block: Workout block string
        
    Returns:
        dict: Step type specification for Garmin API
    """
    block_lower = block.lower()
    
    # Check for warmup
    for kw in WARMUP_KEYWORDS:
        if kw in block_lower:
            return {
                "stepTypeKey": "warmup",
                "stepTypeId": 1
            }
    
    # Check for cooldown
    for kw in COOLDOWN_KEYWORDS:
        if kw in block_lower:
            return {
                "stepTypeKey": "cooldown",
                "stepTypeId": 2
            }
    
    # Check for recovery
    for kw in RECOVERY_KEYWORDS:
        if kw in block_lower:
            return {
                "stepTypeKey": "recovery",
                "stepTypeId": 4
            }
    
    # Default: interval/run
    return {
        "stepTypeKey": "interval",
        "stepTypeId": 3
    }


def parse_single_step(block: str, step_order: int) -> dict:
    """
    Parse a single workout step (non-repeat block).
    
    Args:
        block: Single workout block string
        step_order: Order of this step in the workout
        
    Returns:
        dict: Garmin API step specification
    """
    block = block.strip()
    step_type = determine_step_type(block)
    
    # Try to parse duration or distance
    try:
        end_condition = parse_duration(block)
    except ValueError:
        try:
            end_condition = parse_distance(block)
        except ValueError:
            # Default: lap button (open)
            end_condition = {
                "endCondition": {
                    "conditionTypeKey": "lap.button",
                    "conditionTypeId": 1
                },
                "endConditionValue": None
            }
    
    # Parse target
    target = parse_target(block)
    
    step = {
        "type": "ExecutableStepDTO",
        "stepOrder": step_order,
        "stepType": step_type,
        **end_condition
    }
    
    if target:
        step.update(target)
    else:
        step["targetType"] = {
            "workoutTargetTypeKey": "no.target",
            "workoutTargetTypeId": 1
        }
        step["targetValueOne"] = None
        step["targetValueTwo"] = None
    
    return step


def parse_repeat_block(block: str, step_order: int) -> tuple[dict, int]:
    """
    Parse a repeat block (e.g., "6x 400m Z5 / 1' Rec").
    
    Args:
        block: Repeat block string
        step_order: Starting order for this repeat group
        
    Returns:
        tuple: (Repeat step dict, next step order)
    """
    block = block.strip()
    
    # Extract repeat count
    repeat_match = re.match(r"(\d+)\s*x\s*(.+)", block, re.IGNORECASE)
    if not repeat_match:
        raise ValueError(f"Invalid repeat format: '{block}'")
    
    repeat_count = int(repeat_match.group(1))
    inner_content = repeat_match.group(2).strip()
    
    # Split by "/" to get work/rest parts
    parts = [p.strip() for p in inner_content.split("/")]
    
    child_steps = []
    current_order = step_order + 1
    
    for i, part in enumerate(parts):
        if not part:
            continue
        
        child_step = parse_single_step(part, current_order)
        
        # If it's the second part (rest), mark as recovery unless otherwise specified
        if i > 0 and child_step["stepType"]["stepTypeKey"] == "interval":
            child_step["stepType"] = {
                "stepTypeKey": "recovery",
                "stepTypeId": 4
            }
        
        child_steps.append(child_step)
        current_order += 1
    
    repeat_step = {
        "type": "RepeatGroupDTO",
        "stepOrder": step_order,
        "stepType": {
            "stepTypeKey": "repeat",
            "stepTypeId": 6
        },
        "numberOfIterations": repeat_count,
        "workoutSteps": child_steps
    }
    
    return repeat_step, current_order


def parse_structure(structure: str) -> list[dict]:
    """
    Parse the complete workout structure string into Garmin API steps.
    
    Args:
        structure: Full workout structure string (DSL)
        
    Returns:
        list: List of workout steps for Garmin API
    """
    if not structure or not structure.strip():
        return []
    
    # Split by "+" separator
    blocks = [b.strip() for b in structure.split("+")]
    
    steps = []
    step_order = 1
    
    for block in blocks:
        if not block:
            continue
        
        # Check if it's a repeat block (contains "x" pattern like "6x")
        if re.match(r"^\d+\s*x\s*", block, re.IGNORECASE):
            repeat_step, step_order = parse_repeat_block(block, step_order)
            steps.append(repeat_step)
        else:
            step = parse_single_step(block, step_order)
            steps.append(step)
            step_order += 1
    
    return steps


def structure_to_garmin_workout(name: str, structure: str) -> dict:
    """
    Convert workout name and structure to complete Garmin API workout payload.
    
    Args:
        name: Workout name
        structure: Workout structure DSL string
        
    Returns:
        dict: Complete Garmin API workout payload
    """
    steps = parse_structure(structure)
    
    return {
        "workoutName": name,
        "workoutSegments": [
            {
                "segmentOrder": 1,
                "sportType": {
                    "sportTypeKey": "running",
                    "sportTypeId": 1
                },
                "workoutSteps": steps
            }
        ],
        "sportType": {
            "sportTypeKey": "running",
            "sportTypeId": 1
        }
    }


def summarize_structure(structure: str) -> str:
    """
    Generate a human-readable summary of the workout structure.
    
    Args:
        structure: Workout structure DSL string
        
    Returns:
        str: Human-readable summary
    """
    if not structure or not structure.strip():
        return "Empty"
    
    blocks = [b.strip() for b in structure.split("+")]
    summaries = []
    
    for block in blocks:
        if not block:
            continue
        
        block_lower = block.lower()
        
        # Check for repeat
        repeat_match = re.match(r"(\d+)\s*x\s*(.+)", block, re.IGNORECASE)
        if repeat_match:
            count = repeat_match.group(1)
            inner = repeat_match.group(2)
            if "/" in inner:
                summaries.append(f"{count}x(Interval/Rest)")
            else:
                summaries.append(f"{count}x(Interval)")
            continue
        
        # Check for warmup/cooldown/recovery
        for kw in WARMUP_KEYWORDS:
            if kw in block_lower:
                summaries.append("Warmup")
                break
        else:
            for kw in COOLDOWN_KEYWORDS:
                if kw in block_lower:
                    summaries.append("Cool")
                    break
            else:
                for kw in RECOVERY_KEYWORDS:
                    if kw in block_lower:
                        summaries.append("Recovery")
                        break
                else:
                    # Try to extract what kind of run it is
                    if re.search(r"z[1-5]", block_lower):
                        zone = re.search(r"z([1-5])", block_lower).group(0).upper()
                        summaries.append(f"Run({zone})")
                    elif re.search(r"\d+:\d+", block):
                        summaries.append("Run(Pace)")
                    else:
                        summaries.append("Run")
    
    return " + ".join(summaries) if summaries else "Unknown"
