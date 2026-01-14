#!/usr/bin/env python3
"""
Garmin Workout Sync CLI Tool

Synchronizes running workouts from a local CSV file to Garmin Connect.
Features interactive confirmation before upload (dry-run by default).

Usage:
    python main.py                  # Uses workouts.csv by default
    python main.py --file my.csv    # Specify custom CSV file
"""
import argparse
import csv
import sys
from pathlib import Path
from typing import Optional

from tabulate import tabulate

from config import load_config
from parser import (
    validate_date,
    structure_to_garmin_workout,
    summarize_structure,
)
from garmin_client import GarminClient


class WorkoutRow:
    """Represents a parsed workout row from CSV."""
    
    def __init__(self, date_str: str, name: str, structure: str):
        self.date_str = date_str.strip()
        self.name = name.strip()
        self.structure = structure.strip()
        self.date = None
        self.error: Optional[str] = None
        self.summary = ""
        
    def validate(self) -> bool:
        """Validate the workout row."""
        try:
            self.date = validate_date(self.date_str)
            self.summary = summarize_structure(self.structure)
            return True
        except ValueError as e:
            self.error = str(e)
            return False


def read_csv(filepath: Path) -> list[WorkoutRow]:
    """
    Read and parse workouts from CSV file.
    
    Args:
        filepath: Path to the CSV file
        
    Returns:
        list: List of WorkoutRow objects
    """
    if not filepath.exists():
        print(f"❌ Error: File not found: {filepath}")
        sys.exit(1)
    
    workouts = []
    
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        
        # Validate required columns
        required_columns = {"date", "name", "structure"}
        if reader.fieldnames:
            # Normalize column names (lowercase, strip)
            columns = {c.lower().strip() for c in reader.fieldnames}
            missing = required_columns - columns
            if missing:
                print(f"❌ Error: Missing required columns: {missing}")
                print(f"   Found columns: {reader.fieldnames}")
                sys.exit(1)
        
        for row_num, row in enumerate(reader, start=2):  # Start at 2 (header is 1)
            # Normalize keys to lowercase
            normalized = {k.lower().strip(): v for k, v in row.items()}
            
            date_val = normalized.get("date", "")
            name_val = normalized.get("name", "")
            structure_val = normalized.get("structure", "")
            
            if not name_val:
                print(f"⚠️  Warning: Row {row_num} has empty name, skipping...")
                continue
            
            workout = WorkoutRow(date_val, name_val, structure_val)
            workout.row_num = row_num
            workouts.append(workout)
    
    return workouts


def display_summary_table(workouts: list[WorkoutRow]) -> tuple[list[WorkoutRow], list[WorkoutRow]]:
    """
    Display a formatted table of parsed workouts.
    
    Args:
        workouts: List of WorkoutRow objects
        
    Returns:
        tuple: (valid_workouts, invalid_workouts)
    """
    valid = []
    invalid = []
    
    # Validate all workouts
    for w in workouts:
        if w.validate():
            valid.append(w)
        else:
            invalid.append(w)
    
    # Display valid workouts
    if valid:
        print("\n" + "=" * 80)
        print("📋 WORKOUTS TO UPLOAD")
        print("=" * 80)
        
        table_data = [
            [w.date_str, w.name, w.summary]
            for w in valid
        ]
        
        print(tabulate(
            table_data,
            headers=["Date", "Name", "Parsed Steps Summary"],
            tablefmt="rounded_grid",
            maxcolwidths=[12, 30, 40]
        ))
        print(f"\n✅ {len(valid)} workout(s) ready to upload")
    
    # Display invalid workouts
    if invalid:
        print("\n" + "=" * 80)
        print("⚠️  WORKOUTS WITH ERRORS (will be skipped)")
        print("=" * 80)
        
        error_data = [
            [w.row_num, w.date_str, w.name, w.error]
            for w in invalid
        ]
        
        print(tabulate(
            error_data,
            headers=["Row", "Date", "Name", "Error"],
            tablefmt="rounded_grid",
            maxcolwidths=[5, 12, 20, 40]
        ))
        print(f"\n❌ {len(invalid)} workout(s) with errors")
    
    return valid, invalid


def confirm_upload() -> bool:
    """
    Ask user for confirmation before upload.
    
    Returns:
        bool: True if user confirms, False otherwise
    """
    print("\n" + "-" * 80)
    response = input("🔄 Proceed with upload? [y/N]: ").strip().lower()
    return response == "y"


def upload_workouts(client: GarminClient, workouts: list[WorkoutRow]) -> tuple[int, int]:
    """
    Upload workouts to Garmin Connect.
    
    Args:
        client: Authenticated GarminClient
        workouts: List of valid WorkoutRow objects
        
    Returns:
        tuple: (success_count, failure_count)
    """
    success = 0
    failure = 0
    
    print("\n" + "=" * 80)
    print("🚀 UPLOADING WORKOUTS")
    print("=" * 80)
    
    for i, workout in enumerate(workouts, start=1):
        print(f"\n[{i}/{len(workouts)}] Processing: {workout.name}")
        
        try:
            # Generate Garmin workout payload
            workout_data = structure_to_garmin_workout(workout.name, workout.structure)
            
            # Upload with overwrite logic
            client.upload_workout(workout.name, workout_data, workout.date)
            
            print(f"  ✅ Success!")
            success += 1
            
        except Exception as e:
            print(f"  ❌ Failed: {e}")
            failure += 1
    
    return success, failure


def main():
    """Main entry point for the CLI tool."""
    parser = argparse.ArgumentParser(
        description="Sync running workouts from CSV to Garmin Connect",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                     # Use default workouts.csv
  python main.py --file my_plan.csv  # Use custom file
  
CSV Format:
  Columns: date, name, structure
  Date must be YYYY-MM-DD format

DSL Syntax:
  10' Aq       = 10 min warmup
  5km Z2       = 5km at Zone 2
  6x 400m / 1' = 6 repeats of 400m / 1min rest
        """
    )
    
    parser.add_argument(
        "--file", "-f",
        type=Path,
        default=Path("workouts.csv"),
        help="Path to CSV file (default: workouts.csv)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("🏃 GARMIN WORKOUT SYNC TOOL")
    print("=" * 80)
    print(f"📄 Reading from: {args.file}")
    
    # Read and parse CSV
    workouts = read_csv(args.file)
    
    if not workouts:
        print("❌ No workouts found in CSV file")
        sys.exit(1)
    
    # Display summary and get valid workouts
    valid, invalid = display_summary_table(workouts)
    
    if not valid:
        print("\n❌ No valid workouts to upload")
        sys.exit(1)
    
    # Confirm before upload
    if not confirm_upload():
        print("\n🚫 Upload cancelled by user")
        sys.exit(0)
    
    # Load credentials and connect
    try:
        config = load_config()
        client = GarminClient(config["email"], config["password"])
        client.login()
    except Exception as e:
        print(f"\n❌ Authentication failed: {e}")
        sys.exit(1)
    
    # Upload workouts
    success, failure = upload_workouts(client, valid)
    
    # Summary
    print("\n" + "=" * 80)
    print("📊 SUMMARY")
    print("=" * 80)
    print(f"  ✅ Successful: {success}")
    print(f"  ❌ Failed: {failure}")
    print(f"  ⚠️  Skipped (errors): {len(invalid)}")
    print("=" * 80)
    
    sys.exit(0 if failure == 0 else 1)


if __name__ == "__main__":
    main()
