"""D22: invariantes da bancada. O ensaio longo roda separadamente, em processos reais."""
import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("triade_d22_lab", BASE / "exemplos/triade_d22_lab.py")
lab = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lab)

class D22(unittest.TestCase):
    def test_fixture_only_eight_static_criteria_and_six_capabilities(self):
        m = lab.mission()
        tasks = lab.plan(m)
        self.assertEqual([t["id"] for t in tasks], lab.TASKS)
        self.assertEqual({t["capability"] for t in tasks}, lab.CAPS)
        self.assertEqual(m["allowed_effects"], ["read_only"])
        self.assertEqual(m["budget"]["max_attempts_per_task"], 1)
        self.assertEqual({t["criterion"]["arguments"]["path"] for t in tasks}, {"a.txt"})

    def test_approval_requires_actual_boolean(self):
        native = "windows" if os.name == "nt" else "posix"
        for token in (False, None, 1, "true"):
            with self.subTest(token=token), self.assertRaises(PermissionError):
                lab.run_lab(native, approved=token)

    def test_explicit_platform_never_switches(self):
        native = "windows" if os.name == "nt" else "posix"
        incompatible = "posix" if native == "windows" else "windows"
        self.assertIn(native, lab.select_profile(native))
        with self.assertRaises(RuntimeError):
            lab.select_profile(incompatible)
        r = subprocess.run([sys.executable, str(BASE / "exemplos/triade_d22_lab.py"),
                            "--allow-lab", "--profile", incompatible],
                           capture_output=True, timeout=10)
        self.assertEqual(r.returncode, 2, r.stderr.decode())
        self.assertIn(b'"executed": false', r.stdout)

    def test_denied_guard_requires_expected_error(self):
        with self.assertRaises(AssertionError):
            lab.denied(lambda: None)
        with self.assertRaises(ValueError):
            lab.denied(lambda: (_ for _ in ()).throw(ValueError("other exception")))
