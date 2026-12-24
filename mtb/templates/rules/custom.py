def judge(before, after, answer, bridge, cache):
    """Replace this body with task-specific checks. Only a nonempty dict[str, bool] is scored."""
    # before and after map locked implementation IDs to app-specific observations.
    # Check missing/invalid evidence explicitly, including already-satisfied initial states.
    # Inspect test snapshots with: python3 evaluator.py --save local-evidence.json
    raise ValueError('No evaluator configured. Author judge() for the requested task first.')
