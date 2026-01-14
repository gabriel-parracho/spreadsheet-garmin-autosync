"""
Garmin Connect API Client - Wrapper for garminconnect library.

Handles authentication, workout CRUD operations, and scheduling.
Uses the garth library directly for endpoints not yet exposed by garminconnect.
"""
from datetime import datetime
from typing import Optional
from garminconnect import Garmin


# Garmin workout API base URL
GARMIN_WORKOUTS_URL = "/workout-service"


class GarminClient:
    """
    Wrapper class for Garmin Connect API operations.
    """
    
    def __init__(self, email: str, password: str):
        """
        Initialize Garmin client with credentials.
        
        Args:
            email: Garmin Connect email
            password: Garmin Connect password
        """
        self.email = email
        self.password = password
        self.client: Optional[Garmin] = None
    
    def login(self) -> None:
        """
        Authenticate with Garmin Connect.
        
        Raises:
            Exception: If authentication fails
        """
        print("🔐 Logging in to Garmin Connect...")
        self.client = Garmin(self.email, self.password)
        self.client.login()
        print("✅ Successfully logged in to Garmin Connect")
    
    def _request(self, method: str, path: str, **kwargs):
        """
        Make a request to the Garmin Connect API.
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            path: API path
            **kwargs: Additional arguments for the request
            
        Returns:
            Response JSON or None
        """
        if not self.client:
            raise RuntimeError("Not logged in. Call login() first.")
        
        return self.client.garth.request(method, "connectapi", path, api=True, **kwargs)
    
    def get_workouts(self, start: int = 0, limit: int = 100) -> list:
        """
        Retrieve workouts from Garmin Connect.
        
        Args:
            start: Starting offset
            limit: Maximum number of workouts to retrieve
            
        Returns:
            list: List of workout dictionaries
        """
        url = f"{GARMIN_WORKOUTS_URL}/workouts"
        params = {"start": start, "limit": limit}
        response = self._request("GET", url, params=params)
        return response.json() if response else []
    
    def find_workout_by_name(self, name: str) -> Optional[dict]:
        """
        Find a workout by its name.
        
        Args:
            name: Workout name to search for
            
        Returns:
            dict or None: Workout if found, None otherwise
        """
        workouts = self.get_workouts()
        for workout in workouts:
            if workout.get("workoutName") == name:
                return workout
        return None
    
    def delete_workout(self, workout_id: int) -> None:
        """
        Delete a workout by its ID.
        
        Args:
            workout_id: Garmin workout ID to delete
        """
        print(f"  🗑️  Deleting existing workout (ID: {workout_id})...")
        url = f"{GARMIN_WORKOUTS_URL}/workout/{workout_id}"
        self._request("DELETE", url)
    
    def create_workout(self, workout_data: dict) -> dict:
        """
        Create a new workout.
        
        Args:
            workout_data: Workout payload in Garmin API format
            
        Returns:
            dict: Created workout response
        """
        url = f"{GARMIN_WORKOUTS_URL}/workout"
        response = self._request("POST", url, json=workout_data)
        return response.json() if response else {}
    
    def schedule_workout(self, workout_id: int, date: datetime) -> None:
        """
        Schedule a workout for a specific date.
        
        Args:
            workout_id: Garmin workout ID to schedule
            date: Date to schedule the workout
        """
        date_str = date.strftime("%Y-%m-%d")
        url = f"{GARMIN_WORKOUTS_URL}/schedule/{workout_id}"
        payload = {"date": date_str}
        self._request("POST", url, json=payload)
    
    def upload_workout(self, name: str, workout_data: dict, schedule_date: datetime) -> bool:
        """
        Upload a workout with overwrite logic.
        
        If a workout with the same name exists, delete it first.
        Then create the new workout and schedule it.
        
        Args:
            name: Workout name
            workout_data: Workout payload in Garmin API format
            schedule_date: Date to schedule the workout
            
        Returns:
            bool: True if successful
        """
        # Check for existing workout with same name
        existing = self.find_workout_by_name(name)
        if existing:
            self.delete_workout(existing["workoutId"])
        
        # Create new workout
        print(f"  📝 Creating workout: {name}")
        created = self.create_workout(workout_data)
        workout_id = created.get("workoutId")
        
        if not workout_id:
            raise RuntimeError(f"Failed to get workout ID from response: {created}")
        
        # Schedule workout
        print(f"  📅 Scheduling for: {schedule_date.strftime('%Y-%m-%d')}")
        self.schedule_workout(workout_id, schedule_date)
        
        return True
