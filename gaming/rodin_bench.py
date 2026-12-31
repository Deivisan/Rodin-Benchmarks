#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ingest and compare reproducible Rodin gaming receipts (stdlib only)."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import pathlib
import platform
import re
import statistics
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
MANIFEST = HERE / "suite-v1.json"
STACKS = ("android-native", "termux", "arch-chroot", "arch-native", "waydroid", "pc-control")
STATUSES = ("pass", "fail", "blocked", "not-tested")
AXES = {
    "stack": {"stack", "driver", "renderer", "driver_ref", "shell", "output_wsi"},
    "shell": {"shell"},
    "backend": {"backend", "driver", "renderer", "driver_ref"},
}
KEYS = ("lane", "workload_sha256", "device", "engine_commit", "engine_build", "backend",
        "stack", "shell", "renderer", "driver", "driver_ref", "output_wsi",
        "render_size", "output_size", "refresh_hz", "fps_cap", "vsync",
        "jit", "frameskip", "settings_sha256", "test_profile", "power",
        "sampling", "warmup_s", "duration_s")
HEX = re.compile(r"^[a-f0-9]+$")
PLACEHOLDERS = {"", "unknown", "na", "n/a", "tbd", "unset", "none", "unverified"}

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") \
            else hashlib.sha256(f.read()).hexdigest()

def json_load(path):
    def reject_constant(value):
        raise ValueError(f"JSON inválido: {value}")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)

def canonical_hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def suite():
    return json_load(MANIFEST)

def exact_hex(value, digits):
    return isinstance(value, str) and len(value) in digits and bool(HEX.fullmatch(value))

def filled(value):
    return isinstance(value, str) and value.strip().lower() not in PLACEHOLDERS

def real(value):
    return type(value) in (int, float) and math.isfinite(value)

def validate(meta, lanes, status):
    lane_id = meta.get("lane")
    if lane_id not in lanes:
        raise ValueError(f"lane não registrada: {lane_id!r}")
    if meta.get("stack") not in STACKS:
        raise ValueError("stack inválida")
    if status != "pass":
        return lanes[lane_id]
    lane = lanes[lane_id]
    if lane.get("state") != "runnable":
        raise ValueError("lane em planejamento: não aceite PASS antes de fixar carga/exportador")
    for key in KEYS:
        if key not in meta or meta[key] is None:
            raise ValueError(f"faltando metadata: {key}")
    for key in ("device", "engine_build", "backend", "shell", "renderer", "driver", "driver_ref",
                "output_wsi", "test_profile", "power", "sampling"):
        if not filled(meta[key]):
            raise ValueError(f"preencha {key} com o valor efetivamente observado")
    if not exact_hex(meta.get("engine_binary_sha256"), (64,)):
        raise ValueError("engine_binary_sha256 precisa identificar o binário/APK testado")
    if not exact_hex(meta["engine_commit"], (40, 64)):
        raise ValueError("engine_commit precisa de SHA integral do código")
    if not exact_hex(meta["workload_sha256"], (64,)) or not exact_hex(meta["settings_sha256"], (64,)):
        raise ValueError("hash de workload ou configuração inválido")
    for key in ("render_size", "output_size"):
        value = meta[key]
        if not isinstance(value, list) or len(value) != 2 or any(type(x) is not int or x <= 0 for x in value):
            raise ValueError(f"{key}: use [largura, altura] positivas")
    if type(meta["vsync"]) is not bool or type(meta["jit"]) is not bool:
        raise ValueError("vsync/jit devem ser bool")
    if any(type(meta[k]) is not int or meta[k] < 0 for k in ("fps_cap", "frameskip")):
        raise ValueError("fps_cap/frameskip devem ser inteiros >= 0")
    if not real(meta["refresh_hz"]) or meta["refresh_hz"] <= 0:
        raise ValueError("refresh_hz inválido")
    if meta["warmup_s"] != lane["warmup_s"] or meta["duration_s"] != lane["duration_s"]:
        raise ValueError("aquecimento/amostra fora do protocolo pinado")
    if meta["sampling"] not in ("app-frame-interval", "display-present-interval", "emulator-vblank-interval"):
        raise ValueError("sampling deve identificar o plano de medição")
    if meta["backend"] not in lane["backends"]:
        raise ValueError("backend fora da lane")
    if lane.get("workload_sha256") and meta["workload_sha256"] != lane["workload_sha256"]:
        raise ValueError("workload_sha256 difere da carga pinada")
    if lane.get("engine_commit") and meta["engine_commit"] != lane["engine_commit"]:
        raise ValueError("engine_commit difere do pino da lane")
    return lane

