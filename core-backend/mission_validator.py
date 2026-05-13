import yaml

def validate_mission(filepath):
    """Returns (True, "") or (False, "error message")"""
    
    try:
        with open(filepath, 'r') as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        return False, f"File not found: {filepath}"
    
    # 1. Basic Metadata Checks
    mission = data.get("mission")
    if not mission:
        return False, "Missing 'mission' key"
    
    if "name" not in mission or "version" not in mission:
        return False, "Mission is missing 'name' or 'version'"
    
    if "steps" not in mission:
        return False, "No steps defined"
    
    steps = mission["steps"]
    safety_limit = mission.get("safety_depth_limit", 999)
    max_duration = mission.get("max_duration_seconds", 999)
    
    total_time = 0
    expected_id = 1
    last_target_depth = 0.0

    # 2. Check Each Step
    for step in steps:
        if "id" not in step or "action" not in step:
            return False, f"Step missing id or action: {step}"
        
        allowed_actions = ["dive", "hold", "surface"]
        if step["action"] not in allowed_actions:
            return False, f"Step {step['id']} has invalid action: '{step['action']}'"

        if step["id"] != expected_id:
            return False, f"Step IDs are out of order. Expected {expected_id}, got {step['id']}"
        expected_id += 1

        # --- ADDED: Dive/Surface Specific Checks (The Goldilocks Check) ---
        if step["action"] in ["dive", "surface"]:
            if "tolerance" not in step:
                return False, f"Step {step['id']} is missing 'tolerance'"
            
            # THE NEW TOLERANCE RULE: Must be > 0 and <= 1.0
            if not isinstance(step["tolerance"], (int, float)):
                return False, f"Step {step['id']} tolerance must be a number"
            if step["tolerance"] <= 0 or step["tolerance"] > 1.0:
                return False, f"Step {step['id']} tolerance ({step['tolerance']}m) is unsafe. Must be between 0.01 and 1.0"
            
            if "timeout_seconds" not in step:
                return False, f"Step {step['id']} is missing 'timeout_seconds'"
            
            # THE NEW TIMEOUT RULE: Don't get stuck forever
            if step["timeout_seconds"] > 120:
                 return False, f"Step {step['id']} timeout ({step['timeout_seconds']}s) is too long. Max is 120s."

        # Hold Specific Checks
        if step["action"] == "hold":
            if "duration_seconds" not in step:
                return False, f"Step {step['id']} is missing 'duration_seconds'"
            if step["duration_seconds"] <= 0:
                return False, f"Step {step['id']} duration must be greater than 0"

        # Add up the time
        step_time = step.get("timeout_seconds", 0) + step.get("duration_seconds", 0)
        total_time += step_time

        # Depth Rules
        if step["action"] in ["dive", "hold"]:
            target = step.get("target_depth") or step.get("depth")
            
            # --- ADDED: Number Type Check ---
            if target is not None and not isinstance(target, (int, float)):
                return False, f"Step {step['id']} depth must be a valid number, not text."

            if target is not None and target < 0:
                return False, f"Step {step['id']} has a negative depth ({target}m). Submarines cannot fly!"
            
            if target is not None and target > safety_limit:
                return False, f"Step {step['id']} exceeds safety depth of {safety_limit}m"
            
            if step["action"] == "hold":
                if target != last_target_depth:
                    return False, f"Step {step['id']} hold depth ({target}m) doesn't match previous dive depth ({last_target_depth}m)"
            
            if step["action"] == "dive":
                last_target_depth = target
    
    # 3. Final Overall Checks
    if total_time > max_duration:
        return False, f"Total mission time ({total_time}s) exceeds max duration of {max_duration}s"

    if steps[-1]["action"] != "surface":
        return False, "Last step must be 'surface'"
    
    return True, "Valid! Mission is completely safe to run."

if __name__ == "__main__":
    valid, msg = validate_mission("core-backend/missions/dive.yaml")
    print(f"Result: {msg}")