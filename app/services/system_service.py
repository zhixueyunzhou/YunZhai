from __future__ import annotations

import os
import sys
import threading
from typing import Any


def restart_invocation() -> tuple[str, list[str]]:
    argv = list(sys.orig_argv or [sys.executable, *sys.argv])
    return sys.executable, argv


def perform_service_restart(repository: Any, storage: Any) -> None:
    executable, argv = restart_invocation()
    try:
        repository.close()
        storage.close()
    finally:
        os.execv(executable, argv)


def schedule_service_restart(
    repository: Any,
    storage: Any,
    delay: float = 1.0,
) -> None:
    timer = threading.Timer(
        delay,
        perform_service_restart,
        args=(repository, storage),
    )
    timer.daemon = True
    timer.start()