def frame_intervals(path):
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames not in (["frame_ms"], ["present_ns"]):
            raise ValueError("CSV deve ter exatamente a coluna frame_ms ou present_ns")
        key = reader.fieldnames[0]
        try:
            out = []
            for row in reader:
                if None in row:
                    raise ValueError("colunas extras no CSV")
                out.append(float(row[key]) if key == "frame_ms" else int(row[key]))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("linha de frametime inválida") from exc
    if key == "present_ns":
        if len(out) > 0 and out[0] < 0:
            raise ValueError("tempo monotônico negativo")
        out = [(right - left) / 1e6 for left, right in zip(out, out[1:])]
    if not out or not all(real(x) and x > 0 for x in out):
        raise ValueError("tempos devem ser finitos, positivos e em ordem")
    return out, key

def window(values, warmup, duration):
    """Use only complete intervals falling inside [warmup, warmup + duration]."""
    now, chosen = 0.0, []
    for value in values:
        next_time = now + value / 1000
        if next_time > warmup + duration:
            break
        if now >= warmup:
            chosen.append(value)
        now = next_time
    frame_metrics(chosen, duration)
    return chosen

def frame_metrics(values, duration):
    if len(values) < 100:
        raise ValueError("menos de 100 intervalos; evidência insuficiente")
    total = sum(values)
    if not 0.95 * duration <= total / 1000 <= 1.05 * duration:
        raise ValueError("CSV precisa cobrir 95–105% da janela, sem aquecimento")
    ordered = sorted(values)
    tail = ordered[-math.ceil(len(ordered) / 100):]
    return {"count": len(values), "coverage_s": total / 1000,
            "fps_avg": 1000 * len(values) / total,
            "fps_1pct_low": 1000 / statistics.mean(tail),
            "frametime_p50_ms": statistics.median(values),
            "frametime_p95_ms": ordered[math.ceil(len(ordered) * 0.95) - 1],
            "frametime_p99_ms": ordered[math.ceil(len(ordered) * 0.99) - 1]}

def thermal_ok(meta):
    return all(real(meta.get(k)) for k in ("temp_start_c", "temp_end_c")) \
        and filled(meta.get("temp_sensor")) and filled(meta.get("temp_method"))

def record(meta, status, reason, source, frames=None):
    m = suite()
    validate(meta, m["lanes"], status)
    result = {"schema": 1, "run_id": str(uuid.uuid4()), "suite": m["id"], "manifest_sha256": digest(MANIFEST),
              "recorded_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "status": status, "meta": meta, "reason": reason, "source": source,
              "metrics": None, "frames_sha256": None, "csv_column": None}
    if status == "pass":
        if not frames or not filled(source):
            raise ValueError("PASS exige CSV de frames e fonte/exportador")
        values, column = frame_intervals(frames)
        result.update(metrics=frame_metrics(values, meta["duration_s"]),
                      frames_sha256=digest(frames), csv_column=column,
                      comparability="candidate" if thermal_ok(meta) else "uncontrolled-thermal")
    elif frames or not filled(reason):
        raise ValueError("fail/blocked/not-tested exigem motivo e não aceitam métricas")
    return result

