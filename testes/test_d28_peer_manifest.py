"""Verifica a ABI D28 de três checkouts candidatos exatos; somente leitura."""
from pathlib import Path
import hashlib
import json
import unittest

HERE=Path(__file__).resolve().parents[1]
PEERS=((HERE,"impeto"),(HERE.parent/"EXEGESE","exegese"),(HERE.parent/"EXECUTOR-UNIVERSAL","executor_universal"))
KINDS=("command.schema.json","mission.schema.json","result.schema.json","wire.schema.json")
VERSION="0.1.0-d28.candidate.1"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def manifest(root):
    return json.loads((root/"contratos/MANIFEST-D28.json").read_text(encoding="utf-8"))

def observed(root,module):
    return {"runtime_candidate":(root/"VERSION").read_text(encoding="utf-8").strip(),
            "sha256":{kind:sha((root/"contratos"/kind).read_bytes()) for kind in KINDS},
            "shared_proof_sha256":sha((root/"programa"/module/"proof.py").read_bytes()),
            "shared_goal_logic_sha256":sha((root/"programa"/module/"goal_logic.py").read_bytes())}

def admitted(m,o):
    fields={"runtime_candidate","sha256","shared_proof_sha256","shared_goal_logic_sha256"}
    return (isinstance(m,dict) and m.get("schema_version")=="1.0.0" and
            m.get("runtime_candidate")==VERSION and
            all(m.get(k)==o.get(k) for k in fields))

class D28PeerManifest(unittest.TestCase):
    def test_candidate_manifests_identical(self):
        manifests=[manifest(root) for root,_ in PEERS]
        self.assertTrue(all(m==manifests[0] for m in manifests[1:]))
    def test_exact_schema_proof_and_goal_bytes(self):
        for root,module in PEERS:
            with self.subTest(module=module):
                self.assertTrue(admitted(manifest(root),observed(root,module)))
    def test_drift_refused_not_mislabeled(self):
        root,module=PEERS[0];m=manifest(root);o=observed(root,module)
        self.assertTrue(admitted(m,o))
        for k in ("shared_proof_sha256","shared_goal_logic_sha256","runtime_candidate"):
            with self.subTest(k=k):
                self.assertFalse(admitted(m,{**o,k:"not-equivalent"}))
        self.assertFalse(admitted(m,{**o,"sha256":{**o["sha256"],"wire.schema.json":"0"*64}}))
    def test_schema_version_refused(self):
        root,module=PEERS[0];m=manifest(root);o=observed(root,module)
        self.assertFalse(admitted({**m,"schema_version":"2.0.0"},o))
if __name__=="__main__":unittest.main(verbosity=2)
