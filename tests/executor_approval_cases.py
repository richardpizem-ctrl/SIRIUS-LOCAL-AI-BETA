"""Replay checks for the real Executor. Never invoke real OS operations."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout, ExitStack
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch
import hashlib
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "COLNIK-6.x", ROOT / "COLNIK-6.x" / "EXECUTE"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import executor
from colnik_manager import Colnik
from executor_rules import SAFE_ACTIONS
from executor_actions import execute_action as real_action


def replay_executor(claims):
    # Isolate the persistent replay guard; issuer checks are tested separately.
    return executor.Executor(claims, approval_check=lambda decision, route: True)


class ExecutorApprovalTests(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(TemporaryDirectory()))
        self.claims = self.root / "executor_claims"
        stack.enter_context(redirect_stdout(StringIO()))
        self.run = stack.enter_context(patch.object(executor, "execute_action", return_value="fixture"))
        self.trash = stack.enter_context(patch("trash_approval.execute_confirmed_file"))
        for logger in ("info", "warning", "error", "executed"):
            stack.enter_context(patch.object(executor, logger))
        self.app = replay_executor(self.claims)

    def approved(self, request_id="fixture-1", action="READ", **extra):
        return dict(request_id=request_id, status="APPROVED", action=action, params={}, **extra)

    def denied(self, result):
        self.assertEqual("DENIED", result.get("status"), result)

    def count(self, expected):
        self.assertEqual(expected, self.run.call_count)

    def test_many_distinct_approvals_and_three_replays_each(self):
        for i in range(100):
            row = self.approved(f"fixture-{i}")
            self.assertEqual("fixture", self.app.execute(row)["result"])
            for _ in range(3):
                self.denied(self.app.execute(row))
        self.count(100)
        self.assertEqual(100, len(list(self.claims.iterdir())))

    def test_nonapproved_and_missing_id_never_execute_or_consume(self):
        for status in ("WAITING_CONFIRMATION", "DENIED", "REJECTED", "EXPIRED", "ALLOW", None):
            row = dict(self.approved(), status=status)
            self.denied(self.app.execute(row))
        for bad in (None, "", " ", " padded ", "AUTO", 42, False, "\ncontrol", "a" * 257):
            self.denied(self.app.execute(self.approved(bad)))
        self.count(0)
        self.assertFalse(self.claims.exists())
        self.assertEqual("fixture", self.app.execute(self.approved())["result"])

    def test_all_supported_actions_same_id_share_one_ledger(self):
        self.app.execute(self.approved(action="READ"))
        for action in SAFE_ACTIONS:
            self.denied(self.app.execute(self.approved(action=action)))
        self.count(1)

    def test_payload_change_same_id_rejected(self):
        row = self.approved()
        self.app.execute(row)
        self.denied(self.app.execute(dict(row, params={"file": "different fixture"})))
        self.count(1)

    def test_failed_action_consumes_and_fresh_id_works(self):
        self.run.side_effect = RuntimeError("simulated failure")
        with self.assertRaises(RuntimeError):
            self.app.execute(self.approved())
        self.run.side_effect = None
        self.denied(self.app.execute(self.approved()))
        self.assertEqual("fixture", self.app.execute(self.approved("fresh-id"))["result"])
        self.count(2)

    def test_interruption_after_claim_consumes_approval(self):
        self.run.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.app.execute(self.approved())
        self.run.side_effect = None
        self.denied(replay_executor(self.claims).execute(self.approved()))
        self.count(1)

    def test_partial_marker_and_restart(self):
        self.claims.mkdir()
        (self.claims / (hashlib.sha256(b"partial").hexdigest()+".claim")).touch()
        self.denied(self.app.execute(self.approved("partial")))
        self.app.execute(self.approved("previous-run"))
        self.denied(replay_executor(self.claims).execute(self.approved("previous-run")))
        self.count(1)

    def test_unavailable_claim_directory_fail_closed(self):
        self.claims.write_text("not a directory", encoding="utf-8")
        self.denied(self.app.execute(self.approved()))
        self.count(0)

    def test_durable_write_failure_fails_closed_even_after_retry(self):
        with patch.object(executor.os,"fsync",side_effect=OSError("simulated disk failure")):
            self.denied(self.app.execute(self.approved()))
        self.denied(self.app.execute(self.approved()))
        self.count(0)

    def test_threads_across_executor_instances(self):
        barrier=Barrier(16)
        def run(_):
            app=replay_executor(self.claims)
            barrier.wait(timeout=10)
            return app.execute(self.approved())
        with ThreadPoolExecutor(max_workers=16) as pool:
            rows=list(pool.map(run,range(16)))
        self.assertEqual(15,sum(r.get("status")=="DENIED" for r in rows))
        self.count(1)

    def test_separate_python_processes_and_restart(self):
        script = """
import json,sys,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,sys.argv[1])
import executor
app=executor.Executor(sys.argv[2], approval_check=lambda decision, route: True)
while not Path(sys.argv[3]).exists():
    time.sleep(.01)
