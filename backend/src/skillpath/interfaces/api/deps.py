"""Shared API dependencies."""

import threading

# The pipeline and event processing mutate shared stores; serialise writes within this process.
write_lock = threading.Lock()