def group_key(result, axis, strict_driver=False):
    if result["status"] != "pass" or not result.get("metrics") or not thermal_ok(result["meta"]):
        return None
    meta = result["meta"]
    excluded = set(AXES[axis])
    if strict_driver:
        excluded -= {"driver", "renderer", "driver_ref"}
    controls = {k: meta[k] for k in KEYS if k not in excluded}
    controls.update(temp_sensor=meta["temp_sensor"], temp_method=meta["temp_method"],
                    exporter=result["source"], csv_column=result["csv_column"],
                    manifest=result["manifest_sha256"])
    return canonical_hash(controls)

def compare(results, axis, strict_driver=False, temp_match_c=None):
    groups = {}
    invalid = []
    ids = set()
    series = set()
    for index, result in enumerate(results, 1):
        key = group_key(result, axis, strict_driver)
        run_id, raw = result.get("run_id"), result.get("frames_sha256")
        if key is None or (run_id and run_id in ids) or (raw and raw in series):
            invalid.append(index)
            continue
        if run_id:
            ids.add(run_id)
        if raw:
            series.add(raw)
        groups.setdefault(key, []).append((index, result))
    output = []
    for key, items in sorted(groups.items()):
        sets = {}
        for index, item in items:
            sets.setdefault(item["meta"][axis], []).append((index, item))
        starts = [m["meta"]["temp_start_c"] for _, m in items]
        delta = max(starts) - min(starts)
        dispositions = []
        if len(sets) < 2:
            dispositions.append("one-variant")
        if any(len(samples) < 3 for samples in sets.values()):
            dispositions.append("less-than-three-repeats-per-variant")
        if temp_match_c is None:
            dispositions.append("temperature-tolerance-not-declared")
        elif delta > temp_match_c:
            dispositions.append("starting-temperature-not-matched")
        output.append({"id": key, "axis": axis, "same_driver_required": strict_driver,
                       "start_temp_span_c": delta, "comparison": "matched" if not dispositions else "unmatched",
                       "reasons": dispositions,
                       "variants": {name: {"runs": [index for index, _ in samples],
                                           "stacks": sorted({i["meta"]["stack"] for _, i in samples}),
                                           "drivers": sorted({(i["meta"]["driver"], i["meta"]["driver_ref"]) for _, i in samples}),
                                           "median_fps": statistics.median([i["metrics"]["fps_avg"] for _, i in samples]),
                                           "median_1pct_low": statistics.median([i["metrics"]["fps_1pct_low"] for _, i in samples])}
                                    for name, samples in sorted(sets.items())}})
    return {"axis": axis, "excluded_rows": invalid, "groups": output}

def cpu_reference(iterations):
    acc = 123456789
    for i in range(iterations):
        acc = (acc * 1664525 + 1013904223 + i) & 0xFFFFFFFF
    return acc

def cpu_control(iterations, repeats):
    cpu_reference(iterations)  # one unreported warmup
    rows = []
    for _ in range(repeats):
        start = time.perf_counter_ns()
        value = cpu_reference(iterations)
        elapsed = (time.perf_counter_ns() - start) / 1e9
        rows.append({"seconds": elapsed, "iterations_per_s": iterations / elapsed, "checksum": value})
    return {"kind": "cpu-python-control", "iterations": iterations, "warmups": 1,
            "machine": platform.machine(), "os": platform.system(),
            "interpreter": platform.python_implementation(), "version": platform.python_version(),
            "results": rows, "median_iterations_per_s": statistics.median(r["iterations_per_s"] for r in rows)}

