import json
import os

HISTORY_FILE = "chat_history.json"

def load_chat(repo_name):
    """
    Load chat history for a specific repository.
    Returns an empty list if no history exists.
    """
    if not os.path.exists(HISTORY_FILE):
        return []
    
    try:
        with open(HISTORY_FILE, "r") as f:
            data = json.load(f)
            return data.get(repo_name, [])
    except (json.JSONDecodeError, IOError):
        # Return empty list if file is corrupted or unreadable
        return []

def save_chat(repo_name, messages):
    """
    Save chat history for a specific repository.
    Updates the existing JSON file with the new messages for the given repo.
    """
    data = {}
    
    # Load existing data if file exists
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                content = f.read()
                if content.strip():
                    data = json.loads(content)
        except (json.JSONDecodeError, IOError):
            # If corrupted, start fresh (or could define backup logic here)
            print(f"Warning: Could not read {HISTORY_FILE}, starting fresh.")
            data = {}
    
    # Update data for the specific repo
    data[repo_name] = messages
    
    # Write back to file
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(data, f, indent=4)
        print(f"Chat history saved for {repo_name}.")
    except IOError as e:
        print(f"Error saving chat history: {e}")

def get_repo_list():
    """
    Return a list of all repositories that have chat history.
    """
    if not os.path.exists(HISTORY_FILE):
        return []
    
    try:
        with open(HISTORY_FILE, "r") as f:
            content = f.read()
            if not content.strip():
                return []
            data = json.loads(content)
            return list(data.keys())
    except (json.JSONDecodeError, IOError):
        return []

COMMIT_FILE = "commit_history.json"

def load_last_commit(repo_name):
    """Get the last synced commit SHA for a repo."""
    if not os.path.exists(COMMIT_FILE):
        return None
    try:
        with open(COMMIT_FILE, "r") as f:
            data = json.load(f)
            return data.get(repo_name)
    except:
        return None

def save_last_commit(repo_name, sha):
    """Save the last synced commit SHA."""
    data = {}
    if os.path.exists(COMMIT_FILE):
        try:
            with open(COMMIT_FILE, "r") as f:
                content = f.read()
                if content.strip():
                    data = json.loads(content)
        except:
            pass
    
    data[repo_name] = sha
    
    try:
        with open(COMMIT_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Error saving commit history: {e}")
