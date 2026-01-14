"""
Configuration module for loading environment variables.
"""
import os
from dotenv import load_dotenv


def load_config() -> dict:
    """
    Load Garmin credentials from .env file.
    
    Returns:
        dict: Dictionary containing GARMIN_EMAIL and GARMIN_PASS
        
    Raises:
        ValueError: If required environment variables are missing
    """
    load_dotenv()
    
    email = os.getenv("GARMIN_EMAIL")
    password = os.getenv("GARMIN_PASS")
    
    if not email or not password:
        raise ValueError(
            "Missing required environment variables. "
            "Please set GARMIN_EMAIL and GARMIN_PASS in .env file."
        )
    
    return {
        "email": email,
        "password": password
    }
