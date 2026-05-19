"""
Team directory — maps team member names to emails.
Stores in a JSON file so it persists across restarts.
The chatbot can look up emails and add new contacts.
"""
import json
from pathlib import Path
from typing import Optional

_DIRECTORY_PATH = Path(__file__).parent.parent.parent / ".team_directory.json"


def _load() -> dict:
    """Load team directory from disk."""
    if _DIRECTORY_PATH.exists():
        return json.loads(_DIRECTORY_PATH.read_text())
    return {}


def _save(directory: dict):
    """Save team directory to disk."""
    _DIRECTORY_PATH.write_text(json.dumps(directory, indent=2))


def lookup_email(name: str) -> Optional[str]:
    """Look up a team member's email by name (case-insensitive partial match)."""
    directory = _load()
    name_lower = name.lower().strip()
    
    # Exact match first
    for stored_name, email in directory.items():
        if stored_name.lower() == name_lower:
            return email
    
    # Partial match (first name or last name)
    for stored_name, email in directory.items():
        if name_lower in stored_name.lower() or stored_name.lower() in name_lower:
            return email
    
    return None


def add_contact(name: str, email: str):
    """Add or update a team member's email in the directory."""
    directory = _load()
    directory[name.strip()] = email.strip().lower()
    _save(directory)


def get_all_contacts() -> dict:
    """Get all contacts in the directory."""
    return _load()


def remove_contact(name: str) -> bool:
    """Remove a contact from the directory."""
    directory = _load()
    for stored_name in list(directory.keys()):
        if stored_name.lower() == name.lower().strip():
            del directory[stored_name]
            _save(directory)
            return True
    return False
