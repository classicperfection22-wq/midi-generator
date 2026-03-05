"""
Professional License Key Validation System
Validates paid-app activation with fallback to trial mode
"""
import json
import hashlib
import hmac
from pathlib import Path
from datetime import datetime, timedelta
from typing import Tuple, Dict, Optional
import os


class LicenseManager:
    """
    Manages application licensing, trial periods, and paid activation.
    
    License Key Format: MIDI-XXXX-XXXX-XXXX-XXXX (8-4-4-4-4 pattern)
    """
    
    LICENSE_FILE = Path.home() / ".midi_generator" / "license.json"
    TRIAL_DAYS = 30
    SECRET_KEY = "midi_generator_v1_secret_key_2026"  # Change this!
    
    def __init__(self):
        """Initialize license manager."""
        self.LICENSE_FILE.parent.mkdir(parents=True, exist_ok=True)
        self.license_data = self._load_license()
    
    def _generate_checksum(self, key: str) -> str:
        """Generate HMAC checksum for license key validation."""
        return hmac.new(
            self.SECRET_KEY.encode(),
            key.encode(),
            hashlib.sha256
        ).hexdigest()[:8]
    
    def _load_license(self) -> Dict:
        """Load license from disk."""
        if self.LICENSE_FILE.exists():
            try:
                with open(self.LICENSE_FILE, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {"status": "trial"}
        return {"status": "trial"}
    
    def _save_license(self, data: Dict) -> None:
        """Save license to disk."""
        try:
            with open(self.LICENSE_FILE, 'w') as f:
                json.dump(data, f, indent=2)
        except IOError as e:
            print(f"Warning: Could not save license file: {e}")
    
    def is_trial_active(self) -> bool:
        """Check if trial period is still active."""
        if self.license_data.get("status") != "trial":
            return False
        
        if "trial_start" not in self.license_data:
            # First run - start trial
            self.license_data = {
                "status": "trial",
                "trial_start": datetime.now().isoformat(),
                "trial_days_remaining": self.TRIAL_DAYS
            }
            self._save_license(self.license_data)
            return True
        
        trial_start = datetime.fromisoformat(self.license_data["trial_start"])
        days_elapsed = (datetime.now() - trial_start).days
        days_remaining = self.TRIAL_DAYS - days_elapsed
        
        self.license_data["trial_days_remaining"] = max(0, days_remaining)
        self._save_license(self.license_data)
        
        return days_remaining > 0
    
    def get_trial_days_remaining(self) -> int:
        """Get number of trial days left."""
        if self.license_data.get("status") == "trial":
            if "trial_start" in self.license_data:
                trial_start = datetime.fromisoformat(self.license_data["trial_start"])
                days_elapsed = (datetime.now() - trial_start).days
                return max(0, self.TRIAL_DAYS - days_elapsed)
            return self.TRIAL_DAYS
        return 0
    
    def is_licensed(self) -> bool:
        """Check if app is properly licensed."""
        if self.license_data.get("status") == "licensed":
            return True
        return self.is_trial_active()
    
    def activate_license(self, license_key: str) -> Tuple[bool, str]:
        """
        Activate license with provided key.
        
        Returns:
            (success, message)
        """
        # Validate key format
        if not self._validate_key_format(license_key):
            return False, "Invalid license key format. Expected: MIDI-XXXX-XXXX-XXXX-XXXX"
        
        # In production, validate against server
        # For now, we'll do local validation with checksum
        if self._validate_key_checksum(license_key):
            self.license_data = {
                "status": "licensed",
                "license_key": license_key,
                "activated_date": datetime.now().isoformat(),
                "product_version": "1.0.0"
            }
            self._save_license(self.license_data)
            return True, "License activated successfully!"
        
        return False, "Invalid license key. Please check and try again."
    
    def _validate_key_format(self, key: str) -> bool:
        """Validate license key format."""
        parts = key.split('-')
        if len(parts) != 5:
            return False
        if parts[0] != 'MIDI':
            return False
        return all(len(p) == 4 and p.isalnum() for p in parts[1:])
    
    def _validate_key_checksum(self, key: str) -> bool:
        """
        Validate license key checksum.
        In production, make HTTP request to validation server instead.
        """
        # Extract the key without checksum
        parts = key.split('-')
        key_body = '-'.join(parts[:4])  # MIDI-XXXX-XXXX-XXXX
        provided_checksum = parts[4]
        
        # Generate expected checksum
        expected_checksum = self._generate_checksum(key_body)
        
        return provided_checksum == expected_checksum
    
    def get_status_string(self) -> str:
        """Get human-readable license status."""
        if self.license_data.get("status") == "licensed":
            return "✓ Licensed"
        
        if self.license_data.get("status") == "trial":
            days = self.get_trial_days_remaining()
            if days > 0:
                return f"⏱ Trial ({days} days remaining)"
            return "✗ Trial expired"
        
        return "⚠ Unlicensed"
    
    def generate_license_key(self, customer_id: str, product: str = "MIDI-GENERATOR") -> str:
        """
        Generate a valid license key (for distribution).
        In production, this runs on your server only.
        
        Args:
            customer_id: Customer unique identifier
            product: Product name (MIDI-GENERATOR, etc)
        
        Returns:
            Valid license key in format MIDI-XXXX-XXXX-XXXX-XXXX
        """
        import uuid
        import random
        import string
        
        # Generate random components
        components = [
            ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
            for _ in range(3)
        ]
        
        # Create checksum from key body
        key_body = f"MIDI-{'-'.join(components)}"
        checksum = self._generate_checksum(key_body)
        
        return f"{key_body}-{checksum}"


def check_license_on_startup() -> Tuple[bool, str]:
    """
    Check license on app startup.
    Returns (is_licensed, status_message)
    """
    manager = LicenseManager()
    
    if not manager.is_licensed():
        return False, "Trial expired. Please purchase a license to continue."
    
    status = manager.get_status_string()
    return True, status


if __name__ == "__main__":
    # Testing
    manager = LicenseManager()
    
    print(f"Status: {manager.get_status_string()}")
    print(f"Trial days remaining: {manager.get_trial_days_remaining()}")
    
    # Try activating with generated key
    test_key = manager.generate_license_key("TEST_CUSTOMER_001")
    print(f"\nGenerated test key: {test_key}")
    
    success, message = manager.activate_license(test_key)
    print(f"Activation: {message}")
    print(f"Status after activation: {manager.get_status_string()}")