with patch.object(executor,'execute_action',return_value='mocked') as call, patch.object(executor,'executed'):
    result=app.execute({'request_id':'separate-processes','status':'APPROVED','action':'READ','params':{}})
    print(json.dumps({'called':call.call_count,'status':result.get('status','OK')}))
"""
        processes=[]
        ready=self.root/"start"
        env=dict(os.environ,SIRIUS_DATA_DIR=str(self.root),PYTHONDONTWRITEBYTECODE="1")
        try:
            for _ in range(6):
                processes.append(subprocess.Popen([sys.executable,"-B","-X","utf8","-c",script,
                    str(ROOT/"COLNIK-6.x"/"EXECUTE"),str(self.claims),str(ready)],
                    cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8"))
            ready.touch()
            rows=[]
            for proc in processes:
                out,err=proc.communicate(timeout=30)
                self.assertEqual(0,proc.returncode,err)
                rows.append(json.loads(out.splitlines()[-1]))
            self.assertEqual(1,sum(r["called"] for r in rows))
            self.assertEqual(5,sum(r["status"]=="DENIED" for r in rows))
            self.denied(self.app.execute(self.approved("separate-processes")))
            self.count(0)
        finally:
            for proc in processes:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=10)

    def test_ipc_replays_and_colnik_share_ledger(self):
        colnik=Colnik(str(self.root/"responses.json"))
        def issued(request_id):
            proposal={"request_id":request_id,"origin":"USER","action":"READ",
                      "target":str(self.root/"fixture"),"payload":{}}
            ready=colnik.begin_confirmation(proposal)
            self.assertEqual("WAITING_CONFIRMATION",ready["status"])
            return colnik.finish_confirmation(proposal,ready["approval_id"],True)
        row=issued("shared")
        colnik.executor.execute(row)
        distinct=issued("second")
        with patch.object(executor,"RESPONSES_PATH",str(self.root/"responses.json")), \
             patch.object(executor,"load_responses",return_value=[row,distinct,distinct]), \
             patch.object(executor,"save_feedback") as save:
            executor.process_responses(colnik.executor)
            self.assertEqual(["second"],[r["request_id"] for r in save.call_args.args[0]])
            executor.process_responses(colnik.executor)
            self.assertEqual([],save.call_args.args[0])
        self.count(2)
        self.denied(colnik.executor.execute(distinct))

    def test_trash_and_normal_routes_share_ledger(self):
        row=self.approved("trash",action="DELETE")
        self.app.execute_trash_file(row,self.root)
        with self.assertRaises(ValueError):
            replay_executor(self.claims).execute_trash_file(row,self.root)
        self.denied(self.app.execute(self.approved("trash")))
        self.trash.assert_called_once()
        self.count(0)
        self.app.execute(self.approved("normal"))
        with self.assertRaises(ValueError):
            self.app.execute_trash_file(self.approved("normal",action="MOVE"),self.root)
        self.count(1)
        self.trash.assert_called_once()

    def test_trash_failure_consumes_and_invalid_status_does_not_execute(self):
        row=self.approved(action="DELETE")
        with self.assertRaises(ValueError):
            self.app.execute_trash_file(dict(row,status="DENIED"),self.root)
        self.trash.assert_not_called()
        self.trash.side_effect=ValueError("simulated error")
        with self.assertRaises(ValueError):
            self.app.execute_trash_file(row,self.root)
        self.trash.side_effect=None
        with self.assertRaises(ValueError):
            self.app.execute_trash_file(row,self.root)
        self.trash.assert_called_once()

    def test_real_file_move_never_repeats_even_after_source_is_recreated(self):
        source=self.root/"source.txt"
        target=self.root/"target"
        target.mkdir()
        source.write_text("first dummy file",encoding="utf-8")
        row=dict(self.approved("real-move",action="MOVE"),params={"files":[str(source)],"destination":str(target)})
        with patch.object(executor,"execute_action",wraps=real_action) as real:
            self.app.execute(row)
            self.assertFalse(source.exists())
            self.assertEqual("first dummy file",(target/"source.txt").read_text(encoding="utf-8"))
            source.write_text("second dummy file",encoding="utf-8")
            self.denied(replay_executor(self.claims).execute(row))
            self.assertEqual("second dummy file",source.read_text(encoding="utf-8"))
            self.assertEqual("first dummy file",(target/"source.txt").read_text(encoding="utf-8"))
            real.assert_called_once()

    def test_unsafe_actions_not_enabled_by_replay_guard(self):
        for action in ("DELETE","EXECUTE_SYSTEM","SHUTDOWN","RESTART","SYSTEM_CHANGE"):
            self.denied(self.app.execute(self.approved(action=action)))
        self.count(0)
        self.assertFalse(self.claims.exists())

    def test_marker_contains_no_payload_or_raw_id(self):
        row=self.approved("private-fixture-title")
        self.app.execute(dict(row,params={"text":"private-fixture-note"}))
        markers=list(self.claims.iterdir())
        self.assertEqual(1,len(markers))
        self.assertEqual(b"consumed\n",markers[0].read_bytes())
        self.assertNotIn("private-fixture-title",markers[0].name)
