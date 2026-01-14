"""
Unit tests for the workout DSL parser.

Run with: pytest tests/test_parser.py -v
"""
import pytest
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from parser import (
    validate_date,
    pace_to_speed,
    parse_duration,
    parse_distance,
    parse_target,
    determine_step_type,
    parse_single_step,
    parse_repeat_block,
    parse_structure,
    structure_to_garmin_workout,
    summarize_structure,
)


class TestValidateDate:
    """Tests for date validation."""
    
    def test_valid_date(self):
        """Valid ISO 8601 date should be parsed."""
        result = validate_date("2024-12-25")
        assert result.year == 2024
        assert result.month == 12
        assert result.day == 25
    
    def test_valid_date_with_whitespace(self):
        """Whitespace should be trimmed."""
        result = validate_date("  2024-01-15  ")
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
    
    def test_invalid_format_dmy(self):
        """DD-MM-YYYY should be rejected."""
        with pytest.raises(ValueError) as exc:
            validate_date("25-12-2024")
        assert "Invalid date format" in str(exc.value)
    
    def test_invalid_format_slash(self):
        """Slash-separated dates should be rejected."""
        with pytest.raises(ValueError) as exc:
            validate_date("2024/12/25")
        assert "Invalid date format" in str(exc.value)
    
    def test_invalid_date_values(self):
        """Invalid month/day values should be rejected."""
        with pytest.raises(ValueError):
            validate_date("2024-13-25")  # Invalid month
    
    def test_empty_string(self):
        """Empty string should be rejected."""
        with pytest.raises(ValueError):
            validate_date("")


class TestPaceToSpeed:
    """Tests for pace to speed conversion."""
    
    def test_5min_pace(self):
        """5:00 min/km = 3.33 m/s (1000m / 300s)."""
        result = pace_to_speed("5:00")
        assert result == 3.33
    
    def test_4min_pace(self):
        """4:00 min/km = 4.17 m/s (1000m / 240s)."""
        result = pace_to_speed("4:00")
        assert result == 4.17
    
    def test_6min_pace(self):
        """6:00 min/km = 2.78 m/s (1000m / 360s)."""
        result = pace_to_speed("6:00")
        assert result == 2.78
    
    def test_530_pace(self):
        """5:30 min/km = 3.03 m/s (1000m / 330s)."""
        result = pace_to_speed("5:30")
        assert result == 3.03
    
    def test_pace_with_whitespace(self):
        """Pace with whitespace should be handled."""
        result = pace_to_speed("  5:00  ")
        assert result == 3.33
    
    def test_invalid_pace_format(self):
        """Invalid pace format should raise error."""
        with pytest.raises(ValueError) as exc:
            pace_to_speed("500")
        assert "Invalid pace format" in str(exc.value)
    
    def test_invalid_pace_letters(self):
        """Non-numeric pace should raise error."""
        with pytest.raises(ValueError):
            pace_to_speed("a:bc")
    
    def test_zero_pace(self):
        """Zero pace should raise error."""
        with pytest.raises(ValueError) as exc:
            pace_to_speed("0:00")
        assert "Pace must be positive" in str(exc.value)


class TestParseDuration:
    """Tests for duration parsing."""
    
    def test_minutes_apostrophe(self):
        """10' should be 600 seconds."""
        result = parse_duration("10'")
        assert result["endCondition"]["conditionTypeKey"] == "time"
        assert result["endConditionValue"] == 600
    
    def test_minutes_word(self):
        """10min should be 600 seconds."""
        result = parse_duration("10min")
        assert result["endConditionValue"] == 600
    
    def test_seconds(self):
        """30\" should be 30 seconds."""
        result = parse_duration('30"')
        assert result["endConditionValue"] == 30
    
    def test_decimal_minutes(self):
        """1.5' should be 90 seconds."""
        result = parse_duration("1.5'")
        assert result["endConditionValue"] == 90


class TestParseDistance:
    """Tests for distance parsing."""
    
    def test_kilometers(self):
        """5km should be 5000 meters."""
        result = parse_distance("5km")
        assert result["endCondition"]["conditionTypeKey"] == "distance"
        assert result["endConditionValue"] == 5000
    
    def test_meters(self):
        """400m should be 400 meters."""
        result = parse_distance("400m")
        assert result["endConditionValue"] == 400
    
    def test_decimal_kilometers(self):
        """1.5km should be 1500 meters."""
        result = parse_distance("1.5km")
        assert result["endConditionValue"] == 1500
    
    def test_meters_not_minutes(self):
        """m should not be confused with min."""
        result = parse_distance("200m")
        assert result["endConditionValue"] == 200


