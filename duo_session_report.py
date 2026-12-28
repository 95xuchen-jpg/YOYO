"""Summarize observed operational outcomes, not independent verification."""
from collections import Counter
from duo_diagnostics import save_failure

def summarize_checkpoint(checkpoint):
    status=Counter(item['status'] for item in checkpoint.items)
    total=len(checkpoint.items)
    completed=status['settled_returned']
    failed=status['failed_safe_return']
    skipped=status['skipped_unavailable']+status['blocked_after_failure']
    unconfirmed=status['unconfirmed']+status['in_progress']
    unstarted=status['pending']
    attempted=completed+failed+unconfirmed
    return dict(schema=1,total=total,settled_returned=completed,failed_safe_return=failed,
                skipped=skipped,unconfirmed=unconfirmed,unstarted=unstarted,
                observed_attempts=attempted,
                observed_completion_fraction=completed/attempted if attempted else None,
                server_verified=False,sweep_consumption_verified=False,
                live_acceptance_passed=False)

def write_report(path,checkpoint):
    save_failure(path,summarize_checkpoint(checkpoint))
