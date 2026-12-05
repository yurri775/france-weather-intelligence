from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from ingestion.weather import watch
from ingestion.weather.quota import QuotaExceeded


def test_watcher_stretches_interval_until_budget_resets_then_resumes_normal_cadence():
    now = datetime(2026, 12, 4, tzinfo=UTC)
    blocked = QuotaExceeded("budget exhausted", resume_at=now + timedelta(seconds=900))
    with (
        patch.object(watch, "datetime") as clock,
        patch.object(watch, "main", side_effect=[blocked, 0]) as collect,
        patch.object(watch.time, "sleep", side_effect=[None, KeyboardInterrupt]) as sleep,
        pytest.raises(KeyboardInterrupt),
    ):
        clock.now.return_value = now
        watch.watch()
    assert [call.args[0] for call in sleep.call_args_list] == [900, 600]
    assert collect.call_count == 2