class TestParseTarget:
    """Tests for target (HR zone and pace) parsing."""
    
    def test_zone1(self):
        """Z1 should be heart rate zone 1."""
        result = parse_target("10' Z1")
        assert result["targetType"]["workoutTargetTypeKey"] == "heart.rate.zone"
        assert result["zoneNumber"] == 1
    
    def test_zone5(self):
        """Z5 should be heart rate zone 5."""
        result = parse_target("400m Z5")
        assert result["zoneNumber"] == 5
    
    def test_zone_case_insensitive(self):
        """Zone detection should be case insensitive."""
        result = parse_target("5km z2")
        assert result["zoneNumber"] == 2
    
    def test_pace_target(self):
        """Pace should be converted to speed target."""
        result = parse_target("5km @ 5:00")
        assert result["targetType"]["workoutTargetTypeKey"] == "speed.zone"
        # 5:00/km = 3.33 m/s, with ±5% tolerance
        assert 3.1 < result["targetValueOne"] < 3.2
        assert 3.4 < result["targetValueTwo"] < 3.6
    
    def test_no_target(self):
        """Block without target should return None."""
        result = parse_target("10' Aq")
        assert result is None


class TestDetermineStepType:
    """Tests for step type determination."""
    
    def test_warmup_aq(self):
        """'aq' should be detected as warmup."""
        result = determine_step_type("10' aq")
        assert result["stepTypeKey"] == "warmup"
    
    def test_warmup_keyword(self):
        """'warmup' should be detected."""
        result = determine_step_type("10' warmup")
        assert result["stepTypeKey"] == "warmup"
    
    def test_cooldown_des(self):
        """'des' should be detected as cooldown."""
        result = determine_step_type("5' des")
        assert result["stepTypeKey"] == "cooldown"
    
    def test_cooldown_cool(self):
        """'cool' should be detected as cooldown."""
        result = determine_step_type("10' cool")
        assert result["stepTypeKey"] == "cooldown"
    
    def test_recovery_rec(self):
        """'rec' should be detected as recovery."""
        result = determine_step_type("1' rec")
        assert result["stepTypeKey"] == "recovery"
    
    def test_recovery_trote(self):
        """'trote' should be detected as recovery."""
        result = determine_step_type("2' trote")
        assert result["stepTypeKey"] == "recovery"
    
    def test_default_interval(self):
        """Default should be interval."""
        result = determine_step_type("400m Z5")
        assert result["stepTypeKey"] == "interval"


class TestParseRepeatBlock:
    """Tests for repeat block parsing."""
    
    def test_simple_repeat(self):
        """6x 400m Z5 / 1' Rec should produce correct structure."""
        result, next_order = parse_repeat_block("6x 400m Z5 / 1' Rec", 1)
        
        assert result["type"] == "RepeatGroupDTO"
        assert result["numberOfIterations"] == 6
        assert result["stepOrder"] == 1
        assert len(result["workoutSteps"]) == 2
        
        # First step should be interval
        work = result["workoutSteps"][0]
        assert work["stepType"]["stepTypeKey"] == "interval"
        assert work["endConditionValue"] == 400
        
        # Second step should be recovery
        rest = result["workoutSteps"][1]
        assert rest["stepType"]["stepTypeKey"] == "recovery"
        assert rest["endConditionValue"] == 60
    
    def test_repeat_4x1km(self):
        """4x 1km Z4 / 2' Rec should produce correct structure."""
        result, next_order = parse_repeat_block("4x 1km Z4 / 2' Rec", 1)
        
        assert result["numberOfIterations"] == 4
        assert result["workoutSteps"][0]["endConditionValue"] == 1000
        assert result["workoutSteps"][1]["endConditionValue"] == 120
    
    def test_repeat_only_work(self):
        """10x 200m should work without rest component."""
        result, next_order = parse_repeat_block("10x 200m Z5", 1)
        
        assert result["numberOfIterations"] == 10
        assert len(result["workoutSteps"]) == 1
        assert result["workoutSteps"][0]["endConditionValue"] == 200


