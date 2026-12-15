"""Build exit gate (v2.1+ / v2.2.4): acEvidence, wave alignment, touchpoint coverage."""

import json
import pathlib
import re
import sys

FAIL = "阻断：build 关卡："

EVIDENCE_RE = re.compile(
    r"^[\w./\-]+:\d+$"
    r"|^[A-Za-z_][\w:]*$"
    r"|^main/"
)


def core_impl_ac_ids(h: dict) -> list[str]:
    spec = h.get("spec") or {}
    out: list[str] = []
    for a in spec.get("acs") or []:
        if not isinstance(a, dict):
            continue
        if str(a.get("priority", "core")).lower() != "core":
            continue
        if str(a.get("verifyOwner", "impl")).lower() != "impl":
            continue
        ac_id = str(a.get("id", "")).strip()
        if ac_id:
            out.append(ac_id)
    return out


def touchpoints_for_slice(design: dict, slice_id: str) -> list:
    waves = design.get("waves")
    if isinstance(waves, list):
        for w in waves:
            if isinstance(w, dict) and str(w.get("id", "")).strip() == str(slice_id).strip():
                tps = w.get("touchpoints") or []
                return tps if isinstance(tps, list) else []
    flat = design.get("touchpoints") or []
    return flat if isinstance(flat, list) else []


def wave_ac_ids(h: dict) -> set[str] | None:
    slice_id = h.get("slice")
    if not slice_id:
        return None
    spec = h.get("spec") or {}
    plan = spec.get("deliveryPlan") or {}
    waves = plan.get("waves") or []
    if not isinstance(waves, list):
        return None
    for w in waves:
        if not isinstance(w, dict):
            continue
        if str(w.get("id", "")).strip() == str(slice_id).strip():
            ids = w.get("acIds") or []
            if isinstance(ids, list):
                return {str(x).strip() for x in ids if str(x).strip()}
    return None


def evidence_ok(text: str) -> bool:
    t = str(text or "").strip()
    if len(t) < 8:
        return False
    if EVIDENCE_RE.match(t):
        return True
    if ":" in t and "/" in t.split(":")[0]:
        return True
    return False


def main() -> None:
    path = pathlib.Path("handoff.json")
    if not path.is_file():
        print(FAIL + "缺少 handoff.json")
        sys.exit(1)
    try:
        h = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(FAIL + "handoff.json 无法解析：" + str(exc))
        sys.exit(1)
    if h.get("schemaVersion") != 2:
        print(FAIL + "schemaVersion 必须为 2")
        sys.exit(1)

    if implement_segment_short_circuit(h):
        print("build 关卡通过：implementSegment 短路跳过本槽。")
        sys.exit(0)

    build = h.get("build") or {}
    st = str(build.get("status", "")).lower()
    if st not in ("complete", "done", "passed", "succeeded"):
        print(
            FAIL
            + f"handoff.build.status={build.get('status', '')!r} 须为 complete 方能通过本关卡"
            + "（禁止以非 complete 空过；交付槽 skip 须走 implementSegment 短路，而非依赖此处跳过）。"
        )
        sys.exit(1)

    slice_id = str(h.get("slice") or "").strip()
    build_wave = str(build.get("wave") or "").strip()
    if not build_wave:
        print(FAIL + "handoff.build.status=complete 时 handoff.build.wave 不得为空。")
        sys.exit(1)
    if slice_id and build_wave != slice_id:
        print(
            FAIL
            + f"handoff.build.wave={build_wave!r} 与 handoff.slice={slice_id!r} 不一致。"
        )
        sys.exit(1)
    if not slice_id and build_wave:
        print(
            FAIL
            + f"handoff.build.wave={build_wave!r} 已设置但 handoff.slice 为空。"
        )
        sys.exit(1)

    commits = build.get("commits") or []
    if not isinstance(commits, list):
        print(FAIL + "handoff.build.commits 必须为数组")
        sys.exit(1)

    required = set(core_impl_ac_ids(h))
    wave_ids = wave_ac_ids(h)
    if wave_ids is not None:
        required &= wave_ids
    if not required:
        print("build 关卡通过（无本波 impl core AC）。")
        sys.exit(0)

    entries = build.get("acEvidence") or []
    if not isinstance(entries, list):
        print(FAIL + "handoff.build.acEvidence 必须为数组")
        sys.exit(1)

    by_ac: dict[str, str] = {}
    for e in entries:
        if not isinstance(e, dict):
            continue
        ac_id = str(e.get("acId", "")).strip()
        ev = str(e.get("evidence", "")).strip()
        if ac_id and ev:
            by_ac[ac_id] = ev

    missing = sorted(required - set(by_ac))
    if missing:
        print(FAIL + "缺少 acEvidence：" + ", ".join(missing))
        sys.exit(1)

    stray_evidence = sorted(set(by_ac) - required)
    if stray_evidence:
        print(
            FAIL
            + "acEvidence 含非本波 impl+core AC（勿沿用上一波条目）："
            + ", ".join(stray_evidence)
        )
        sys.exit(1)

    if required and not any(str(c).strip() for c in commits):
        print(FAIL + "本波有 core 交付时 handoff.build.commits 不得为空。")
        sys.exit(1)

    bad: list[str] = []
    for ac_id in sorted(required):
        if not evidence_ok(by_ac[ac_id]):
            bad.append(ac_id)
    if bad:
        print(
            FAIL
            + "acEvidence 须为 path:line 或符号，不可口语化："
            + ", ".join(bad)
        )
        sys.exit(1)

    missing_paths: list[str] = []
    for ac_id in sorted(required):
        ev = by_ac.get(ac_id, "")
        if "/" in ev and ":" in ev and not evidence_path_line_ok(ev):
            missing_paths.append(ac_id)
    if missing_paths:
        print(
            FAIL
            + "acEvidence path:line 指向的文件或行号无效："
            + ", ".join(missing_paths)
        )
        sys.exit(1)

    design = h.get("design") or {}
    if wave_ids is not None and slice_id:
        tps = touchpoints_for_slice(design, slice_id)
        if not tps:
            print(
                FAIL
                + f"design.waves 缺少当前波 {slice_id!r} 的 touchpoints（design 须一次设计全部波次）"
            )
            sys.exit(1)
        tp_ac: set[str] = set()
        for tp in tps:
            if not isinstance(tp, dict):
                continue
            ac_ids = tp.get("acIds")
            if ac_ids is None:
                one = tp.get("acId")
                ac_ids = [one] if one else []
            if isinstance(ac_ids, str):
                ac_ids = [ac_ids]
            for ac in ac_ids or []:
                tp_ac.add(str(ac).strip())
        missing_tp = wave_ids - tp_ac
        if missing_tp:
            print(
                FAIL
                + f"本波 {slice_id!r} touchpoints 未覆盖 AC："
                + ", ".join(sorted(missing_tp))
            )
            sys.exit(1)
        stray = tp_ac - wave_ids
        if stray:
            print(
                FAIL
                + f"本波 touchpoints 含非本波 AC（{', '.join(sorted(stray))}）"
            )
            sys.exit(1)

    print("build 关卡通过。")
    sys.exit(0)


if __name__ == "__main__":
    main()