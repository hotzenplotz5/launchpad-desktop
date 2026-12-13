"""Offline contract checks for the pinned p4a Gradle retry patch."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


spec = importlib.util.spec_from_file_location(
    "android_deployment_retry", Path(__file__).resolve().parents[1] / "probe" / "configure_deployment.py")
deployment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deployment)


class GradleFailure(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.stdout = message.encode("utf-8")
        self.stderr = b""


class GradleRetryTests(unittest.TestCase):
    def assemble(self, effect):
        source = ('def assemble(gradlew, gradle_task, env):\n'
                  '            output = shprint(gradlew, "clean", gradle_task, _tail=20,\n'
                  '                             _critical=True, _env=env)\n'
                  '            return output\n')
        runner = Mock(side_effect=effect)
        namespace = {"shprint": runner, "sh": SimpleNamespace(ErrorReturnCode=GradleFailure),
                     "warning": Mock()}
        exec(compile(deployment.patch_gradle_retry(source), "<gradle-contract>", "exec"), namespace)
        return namespace["assemble"], runner

    def test_only_maven_429_retries_assembly_once(self):
        error = GradleFailure("Could not GET 'https://repo.maven.apache.org/maven2/example.pom'. Received status code 429 from server")
        assemble, runner = self.assemble([error, "success"])
        with patch("time.sleep") as delay:
            self.assertEqual(assemble("gradlew", "assembleDebug", {}), "success")
        self.assertEqual(runner.call_count, 2)
        delay.assert_called_once_with(30)

    def test_other_failures_are_not_retried(self):
        for message in ("compile error", "https://example.invalid/ HTTP 429",
                        "https://repo.maven.apache.org/maven2/a HTTP 403"):
            with self.subTest(message=message):
                assemble, runner = self.assemble([GradleFailure(message)])
                with patch("time.sleep") as delay, self.assertRaises(GradleFailure):
                    assemble("gradlew", "assembleDebug", {})
                self.assertEqual(runner.call_count, 1)
                delay.assert_not_called()

    def test_persistent_rate_limit_fails_after_two_attempts(self):
        error = GradleFailure("https://repo.maven.apache.org/maven2/example.pom HTTP 429")
        assemble, runner = self.assemble([error, error])
        with patch("time.sleep") as delay, self.assertRaises(GradleFailure):
            assemble("gradlew", "assembleDebug", {})
        self.assertEqual(runner.call_count, 2)
        delay.assert_called_once_with(30)

    def test_normal_success_does_not_retry(self):
        assemble, runner = self.assemble(["success"])
        with patch("time.sleep") as delay:
            self.assertEqual(assemble("gradlew", "assembleDebug", {}), "success")
        self.assertEqual(runner.call_count, 1)
        delay.assert_not_called()
