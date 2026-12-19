"""
The one cancellation exception every assessment path raises.

Cancellation in Ponder aborts the job, not only the next stage. Between calls
every stage polls ``cancel_check``; inside ``llm_concurrency.gated_generate``
(every model call goes through it) the retry pauses, the wait for a gate slot
and the wait for the reply poll it too, so a stop ends the job within about a
quarter of a second. A reply that arrives after the stop is discarded: it is not
counted, not reconciled and not saved. The abandoned provider call may finish on
its own in a daemon thread (bounded by the provider's HTTP timeout); it holds no
gate slot and writes nothing.

The exception lives here, in a module that imports nothing, because two paths
run the same engine and must behave alike. ``backend.api.app`` defined it and
polled it at every stage boundary of its own ``/evaluate`` pipeline;
``backend.agent.orchestrator.run_ker_assessment`` — the entry point the AOP
layer calls — had no cancellation parameter at all, so a user who pressed stop
on a relationship started inside an AOP saw the job reported as cancelled while
it ran to completion and kept spending their API credit. Importing the exception
from the API module was not available to the orchestrator (``app`` imports the
AOP router, which reaches the orchestrator), so it is defined here and both
sides import it.
"""

from __future__ import annotations

from collections.abc import Callable


class JobCancelled(BaseException):
    """Raised inside a job when the user asked for it to stop.

    A BaseException on purpose, like KeyboardInterrupt: a stop must pass
    through the many except Exception handlers that turn a failed model call
    into a fallback or a recorded failure, and be caught only by name.

    Carries no payload: the caller that set the flag already knows which job it
    cancelled, and the handler's job is to leave the record in a truthful state
    rather than to report a reason.
    """


def raise_if_cancelled(cancel_check: Callable[[], bool] | None) -> None:
    """Stop here if cancellation has been requested. A no-op when unset.

    ``cancel_check`` is ``None`` on every path that has no job behind it (the
    CLI, the tests that drive the engine directly), and those paths must behave
    exactly as they did before this existed.
    """
    if cancel_check is not None and cancel_check():
        raise JobCancelled()
