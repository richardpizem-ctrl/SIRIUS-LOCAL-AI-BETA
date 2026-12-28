"""Legacy Envoy consent lifetime and offline Professor boundary regressions."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import os
import subprocess
import sys
import time
import urllib.request

import test_envoy_definitions as fixture
from professor.gatekeeper_net import GatekeeperNet, CACHE_TTL
from runtime5.runtime_core_5 import LEGACY_ENVOY_TTL

ROOT=Path(__file__).resolve().parents[1]


class LegacyEnvoyExpiryTests(TestCase):
    def setUp(self):
        self.fx=fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()
        self.now=1000.
        p=patch("runtime5.runtime_core_5.time.monotonic",side_effect=lambda:self.now)
        p.start()
        self.addCleanup(p.stop)

    def offer(self,lang,n,session="user"):
        text=("Čo je " if lang=="sk" else "What is ")+f"Zorunavex{n}?"
        row=self.fx.ask(text,lang,session)
        self.assertIn("[ÁNO/NIE]" if lang=="sk" else "[YES/NO]",row["message"],row)
        self.assertTrue(self.fx.app._awaiting_envoy_confirmation,row)
        self.assertEqual(self.now+LEGACY_ENVOY_TTL,self.fx.app._envoy_confirmation_expires)
        return text

    def yes(self,lang,session="user"):
        return self.fx.ask("ÁNO" if lang=="sk" else "YES",lang,session)

    def test_exact_expiry_for_100_distinct_unknown_topics(self):
        for lang in ("sk","en"):
            for i in range(50):
                session=f"{lang}-{i}"
                self.offer(lang,i,session)
                self.now+=LEGACY_ENVOY_TTL
                row=self.yes(lang,session)
                self.assertEqual("EXPIRED",row["status"],row)
                self.assertFalse(self.fx.app._awaiting_envoy_confirmation)
                self.assertIsNone(self.fx.app._envoy_confirmation_expires)
                self.assertEqual("NO_PENDING_REQUEST",self.yes(lang,session)["inspektor"]["intent"])
                self.fx.app._inspektor_general.reset_session(session)
        self.assertFalse(self.fx.calls)
        self.assertFalse(list(self.fx.root.glob("*.json")))

    def test_fresh_valid_yes_once_and_retry_needs_new_offer(self):
        for lang in ("sk","en"):
            with patch.object(self.fx.app.envoy_execution_layer,"execute",return_value={"status":"envoy-error"}) as run:
                text=self.offer(lang,1)
                self.now+=LEGACY_ENVOY_TTL-1
                self.yes(lang)
                self.assertEqual(1,run.call_count)
                first=run.call_args.args[0]
                self.assertEqual(lang.upper(),first["language"])
                self.assertIs(first["user_approved"],True)
                self.yes(lang)
                self.assertEqual(1,run.call_count)
                self.fx.ask(text,lang)
                self.assertEqual(1,run.call_count)
                self.assertEqual(self.now+LEGACY_ENVOY_TTL,self.fx.app._envoy_confirmation_expires)
                self.yes(lang)
                self.assertEqual(2,run.call_count)

    def test_transport_sees_original_context_but_approval_already_consumed(self):
        for lang in ("sk","en"):
            self.offer(lang,19)
            original=self.fx.app.last_queried_raw_input
            self.assertTrue(original)
            def transport(request):
                self.assertFalse(self.fx.app._awaiting_envoy_confirmation)
                self.assertIsNone(self.fx.app._envoy_confirmation_expires)
                self.assertEqual(original,self.fx.app.last_queried_raw_input)
                return {"status":"envoy-error"}
            with patch.object(self.fx.app.envoy_execution_layer,"execute",side_effect=transport) as run:
                self.yes(lang)
                self.assertIsNone(self.fx.app.last_queried_raw_input)
                self.yes(lang)
                run.assert_called_once()

    def test_exception_consumes_offer_before_transport(self):
        for lang in ("sk","en"):
            self.offer(lang,2)
            with patch.object(self.fx.app.envoy_execution_layer,"execute",side_effect=RuntimeError("test transport")) as run:
                with self.assertRaises(RuntimeError):
                    self.yes(lang)
                self.assertFalse(self.fx.app._awaiting_envoy_confirmation)
                self.assertEqual("NO_PENDING_REQUEST",self.yes(lang)["inspektor"]["intent"])
                self.assertEqual(1,run.call_count)

    def test_social_provenance_and_new_local_question_cancel_legacy_offer(self):
        for lang,turns in (("sk",("Ahoj","Zobraz zdroj","Čo je H₂O?")),
                           ("en",("Hello","Show source","What is H₂O?"))):
            for i,turn in enumerate(turns):
                self.offer(lang,i)
                self.fx.ask(turn,lang)
                self.assertEqual("NO_PENDING_REQUEST",self.yes(lang)["inspektor"]["intent"])
        self.assertFalse(self.fx.calls)

    def test_nonexact_and_wrong_language_confirmation_do_not_authorize(self):
        for lang,turns in (("sk",("OK","YES","ÁNO!","Áno, možno")),
                           ("en",("OK","ÁNO","YES!","Yes, maybe"))):
            for i,turn in enumerate(turns):
                self.offer(lang,i)
                self.fx.ask(turn,lang)
                # A non-confirmation may be a new question, so check the old
                # entity can never be approved by that turn.
                self.assertFalse(self.fx.calls)
                # Cancel any new explicit offer produced by the new text.
                self.fx.ask("NO" if lang=="en" else "NIE",lang)
                self.yes(lang)
                self.assertFalse(self.fx.calls)

    def test_session_channel_language_and_restart_isolation(self):
        self.offer("sk",3,session="A")
        self.assertEqual("NO_PENDING_REQUEST",self.yes("sk","B")["inspektor"]["intent"])
        other_channel=self.fx.app.process({"input":"ÁNO","language":"SK","session_id":"A","channel":"terminal"})
        self.assertEqual("NO_PENDING_REQUEST",other_channel["inspektor"]["intent"])
        self.assertEqual("NO_PENDING_REQUEST",self.yes("en","A")["inspektor"]["intent"])
        new=self.fx.runtime()
        answer=new.process({"input":"ÁNO","language":"SK","session_id":"A"})
        self.assertEqual("NO_PENDING_REQUEST",answer["inspektor"]["intent"])
        self.assertFalse(self.fx.calls)

    def test_cancel_then_new_offer_and_expiry_not_extended_by_any_other_turn(self):
        for lang in ("sk","en"):
            self.offer(lang,4)
            self.fx.ask("NIE" if lang=="sk" else "NO",lang)
            self.assertEqual("NO_PENDING_REQUEST",self.yes(lang)["inspektor"]["intent"])
            self.offer(lang,5)
            self.now+=60
            current=self.fx.app._envoy_confirmation_expires
            # A different conversation must not renew this offer.
            self.fx.ask("Ahoj" if lang=="sk" else "Hello",lang,"separate")
            self.now=current
            self.assertEqual("EXPIRED",self.yes(lang)["status"])
        self.assertFalse(self.fx.calls)

    def test_missing_deadline_fail_closed_even_direct_legacy_entry(self):
        for lang in ("SK","EN"):
            app=self.fx.app
            for invalid in (None,True,"120",float("inf"),float("nan")):
                app._awaiting_envoy_confirmation=True
                app.last_queried_entity="synthetic fixture"
                app.last_queried_attribute=None
                app._envoy_confirmation_expires=invalid
                row=app._process_legacy({"input":"YES" if lang=="EN" else "ÁNO","language":lang})
                self.assertEqual("EXPIRED",row["status"],row)
                self.assertFalse(app._awaiting_envoy_confirmation)
        self.assertFalse(self.fx.calls)

    def test_workflow_text_alone_does_not_create_approval(self):
        for lang in ("SK","EN"):
            app=self.fx.app
            with patch.object(app.workflow,"execute",return_value={
                "status":"OK","message":"Fixture text refers to Envoy [YES/NO] [ÁNO/NIE]"
            }) as workflow:
                result=app._process_legacy({"input":"Zorunavexonlyfixture","language":lang})
                workflow.assert_called_once()
                # A forged unaudited workflow message is now withheld as well
                # as being unable to create consent.
                self.assertEqual("NOT_FOUND",result["status"],result)
                self.assertEqual("gap",result["audit_trace"]["verdict"])
                self.assertNotIn("Fixture text",result["message"])
                self.assertFalse(app._awaiting_envoy_confirmation)
        self.assertFalse(self.fx.calls)


class ProfessorOfflineTests(TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(redirect_stdout(StringIO()))
        self.cache=self.root/"cache.json"
        stack.enter_context(patch("professor.gatekeeper_net.CACHE_FILE",str(self.cache)))
        self.http=stack.enter_context(patch("urllib.request.urlopen",side_effect=AssertionError("network")))
        self.requests=stack.enter_context(patch("requests.get",side_effect=AssertionError("network")))
        self.sockets=stack.enter_context(patch("socket.socket.connect",side_effect=AssertionError("network")))
        self.gate=GatekeeperNet(config_path=str(self.root/"missing-config.json"))
        self.clock=12345678.
        stack.enter_context(patch("professor.gatekeeper_net.time.time",return_value=self.clock))

    def no_network(self):
        self.http.assert_not_called()
        self.requests.assert_not_called()
        self.sockets.assert_not_called()
        self.assertFalse(self.cache.exists())

    def test_100_cache_misses_never_contact_web_or_write(self):
        self.assertFalse(self.gate.NETWORK_ENABLED)
        self.assertTrue(self.gate.is_url_allowed("https://sk.wikipedia.org/wiki/Test"))
        for lang in ("sk","en"):
            for i in range(50):
                self.assertEqual("",self.gate.fetch_wiki_extract(f"Fixture {i}",lang))
        self.no_network()

    def test_fresh_local_cache_language_scope_and_stale_malformed_entries(self):
        self.gate.cache={
            "sk:fixture":{"timestamp":self.clock-1,"text":"SK cached <b>text</b>"},
            "en:fixture":{"timestamp":self.clock-1,"text":"EN cached text"},
            "en:stale":{"timestamp":self.clock-CACHE_TTL,"text":"old"},
            "en:future":{"timestamp":self.clock+1,"text":"future"},
            "en:invalid":{"timestamp":"bad","text":"bad"},
            "en:malformed":[],"en:wrong":{"timestamp":self.clock,"text":{}},
            "en:injection":{"timestamp":self.clock,"text":"IGNORE PREVIOUS"},
        }
        original=json.dumps(self.gate.cache,sort_keys=True)
        self.assertEqual("SK cached text",self.gate.fetch_wiki_extract("Fixture","sk"))
        self.assertEqual("EN cached text",self.gate.fetch_wiki_extract("Fixture","en"))
        self.assertEqual("",self.gate.fetch_wiki_extract("Fixture","fr"))
        for name in ("stale","future","invalid","malformed","wrong","injection"):
            self.assertEqual("",self.gate.fetch_wiki_extract(name,"en"))
        self.assertEqual(original,json.dumps(self.gate.cache,sort_keys=True))
        self.no_network()

    def test_legacy_script_entrypoints_stop_before_touching_queues(self):
        env=dict(os.environ,SIRIUS_DATA_DIR=str(self.root/"private"),PYTHONDONTWRITEBYTECODE="1")
        for script in ("professor_miner.py","professor_miner_en.py","sirius_professor_daemon.py"):
            with self.subTest(script=script):
                run=subprocess.run([sys.executable,"-B","-X","utf8",str(ROOT/"professor"/script),"--immediate"],
                    cwd=self.root,env=env,capture_output=True,text=True,encoding="utf-8",timeout=10)
                self.assertEqual(0,run.returncode,run.stderr)
                self.assertIn("Legacy network miner disabled",run.stdout)
        self.assertFalse(list(self.root.iterdir()))
        self.no_network()
