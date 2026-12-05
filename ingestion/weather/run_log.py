"""Durable accounting for a single collector session (autocommit connection)."""

import logging
from uuid import UUID, uuid4

from ingestion.weather.quota import QuotaExceeded

LOG = logging.getLogger(__name__)


class IngestionRun:
    def __init__(self, database, pipeline, city_count, *, run_id: UUID | None = None):
        self.database = database
        self.id = run_id if run_id is not None else uuid4()
        self.pipeline = pipeline
        self.city_count = city_count

    def __enter__(self):
        # The writer can see its own sessions. PID plus backend start survives PID reuse.
        self.database.execute("""
            UPDATE raw.ingestion_runs r SET status = 'interrupted', finished_at = clock_timestamp(),
                error_count = error_count + 1
            WHERE status = 'running' AND NOT EXISTS (
                SELECT 1 FROM pg_stat_activity a
                WHERE a.pid = r.owner_pid AND a.backend_start = r.owner_start
            )
        """)
        self.database.execute("""
            INSERT INTO raw.ingestion_runs (run_id, pipeline_name, cities_requested, owner_start)
            SELECT %s, %s, %s, backend_start FROM pg_stat_activity WHERE pid = pg_backend_pid()
        """, (self.id, self.pipeline, self.city_count))
        LOG.info("run_id=%s pipeline=%s", self.id, self.pipeline)
        return self

    def received(self, count):
        self.database.execute("""
            UPDATE raw.ingestion_runs SET records_received = records_received + %s
            WHERE run_id = %s
        """, (count, self.id))

    def written(self, received, inserted, updated=0):
        # Called inside the same transaction that writes the weather records.
        self.database.execute("""
            UPDATE raw.ingestion_runs SET records_inserted = records_inserted + %s,
                records_updated = records_updated + %s, records_unchanged = records_unchanged + %s
            WHERE run_id = %s
        """, (inserted, updated, received - inserted - updated, self.id))

    def city_finished(self, success):
        self.database.execute("""
            UPDATE raw.ingestion_runs SET cities_succeeded = cities_succeeded + %s,
                error_count = error_count + %s WHERE run_id = %s
        """, (int(success), int(not success), self.id))

    def __exit__(self, kind, exc, traceback):
        forced = None
        if exc is not None:
            forced = "quota_exceeded" if isinstance(exc, QuotaExceeded) else "failed"
        self.database.execute("""
            UPDATE raw.ingestion_runs SET finished_at = clock_timestamp(),
                status = COALESCE(%s, CASE WHEN error_count = 0 THEN 'success'
                    WHEN cities_succeeded > 0 OR records_inserted + records_updated > 0
                    THEN 'partial' ELSE 'failed' END),
                error_count = error_count + %s WHERE run_id = %s
        """, (forced, int(exc is not None), self.id))
