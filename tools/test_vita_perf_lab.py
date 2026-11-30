import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
import vita_perf_lab as lab

class LabTests(unittest.TestCase):
    def test_paired_runs_and_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"run"
            lab.generate(p,"ux0:data/VitaPS2/games/test.iso",90,20,2,"quick","scene","abc",False)
            m=json.loads((p/"manifest.json").read_text())
            self.assertEqual(len(m["cases"]),20)
            self.assertEqual(m["cases"][0]["profile"],"baseline")
            self.assertEqual(m["cases"][1]["settings"]["vurec"],0)
            self.assertEqual(m["cases"][10]["profile"],"vu_sched_8")
            self.assertNotIn("load_state",m["cases"][0]["settings"])
            for c in m["cases"]:
                self.assertEqual(c["settings"]["frame_skip"],0)
                self.assertEqual(c["settings"]["auto_tune"],0)
            with self.assertRaises(FileExistsError):
                lab.generate(p,"ux0:test.iso",90,20,2,"quick","scene","abc",False)

    def test_summary_excludes_incomplete_unreviewed_and_unstable_clock(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"run"
            lab.generate(p,"ux0:test.iso",60,15,2,"quick","scene","abc",False)
            m=json.loads((p/"manifest.json").read_text())
            for c in m["cases"]:
                d=p/c["id"]
                if c["paired_variant"]!="vu_legacy":
                    continue
                fps=2 if c["profile"]=="baseline" else 3
                (d/"perf.csv").write_text("t,game_fps,arm_mhz\n"+"".join(f"{t},{fps},500\n" for t in range(15,60)))
                (d/"review.json").write_text(json.dumps(dict(scene="scene",build="abc",graphics_ok=True,audio_ok=True,progress_ok=True,no_crash=True)))
            with contextlib.redirect_stdout(io.StringIO()):
                lab.summarize(p)
            r=json.loads((p/"summary.json").read_text())
            self.assertEqual(r["ranking"][0]["profile"],"vu_legacy")
            self.assertEqual(r["ranking"][0]["median_delta_pct"],50)
            d=p/m["cases"][1]["id"]
            (d/"review.json").unlink()
            self.assertEqual(lab.inspect(d,m)["status"],"needs_review")
            (d/"perf.csv").write_text("t,game_fps,arm_mhz\n15,3,500\n")
            self.assertEqual(lab.inspect(d,m)["status"],"incomplete")

if __name__=="__main__":
    unittest.main()
