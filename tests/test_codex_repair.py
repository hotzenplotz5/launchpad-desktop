"""Offline contracts for the optional ChatGPT plan integration."""
from threading import Event
from unittest import TestCase
from unittest.mock import patch
from launchpad_desktop.chatgpt_auth import (authorization_parameters, load_record, save_record,
                                          _record, ChatGPTError, SERVICE)
from launchpad_desktop.codex_repair import (provider_args, provider_environment, _validate_answer,
                                           repair_prompt, add_codex_suggestion)
from launchpad_desktop.launchpad import DetailRow, DetailPage


class MemoryStore:
    def __init__(self):
        self.values = {}
    def get_password(self, service, key):
        return self.values.get((service, key))
    def set_password(self, service, key, value):
        self.values[service, key] = value
    def delete_password(self, service, key):
        del self.values[service, key]


class CodexRepairTests(TestCase):
    def test_registration_and_returning_account(self):
        params = authorization_parameters("urn:uuid:abc", "", "http://127.0.0.1:123/auth/callback",
                                          "state", "nonce", "verifier")
        self.assertEqual(params["client_id"], "dynamic_agent_client")
        self.assertEqual(params["code_challenge_method"], "S256")
        self.assertIn("chatgpt.tokens.use.direct", params["scope"])
        self.assertEqual(params["resource"], "https://api.openai.com/v1")
        self.assertEqual(params["agent_name_hint"], "Launchpad App")
        returned = authorization_parameters("urn:uuid:abc", "oaiapp_test", params["redirect_uri"],
                                            "other", "other", "other")
        self.assertNotIn("agent_name_hint", returned)
        self.assertEqual(returned["client_id"], "oaiapp_test")

    def test_no_plan_scope_no_access(self):
        with self.assertRaises(ChatGPTError):
            _record({"scope": "openid", "token_type": "Bearer", "access_token": "a",
                     "refresh_token": "b", "expires_in": 3600})

    def test_native_store_round_trip_and_rotation(self):
        store = MemoryStore()
        record = {"client_id": "one", "access_token": "x" * 8000, "subject": "user"}
        save_record(record, store)
        self.assertEqual(load_record("one", store), record)
        save_record({"client_id": "one", "subject": "user"}, store)
        self.assertEqual(load_record("one", store), {"client_id": "one", "subject": "user"})
        self.assertEqual(len(store.values), 2)
        self.assertTrue(all(service == SERVICE for service, _ in store.values))

    def test_no_api_key_fallback_and_credential_environment(self):
        args = provider_args("codex")
        self.assertIn('model_provider="openai_chatgpt_plan"', args)
        self.assertIn('model_providers.openai_chatgpt_plan.env_key="ACCESS_TOKEN"', args)
        with patch.dict("os.environ", {"OPENAI_API_KEY": "paid", "GITHUB_TOKEN": "private"}):
            env = provider_environment("oauth", "/temporary")
        self.assertEqual(env["ACCESS_TOKEN"], "oauth")
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("GITHUB_TOKEN", env)

    def test_app_server_protocol_only_returns_completed_thread(self):
        import io
        import json
        from unittest.mock import Mock
        from launchpad_desktop.codex_repair import run_agent
        answer = {"cause": "cause", "solution": "solution", "patch": "", "uncertainty": "check"}
        started = {"thread": {"id": "thread", "ephemeral": True},
                   "modelProvider": "openai_chatgpt_plan", "approvalPolicy": "never",
                   "sandbox": {"type": "readOnly"}}
        def server_messages(thread):
            return [
                {"id": 1, "result": {}}, {"id": 2, "result": thread},
                {"method": "item/completed", "params": {"threadId": "thread", "turnId": "turn",
                    "item": {"type": "agentMessage", "text": json.dumps(answer)}}},
                {"id": 3, "result": {"turn": {"id": "turn"}}},
                {"method": "turn/completed", "params": {"threadId": "thread",
                    "turn": {"id": "turn", "status": "completed"}}}]
        def process(messages):
            proc = Mock()
            proc.poll.return_value = None
            proc.stdout = io.BytesIO(("\n".join(json.dumps(m) for m in messages) + "\n").encode())
            return proc
        proc = process(server_messages(started))
        with patch("launchpad_desktop.codex_repair.subprocess.Popen", return_value=proc):
            self.assertEqual(run_agent("codex", "oauth", "model", "context", Event()), answer)
        sent = [json.loads(call.args[0]) for call in proc.stdin.write.call_args_list]
        self.assertEqual([item["method"] for item in sent],
                         ["initialize", "initialized", "thread/start", "turn/start"])
        self.assertEqual(sent[2]["params"]["environments"], [])
        self.assertEqual(sent[3]["params"]["environments"], [])
        wrong = process(server_messages(dict(started, modelProvider="openai")))
        with patch("launchpad_desktop.codex_repair.subprocess.Popen", return_value=wrong):
            with self.assertRaises(ChatGPTError):
                run_agent("codex", "oauth", "model", "context", Event())
        self.assertEqual(len(wrong.stdin.write.call_args_list), 3)

    def test_reference_content_is_distinct_from_target_preimage(self):
        from launchpad_desktop.package_refresh import RepairReferenceRow
        row = RepairReferenceRow(("Reference file", "tools/helper.py", ""),
                                 path="tools/helper.py", content="original script")
        page = DetailPage("Packaging analysis", (), (row,), 0, False)
        prompt = repair_prompt(page)
        self.assertIn("REFERENCE FILE (not target preimage) tools/helper.py", prompt)
        self.assertIn("original script", prompt)
        self.assertNotIn("TARGET FILE tools/helper.py", prompt)

    def test_context_and_advisory_only(self):
        page = DetailPage("Packaging analysis", ("Check", "Evidence", "Link"),
                          (DetailRow(("Build error evidence", "missing header\nAuthorization: secret123", "")),),
                          0, False)
        prompt = repair_prompt(page)
        self.assertIn("missing header", prompt)
        self.assertNotIn("secret123", prompt)
        with patch("launchpad_desktop.codex_repair.codex_executable", return_value="codex"), \
             patch("launchpad_desktop.codex_repair.access_for", return_value="oauth"), \
             patch("launchpad_desktop.codex_repair.select_model", return_value="test"), \
             patch("launchpad_desktop.codex_repair.run_agent",
                   return_value={"cause": "cause", "solution": "solution", "patch": "diff", "uncertainty": "check"}):
            result = add_codex_suggestion(page, ("one", ""), Event())
        self.assertEqual(result.rows[1].cells[0], "AI candidate diff (not applied)")
        self.assertEqual(result.rows[-1], page.rows[0])
        self.assertFalse(any(hasattr(row, "reviewed") for row in result.rows))
        with self.assertRaises(ChatGPTError):
            _validate_answer('{"cause":"incomplete"}')

    def test_related_log_is_advisory_only(self):
        page = DetailPage("Packaging analysis", ("Check", "Evidence", "Link"),
                          (DetailRow(("Related build error evidence", "other build failed", "")),), 0, False)
        with patch("launchpad_desktop.codex_repair.codex_executable", return_value="codex"), \
             patch("launchpad_desktop.codex_repair.access_for", return_value="oauth"), \
             patch("launchpad_desktop.codex_repair.select_model", return_value="test"), \
             patch("launchpad_desktop.codex_repair.run_agent",
                   return_value={"cause": "cause", "solution": "solution", "patch": "diff", "uncertainty": ""}) as run, \
             patch("launchpad_desktop.package_refresh.prepare_codex_repair") as prepare:
            result = add_codex_suggestion(page, ("one", ""), Event())
        self.assertIn("advisory only", run.call_args.args[3])
        self.assertFalse(any(row.cells[0] == "AI candidate diff (not applied)" for row in result.rows))
        prepare.assert_not_called()

    def test_codex_does_not_replace_verified_original_recovery(self):
        from launchpad_desktop.package_refresh import PackagingRepair, RepairExistingSourceRow
        target = PackagingRepair("owner/demo", "main", "a"*40, "b"*40, "", "", "", "id")
        existing = RepairExistingSourceRow(("Vorhandener neuer Quellstand", "confirmed", ""), reviewed=target)
        page = DetailPage("Packaging analysis", (), (DetailRow(("Missing install files", "tools/helper.sh", "")), existing), 0, False)
        with patch("launchpad_desktop.codex_repair.codex_executable", return_value="codex"), \
             patch("launchpad_desktop.codex_repair.access_for", return_value="oauth"), \
             patch("launchpad_desktop.codex_repair.select_model", return_value="test"), \
             patch("launchpad_desktop.codex_repair.run_agent",
                   return_value={"cause": "cause", "solution": "solution", "patch": "unnecessary", "uncertainty": ""}) as run:
            result = add_codex_suggestion(page, ("one", ""), Event())
        self.assertIn(existing, result.rows)
        run.assert_not_called()
        self.assertFalse(any(row.cells[0] == "AI candidate diff (not applied)" for row in result.rows))

    def test_superseded_build_does_not_open_codex_or_oauth(self):
        from launchpad_desktop.package_refresh import RepairSupersededRow
        page = DetailPage("Packaging analysis", (), (RepairSupersededRow(("Historical", "new", "")),), 0, False)
        with patch("launchpad_desktop.codex_repair.access_for") as access, \
             patch("launchpad_desktop.codex_repair.run_agent") as run:
            self.assertIs(add_codex_suggestion(page, ("one", ""), Event()), page)
        access.assert_not_called()
        run.assert_not_called()

    def test_codex_suggestion_connects_to_reviewed_repair(self):
        from launchpad_desktop.package_refresh import PackagingRepairRow, RepairSourceRow
        source = RepairSourceRow(("Exact repair source", "owner/demo", ""),
                                 preimages=(("debian/control", "Source: demo\n"),))
        page = DetailPage("Packaging analysis", ("Check", "Evidence", "Link"),
                          (DetailRow(("Build error evidence", "missing header", "")), source), 0, False)
        self.assertIn("TARGET FILE debian/control", repair_prompt(page))
        reviewed = PackagingRepairRow(("Geprüfter KI-Reparaturvorschlag", "diff", ""))
        with patch("launchpad_desktop.codex_repair.codex_executable", return_value="codex"), \
             patch("launchpad_desktop.codex_repair.access_for", return_value="oauth"), \
             patch("launchpad_desktop.codex_repair.select_model", return_value="test"), \
             patch("launchpad_desktop.codex_repair.run_agent",
                   return_value={"cause": "cause", "solution": "solution", "patch": "diff", "uncertainty": ""}), \
             patch("launchpad_desktop.package_refresh.prepare_codex_repair", return_value=reviewed) as prepare:
            result = add_codex_suggestion(page, ("one", ""), Event())
        self.assertIn(reviewed, result.rows)
        self.assertEqual(prepare.call_args.args[:2], (page, "diff"))

