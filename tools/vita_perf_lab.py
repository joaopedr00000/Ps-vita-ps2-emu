#!/usr/bin/env python3
"""VitaPS2 lab: generate offline test cases and summarize real-device telemetry."""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path

# Each variant changes one variable relative to the baseline. Verification
# modes are diagnostic only, never performance candidates.
PROFILES = {
    "baseline": {},
    "vu_legacy": {"vurec": 0},
    "vu_no_chain": {"vurec_chain": 0},
    "vu_no_regions": {"vurec_regions": 0},
    "vu_sched_off": {"vurec_sched": 0},
    "vu_sched_4": {"vurec_sched": 4},
    "vu_sched_8": {"vurec_sched": 8},
    "vu_no_promote": {"vurec_promote": 0},
    "vu_verify": {"vurec": 2},
    "ee_tier2_off": {"tier2": 0},
    "ee_tier2_native": {"tier2": 1},
    "ee_tier2_interpret": {"tier2": 2},
    "ee_safe_jit": {"safe_jit": 1},
    "ee_no_regions": {"jit_regions": 0},
    "vu_sync": {"vu1_async": 0},
    "vu_single_thread": {"threaded_vu1": 0, "vu1_async": 0},
    "spu_single_thread": {"threaded_spu": 0},
    "iop_thread": {"iop_thread": 1},
    "jit_cache_off": {"jit_cache": 0},
    "texture_hash_off": {"texture_page_hash_cache": 0},
    "dma_prefetch": {"dma_chain_prefetch": 1},
    "vif_prefetch": {"ring_prefetch": 1},
    "gs_prefetch": {"feed_prefetch_dest": 1},
    "movie_hle_off": {"mpeg_hle": 0},
    "movie_hle_on": {"mpeg_hle": 1},
    "gs_software": {"software_renderer": 1},
    "ee_rate_75": {"ee_cycle_rate": 75},
}
DIAGNOSTIC = {"vu_verify", "ee_tier2_interpret", "gs_software", "ee_rate_75"}
GROUPS = {
    "quick": ["vu_legacy", "vu_no_chain", "vu_sched_off", "vu_sched_4", "vu_sched_8"],
    "vu": [k for k in PROFILES if k.startswith("vu_")],
    "ee": [k for k in PROFILES if k.startswith("ee_")] + ["jit_cache_off"],
    "threads": ["vu_sync", "vu_single_thread", "spu_single_thread", "iop_thread"],
    "memory": ["texture_hash_off", "dma_prefetch", "vif_prefetch", "gs_prefetch"],
    "movies": ["movie_hle_off", "movie_hle_on"],
    "gs": ["texture_hash_off", "gs_software"],
}
BASELINE = {"vurec": 1, "vurec_sched": 6, "vurec_chain": 1,
            "vurec_regions": 1, "vurec_promote": 1, "vurec_time": 0,
            "auto_tune": 0, "frame_skip": 0, "fine_timers": 0,
            "threaded_vu1": 1, "vu1_async": 1, "texture_page_hash_cache": 1}
METRICS = ("vm_fps", "out_fps", "battery_temp_c", "arm_mhz", "heap_free_mb",
           "gl_free_mb", "jit_pool_kb", "jit_alloc_ms", "jit_translate_ms",
           "audio_underruns", "mpeg_wait_ms", "mpeg_starved", "vu_sync_ms",
           "gs_wait_ms", "gpu_pump_ms", "iopt_busy_ms", "core3")

def generate(out, game, seconds, warmup, repeats, group, scene, build, state):
    if not game.startswith("ux0:") or any(c in game for c in "\r\n"):
        raise ValueError("Use a local ux0: game path without line breaks")
    if not (15 <= warmup < seconds - 15 and seconds <= 600 and 1 <= repeats <= 5):
        raise ValueError("Require 15s warmup, at least 15s measured, <=600s, 1–5 repeats")
    out.mkdir(parents=True, exist_ok=False)
    cases = []
    variants = GROUPS[group] if group != "all" else [k for k in PROFILES if k != "baseline"]
    # Interleave baseline and candidate, reverse candidate order every repeat.
    for rep in range(1, repeats + 1):
        order = variants if rep % 2 else list(reversed(variants))
        for variant in order:
            for name in (["baseline", variant] if rep % 2 else [variant, "baseline"]):
                ident = f"{len(cases)+1:03d}-{name}-r{rep}"
                folder = out / ident
                folder.mkdir()
                settings = {**BASELINE, **PROFILES[name]}
                if state:
                    settings["load_state"] = 1
                lines = [f"game={game}", f"seconds={seconds}"] + [f"{k}={v}" for k,v in settings.items()]
                (folder / "autostart.txt").write_text("\n".join(lines)+"\n", encoding="utf-8")
                cases.append({"id": ident, "profile": name, "repeat": rep,
                              "paired_variant": variant, "diagnostic": name in DIAGNOSTIC,
                              "settings": settings})
    manifest = {"schema": 1, "build": build, "scene": scene, "game": game,
                "seconds": seconds, "warmup": warmup, "load_state": state, "cases": cases}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(f"{len(cases)} cases; copy each autostart.txt to ux0:data/VitaPS2/")