def csv_summary(results):
    buffer = io.StringIO(newline="")
    columns = ["lane", "stack", "shell", "renderer", "driver_ref", "backend", "sampling",
               "status", "comparability", "fps_avg", "fps_1pct_low", "frametime_p50_ms",
               "frametime_p95_ms", "frametime_p99_ms", "temp_start_c", "temp_end_c", "reason"]
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for item in results:
        row = {**item, **item["meta"], **(item["metrics"] or {})}
        writer.writerow({k: ("'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                              else v) for k, v in row.items()})
    return buffer.getvalue()

def write_new(path, text):
    with path.open("x", encoding="utf-8", newline="") as f:
        f.write(text)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    verify = sub.add_parser("verify", help="validar arquivos pinados locais, sem baixar/executar")
    verify.add_argument("--root", type=pathlib.Path, default=HERE)
    crop = sub.add_parser("window", help="recortar CSV da cena e excluir warmup pinado")
    crop.add_argument("--lane", required=True)
    crop.add_argument("--input", type=pathlib.Path, required=True)
    crop.add_argument("--out", type=pathlib.Path, required=True)
    rec = sub.add_parser("record", help="validar metadata + registrar raw frames")
    rec.add_argument("--meta", type=pathlib.Path, required=True)
    rec.add_argument("--status", choices=STATUSES, default="pass")
    rec.add_argument("--reason", default="")
    rec.add_argument("--source", default="")
    rec.add_argument("--frames", type=pathlib.Path)
    rec.add_argument("--out", type=pathlib.Path, required=True)
    summ = sub.add_parser("summarize", help="gerar CSV e grupos comparáveis")
    summ.add_argument("receipts", type=pathlib.Path, nargs="+")
    summ.add_argument("--csv", type=pathlib.Path, required=True)
    summ.add_argument("--out", type=pathlib.Path, required=True)
    summ.add_argument("--axis", choices=AXES, default="stack")
    summ.add_argument("--same-driver", action="store_true")
    summ.add_argument("--start-temp-match-c", type=float)
    cpu = sub.add_parser("cpu-control", help="controle CPU Python, não score de GPU/jogo")
    cpu.add_argument("--iterations", type=int, default=1000000)
    cpu.add_argument("--repeats", type=int, default=3)
    cpu.add_argument("--out", type=pathlib.Path, required=True)
    args = p.parse_args()
    try:
        if args.cmd == "verify":
            m = suite()
            for item in m["files"]:
                path = args.root / item["path"]
                if digest(path) != item["sha256"]:
                    raise ValueError(f"SHA não confere: {item['path']}")
                print(f"OK {item['path']}: {item['sha256']}")
            return 0
        if args.cmd == "window":
            lane = suite()["lanes"][args.lane]
            if lane["state"] != "runnable":
                raise ValueError("lane sem protocolo finalizado")
            intervals, _ = frame_intervals(args.input)
            selected = window(intervals, lane["warmup_s"], lane["duration_s"])
            write_new(args.out, "frame_ms\n" + "".join(f"{n:.9f}\n" for n in selected))
            return 0
        if args.cmd == "record":
            payload = record(json_load(args.meta), args.status, args.reason, args.source, args.frames)
        elif args.cmd == "summarize":
            existing = [x for x in (args.out, args.csv) if x.exists()]
            if existing or args.out.resolve() == args.csv.resolve():
                raise ValueError("saídas já existem ou apontam para o mesmo arquivo")
            if args.start_temp_match_c is not None and (
                not real(args.start_temp_match_c) or args.start_temp_match_c < 0
            ):
                raise ValueError("tolerância de temperatura precisa ser finita e >= 0")
            results = [json_load(x) for x in args.receipts]
            for result in results:
                if result.get("schema") != 1 or not filled(result.get("run_id")) or result.get("status") not in STATUSES:
                    raise ValueError("recibo inválido")
            payload = compare(results, args.axis, args.same_driver, args.start_temp_match_c)
            write_new(args.csv, csv_summary(results))
        else:
            if not 1 <= args.iterations <= 10000000 or not 1 <= args.repeats <= 10:
                raise ValueError("controle fora dos limites 1..10M iterações, 1..10 repetições")
            payload = cpu_control(args.iterations, args.repeats)
        write_new(args.out, json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as exc:
        p.exit(2, f"Erro: {exc}\n")

if __name__ == "__main__":
    sys.exit(main())
