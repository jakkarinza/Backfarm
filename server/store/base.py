from abc import ABC, abstractmethod


class ConflictError(Exception):
    """Raised when an optimistic-lock write loses a race (Sheets backend)."""


class DataStore(ABC):
    """Storage interface shared by MockStore (tests/local) and SheetsStore (prod).

    Task completion is modeled as an append-only log (TaskLog), not a mutable
    cell, so two workers toggling different — or even the same — task at the
    same moment never overwrite each other; both log rows persist and the
    latest one wins for "current state". Plot/worker edits are normal
    read-modify-write with optimistic-lock retry (see SheetsStore).
    """

    # -- plots --
    @abstractmethod
    def get_plots(self) -> list[dict]: ...

    @abstractmethod
    def update_plot(self, plot_id: str, patch: dict) -> dict: ...

    @abstractmethod
    def add_plot(self, data: dict) -> dict:
        """Create a plot with an auto-generated id (next free letter A-Z).
        Returns the created plot."""

    @abstractmethod
    def delete_plot(self, plot_id: str) -> None:
        """Remove a plot and its active assignment entries. TaskLog/AuditLog
        history referencing this plot is kept for audit integrity."""

    # -- workers --
    @abstractmethod
    def get_workers(self) -> list[dict]: ...

    @abstractmethod
    def update_worker(self, worker_id: str, patch: dict) -> dict: ...

    @abstractmethod
    def add_worker(self, data: dict, default_pin_hash: str) -> dict:
        """Create a worker with an auto-generated id (next free w<N>) and a
        matching login User (role='worker', mustChangePin=True). Returns the
        created worker."""

    @abstractmethod
    def delete_worker(self, worker_id: str) -> None:
        """Remove a worker, their login User, and their entries in
        Assignments. TaskLog/AuditLog history is kept for audit integrity."""

    # -- assignments (plotId-taskKey -> list[workerId], 0 or many workers per task) --
    @abstractmethod
    def get_assignments(self) -> dict: ...

    @abstractmethod
    def toggle_assignment(self, key: str, worker_id: str) -> list:
        """Add worker_id to key's assignee list if absent, else remove it.
        Returns the resulting list of worker ids for that key."""

    # -- task completion ledger --
    @abstractmethod
    def toggle_task(self, key: str, plot_id: str, worker_ids: list, actor_id: str, photo_url: str | None = None) -> dict:
        """Flip done-state for `key`, append a TaskLog row, return
        {"done": bool, "pointsDelta": int, "workerIds": list, "photoUrl": str}.
        When multiple workers are tagged on the same task, each is credited
        the full points on completion (collaborative tasks aren't split/
        penalized). photo_url (if given) is attached to this log entry —
        used by the 'photo' task type to record what was actually uploaded."""

    @abstractmethod
    def get_done_state(self) -> dict: ...

    @abstractmethod
    def get_photos(self) -> dict:
        """{"<plotId>-<taskKey>": "/uploads/<file>"} for tasks currently
        marked done today that had a photo attached. Resets daily along
        with done-state, same rationale as get_done_state."""

    @abstractmethod
    def get_points(self) -> dict: ...

    @abstractmethod
    def get_task_log(self, limit: int = 200) -> list[dict]: ...

    # -- users / auth --
    @abstractmethod
    def get_users(self) -> list[dict]: ...

    @abstractmethod
    def get_user(self, user_id: str) -> dict | None: ...

    @abstractmethod
    def set_user_pin(self, user_id: str, pin_hash: str) -> None: ...

    # -- audit log --
    @abstractmethod
    def append_audit(self, entry: dict) -> None: ...

    @abstractmethod
    def get_audit_log(self, limit: int = 100) -> list[dict]: ...

    # -- task library (custom task types, shared across all users) --
    @abstractmethod
    def get_task_defs(self) -> list[dict]: ...

    @abstractmethod
    def set_task_defs(self, defs: list[dict]) -> None:
        """Replace the full list of custom task definitions."""

    # -- local shared data (warehouse / calendar / sales) --
    @abstractmethod
    def get_local_data(self) -> dict:
        """Return the shared local-data blob (warehouse, calendarNotes, salesData).
        Returns {} if nothing has been saved yet."""

    @abstractmethod
    def set_local_data(self, data: dict) -> None:
        """Overwrite the shared local-data blob."""