def num(row, key):
    try:
        v = float(row[key])
        return v if math.isfinite(v) else None
    except (KeyError, ValueError, TypeError):
        return None

def inspect(folder, manifest):
    p = folder / "perf.csv"
    if not p.exists():
        return {"status": "missing"}
    with p.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"t", "game_fps"}.issubset(reader.fieldnames or []):
            return {"status": "invalid_header"}
        rows = [r for r in reader if None not in r and all(v is not None for v in r.values())]
    rows = [r for r in rows if num(r, "t") is not None and
            manifest["warmup"] <= num(r, "t") <= manifest["seconds"] and
            num(r, "game_fps") is not None and num(r, "game_fps") >= 0]
    if not rows:
        return {"status": "no_samples"}
    times = [num(r, "t") for r in rows]
    if any(b <= a for a,b in zip(times, times[1:])):
        return {"status": "nonmonotonic"}
    expected = manifest["seconds"] - manifest["warmup"]
    fps = [num(r, "game_fps") for r in rows]
    values = sorted(fps)
    review = {}
    review_file = folder / "review.json"
    if review_file.exists():
        review = json.loads(review_file.read_text())
    complete = (len(rows) >= 0.8 * expected and
                times[0] <= manifest["warmup"] + 5 and times[-1] >= manifest["seconds"] - 5)
    passed = (review.get("scene") == manifest["scene"] and
              all(review.get(k) is True for k in ("graphics_ok", "audio_ok", "progress_ok", "no_crash")) and
              review.get("build") == manifest["build"])
    metrics = {"samples": len(rows), "mean_game_fps": statistics.mean(fps),
               "p10_game_fps": values[int((len(values)-1)*0.1)],
               "zero_samples": sum(v == 0 for v in fps)}
    for key in METRICS:
        nums = [v for r in rows if (v := num(r,key)) is not None]
        if nums:
            metrics[key + "_median"] = statistics.median(nums)
            if key in ("heap_free_mb","gl_free_mb"):
                metrics[key + "_min"] = min(nums)
    clocks = [v for r in rows if (v := num(r,"arm_mhz")) is not None]
    metrics["arm_mhz_min"] = min(clocks) if clocks else None
    metrics["arm_mhz_max"] = max(clocks) if clocks else None
    metrics["status"] = "reviewed" if complete and passed else "needs_review" if complete else "incomplete"
    return metrics

def summarize(out):
    m = json.loads((out / "manifest.json").read_text())
    results = [{**c, **inspect(out / c["id"], m)} for c in m["cases"]]
    groups = {}
    for r in results:
        groups.setdefault((r["paired_variant"],r["repeat"]), {})[r["profile"]] = r
    pairs = []
    for (name, rep), group in groups.items():
        b, v = group.get("baseline",{}), group.get(name,{})
        if b.get("status") != "reviewed" or v.get("status") != "reviewed":
            continue
        if v.get("diagnostic") or not b.get("mean_game_fps") or not v.get("mean_game_fps"):
            continue
        # Do not compare when the measured CPU frequency is absent or unstable.
        if any(r.get("arm_mhz_min") is None or r.get("arm_mhz_min",0) <= 0 or
               r["arm_mhz_max"] - r["arm_mhz_min"] > 5 for r in (b,v)):
            continue
        if abs(b["arm_mhz_median"] - v["arm_mhz_median"]) > 5:
            continue
        pairs.append({"profile": name, "repeat": rep,
                      "delta_pct": 100*(v["mean_game_fps"]/b["mean_game_fps"]-1)})
    ranking = []
    for name in sorted({p["profile"] for p in pairs}):
        changes = [p["delta_pct"] for p in pairs if p["profile"] == name]
        if len(changes) >= 2:
            ranking.append({"profile": name, "pairs": len(changes),
                            "median_delta_pct": statistics.median(changes),
                            "all_positive": all(x > 0 for x in changes)})
    ranking.sort(key=lambda x: x["median_delta_pct"], reverse=True)
    (out / "summary.json").write_text(json.dumps({"build":m["build"],"scene":m["scene"],
        "results":results,"pairs":pairs,"ranking":ranking},indent=2)+"\n")
    for r in results:
        print(r["id"], r["status"], round(r.get("mean_game_fps",0),3))
    print("Reviewed paired ranking:", ranking or "not enough verified data")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd",required=True)
    g = sub.add_parser("generate")
    g.add_argument("out",type=Path)
    g.add_argument("--game",required=True)
    g.add_argument("--scene",required=True)
    g.add_argument("--build",required=True)
    g.add_argument("--group",choices=[*GROUPS,"all"],default="quick")
    g.add_argument("--seconds",type=int,default=90)
    g.add_argument("--warmup",type=int,default=20)
    g.add_argument("--repeats",type=int,default=2)
    g.add_argument("--load-state",action="store_true")
    s = sub.add_parser("summarize")
    s.add_argument("out",type=Path)
    a = p.parse_args()
    if a.cmd == "generate":
        generate(a.out,a.game,a.seconds,a.warmup,a.repeats,a.group,a.scene,a.build,a.load_state)
    else:
        summarize(a.out)

if __name__ == "__main__":
    main()
