# controllers/action_controller.py
from datetime import date
from models.action_model import get_actions, toggle_action, delete_action, clear_completed

def get_filtered_actions(owner_id, filter_name="All"):
    actions = get_actions(owner_id)
    today = date.today().isoformat()

    if filter_name == "Open":
        return [a for a in actions if a["status"] == "open"]
    if filter_name == "Done":
        return [a for a in actions if a["status"] == "done"]
    if filter_name == "Overdue":
        return [a for a in actions if a["status"] == "open" and a.get("due_date") and a["due_date"] < today]
    if filter_name == "No Date":
        return [a for a in actions if a["status"] == "open" and not a.get("due_date")]
    return actions  # All

def plan_my_day(owner_id):
    """Top 3 for today: overdue first, then High priority, then earliest due."""
    actions = [a for a in get_actions(owner_id) if a["status"] == "open"]
    today = date.today().isoformat()

    def sort_key(a):
        overdue = 1 if (a.get("due_date") and a["due_date"] < today) else 0
        # Overdue first, then priority, then due date
        prio_rank = {"High": 0, "Medium": 1, "Low": 2}.get(a.get("priority", "Medium"), 1)
        due = a.get("due_date") or "9999-12-31"
        return (-overdue, prio_rank, due)

    return sorted(actions, key=sort_key)[:3]

def counts(owner_id):
    actions = get_actions(owner_id)
    today = date.today().isoformat()
    open_n = sum(1 for a in actions if a["status"] == "open")
    done_n = sum(1 for a in actions if a["status"] == "done")
    overdue_n = sum(1 for a in actions if a["status"] == "open" and a.get("due_date") and a["due_date"] < today)
    return open_n, done_n, len(actions), overdue_n