class TestParseStructure:
    """Tests for complete structure parsing."""
    
    def test_simple_warmup_intervals_cooldown(self):
        """10' Aq + 6x 400m Z5 / 1' Rec + 5' Des should parse correctly."""
        result = parse_structure("10' Aq + 6x 400m Z5 / 1' Rec + 5' Des")
        
        assert len(result) == 3
        
        # Warmup
        assert result[0]["stepType"]["stepTypeKey"] == "warmup"
        assert result[0]["endConditionValue"] == 600
        
        # Repeat block
        assert result[1]["type"] == "RepeatGroupDTO"
        assert result[1]["numberOfIterations"] == 6
        
        # Cooldown
        assert result[2]["stepType"]["stepTypeKey"] == "cooldown"
        assert result[2]["endConditionValue"] == 300
    
    def test_simple_run(self):
        """5km Z2 should produce single step."""
        result = parse_structure("5km Z2")
        
        assert len(result) == 1
        assert result[0]["endConditionValue"] == 5000
        assert result[0]["zoneNumber"] == 2
    
    def test_empty_structure(self):
        """Empty structure should return empty list."""
        result = parse_structure("")
        assert result == []
        
        result = parse_structure("   ")
        assert result == []


class TestStructureToGarminWorkout:
    """Tests for complete workout payload generation."""
    
    def test_complete_workout(self):
        """Should generate valid Garmin API payload."""
        result = structure_to_garmin_workout(
            "Threshold Intervals",
            "10' Aq + 4x 1km Z4 / 2' Rec + 5' Des"
        )
        
        assert result["workoutName"] == "Threshold Intervals"
        assert result["sportType"]["sportTypeKey"] == "running"
        assert len(result["workoutSegments"]) == 1
        
        steps = result["workoutSegments"][0]["workoutSteps"]
        assert len(steps) == 3


class TestSummarizeStructure:
    """Tests for human-readable summary generation."""
    
    def test_warmup_intervals_cool(self):
        """Should generate readable summary."""
        result = summarize_structure("10' Aq + 6x 400m Z5 / 1' Rec + 5' Des")
        assert "Warmup" in result
        assert "6x(Interval/Rest)" in result
        assert "Cool" in result
    
    def test_zone_run(self):
        """Should include zone info."""
        result = summarize_structure("5km Z2")
        assert "Run(Z2)" in result
    
    def test_pace_run(self):
        """Should indicate pace target."""
        result = summarize_structure("5km @ 5:00")
        assert "Run(Pace)" in result
    
    def test_empty(self):
        """Empty structure should return 'Empty'."""
        result = summarize_structure("")
        assert result == "Empty"


class TestComplexStructures:
    """Integration tests for complex real-world workout structures."""
    
    def test_marathon_tempo(self):
        """Complex marathon tempo workout."""
        structure = "15' Aq + 8km Z3 + 4x 1km Z4 / 1' Rec + 10' Des"
        result = parse_structure(structure)
        
        assert len(result) == 4
        assert result[0]["stepType"]["stepTypeKey"] == "warmup"
        assert result[1]["stepType"]["stepTypeKey"] == "interval"
        assert result[2]["type"] == "RepeatGroupDTO"
        assert result[3]["stepType"]["stepTypeKey"] == "cooldown"
    
    def test_track_session(self):
        """Track interval session."""
        structure = "10' Aq + 10x 400m Z5 / 200m Rec + 5' Des"
        result = parse_structure(structure)
    
        repeat = result[1]
        assert repeat["numberOfIterations"] == 10
    
        work = repeat["workoutSteps"][0]
        assert work["endConditionValue"] == 400
        assert work["zoneNumber"] == 5  # Z5
        
        rest = repeat["workoutSteps"][1]
        assert rest["endConditionValue"] == 200
        assert rest["stepType"]["stepTypeKey"] == "recovery"
    
    def test_pace_workout(self):
        """Workout with pace targets."""
        structure = "10' Aq + 5km @ 4:30 + 5' Des"
        result = parse_structure(structure)
        
        main_set = result[1]
        assert main_set["targetType"]["workoutTargetTypeKey"] == "speed.zone"
        # 4:30/km = 3.70 m/s
        assert 3.5 < main_set["targetValueOne"] < 3.6
        assert 3.8 < main_set["targetValueTwo"] < 4.0
