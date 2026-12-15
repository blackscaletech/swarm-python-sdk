from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
import time
import json
import threading
import unittest

from swarm_sdk import SwarmClient, execute_connected_core_acquisition, SwarmTimeoutError, SwarmCoreExecutionUncertainError
from swarm_sdk.client import HTTPResponse
from swarm_sdk.connected_core_runtime import _LeaseRenewal


def active_lease(ms=60000):
    now = datetime.now(timezone.utc)
    return dict(id="lease_synthetic", run_id="run_synthetic", status="active", core_id="core",
                leased_by_identity_id="owner", renewed_at=now.isoformat(),
                expires_at=(now + timedelta(milliseconds=ms)).isoformat())


class CoreLeaseTests(unittest.TestCase):
    def test_invalid_owner_or_expiry_stops_before_execution(self):
        for field, value in [("core_id", "other"), ("status", "released"), ("id", "other"),
                             ("run_id", "other"), ("leased_by_identity_id", "other"),
                             ("expires_at", "invalid"), ("expires_at", "2020-01-01T00:00:00Z")]:
            client = Mock(spec=SwarmClient)
            client.operation = None
            client.renew_core_run_lease.return_value = {**active_lease(), field: value}
            with self.assertRaises(SwarmCoreExecutionUncertainError):
                execute_connected_core_acquisition(client, {"run": {"id": "run_synthetic"}, "run_lease": active_lease()})
            client.execute_core_run.assert_not_called()

    def test_capped_grant_does_not_spin_or_repeat_a_completed_execution(self):
        client = Mock(spec=SwarmClient)
        client.operation = None
        grant = active_lease(350)
        client.renew_core_run_lease.return_value = grant

        def receipt(*args, **kwargs):
            time.sleep(0.45)
            return {"run": {"id": "run_synthetic", "status": "succeeded"}}

        client.execute_core_run.side_effect = receipt
        result = execute_connected_core_acquisition(client, {"run": {"id": "run_synthetic"}, "run_lease": active_lease()}, ttl_seconds=1)
        self.assertEqual(result["run"]["status"], "succeeded")
        self.assertEqual(client.renew_core_run_lease.call_count, 2)
        client.execute_core_run.assert_called_once()

    def test_stalled_renewal_cannot_extend_window(self):
        client = Mock(spec=SwarmClient)
        client.operation = None
        release = threading.Event()
        client.renew_core_run_lease.side_effect = lambda *a, **kw: release.wait(2)
        renewal = _LeaseRenewal(client, "run_synthetic", "lease_synthetic", 60, None)
        renewal.start(active_lease(300), active_lease(), time.monotonic())
        try:
            time.sleep(0.35)
            self.assertTrue(renewal.is_set())
        finally:
            release.set()
            renewal.close()
        client.renew_core_run_lease.assert_called_once()


class CoreObserverRecoveryTests(unittest.TestCase):
    def test_lost_start_execute_and_runner_required_do_not_mutate_or_reexecute(self):
        for target in ['start', 'execute', 'runner_required']:
            with self.subTest(target=target):
                actions = []

                class Transport:
                    def request(self, method, url, headers, body, timeout):
                        action = url.rsplit('/', 1)[-1]
                        actions.append(action)
                        if action == target:
                            raise ConnectionError('synthetic lost response')
                        data = {'requires_runner': True, 'run': {'id': 'run_synthetic', 'status': 'running'}} if action == 'execute' else active_lease()
                        return HTTPResponse(200, {'content-type': 'application/json'}, json.dumps(data).encode())

                with self.assertRaises(SwarmCoreExecutionUncertainError) as caught:
                    execute_connected_core_acquisition(SwarmClient(base_url='https://synthetic.invalid', transport=Transport()),
                                                       {'run': {'id': 'run_synthetic'}, 'run_lease': {'id': 'lease_synthetic'}})
                self.assertEqual(caught.exception.stage, target)
                self.assertEqual(caught.exception.run_id, 'run_synthetic')
                self.assertFalse(caught.exception.retryable)
                self.assertNotIn('complete', actions)
                self.assertNotIn('release', actions)
                self.assertLessEqual(actions.count('execute'), 1)

    def test_observer_failure_after_known_success_does_not_complete_failed_or_release(self):
        actions = []

        class Transport:
            def request(self, method, url, headers, body, timeout):
                action = url.rsplit('/', 1)[-1]
                actions.append(action)
                data = {'run': {'id': 'run_synthetic', 'status': 'succeeded'}} if action == 'execute' else active_lease()
                return HTTPResponse(200, {'content-type': 'application/json'}, json.dumps(data).encode())

        failure = RuntimeError('synthetic observer failure')

        def observer(_):
            raise failure

        with self.assertRaises(RuntimeError) as caught:
            execute_connected_core_acquisition(SwarmClient(base_url='https://synthetic.invalid', transport=Transport()),
                                               {'run': {'id': 'run_synthetic'}, 'run_lease': {'id': 'lease_synthetic'}}, on_execution=observer)
        self.assertIs(caught.exception, failure)
        self.assertEqual(actions, ['start', 'renew', 'execute'])

    def test_cleanup_is_bounded_when_a_custom_thread_ignores_cancellation(self):
        release = threading.Event()
        renewal = _LeaseRenewal(SwarmClient(base_url='https://synthetic.invalid'), 'run', 'lease', 60, None)
        renewal._thread = threading.Thread(target=release.wait, daemon=True)
        renewal._thread.start()
        try:
            with self.assertRaises(SwarmTimeoutError) as caught:
                renewal.close()
            self.assertEqual(caught.exception.kind, 'lease_cleanup')
            self.assertFalse(caught.exception.retryable)
            self.assertTrue(renewal._stop.is_set())
        finally:
            release.set()
            renewal._thread.join(timeout=2)
        self.assertFalse(renewal._thread.is_alive())
