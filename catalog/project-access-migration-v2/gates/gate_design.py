import json
import pathlib
import sys

FAIL = "阻断：design 关卡："


def touchpoint_path(raw: str) -> pathlib.Path:
    p = str(raw or "").strip().replace("\\", "/")
    if p.startswith("./"):
        p = p[2:]
    if p.startswith("main/"):
        return pathlib.Path(p)
    if p.startswith("LandStar8/"):
        return pathlib.Path(p)
    return pathlib.Path("main") / p


def plan_wave_ids(spec: dict) -> list[str]:
    plan = spec.get("deliveryPlan") or {}
    waves = plan.get("waves") or []
    if not isinstance(waves, list):
        return []
    out: list[str] = []
    for w in waves:
        if isinstance(w, dict):
            wid = str(w.get("id", "")).strip()
            if wid:
                out.append(wid)
    return out


def ac_ids_for_spec_wave(spec: dict, wave_id: str) -> set[str]:
    plan = spec.get("deliveryPlan") or {}
    waves = plan.get("waves") or []
    for w in waves:
        if not isinstance(w, dict):
            continue
        if str(w.get("id", "")).strip() != wave_id:
            continue
        ids = w.get("acIds") or []
        if isinstance(ids, list):
            return {str(x).strip() for x in ids if str(x).strip()}
    return set()


def validate_touchpoints(
    tps: list, required_ac: set[str], label: str, h: dict | None = None
) -> None:
    if not isinstance(tps, list) or not tps:
        print(FAIL + f"{label} touchpoints 为空")
        sys.exit(1)
    covered: set[str] = set()
    ac_infras: dict[str, set[str]] = {}
    for tp in tps:
        if not isinstance(tp, dict):
            print(FAIL + f"{label} touchpoints 含非法项")
            sys.exit(1)
        infra = str(tp.get("infra", "")).lower()
        if infra == "ready":
            files = tp.get("files") or []
            if not isinstance(files, list):
                files = []
            for rel in files:
                if not isinstance(rel, str) or not rel.strip():
                    continue
                if "*" in rel or "?" in rel:
                    print(
                        FAIL
                        + f"{label} files 禁止通配符：{rel!r}（改为具体路径或 infra=n/a）"
                    )
                    sys.exit(1)
                fp = touchpoint_path(rel)
                if not fp.is_file():
                    print(
                        FAIL
                        + f"{label} touchpoint infra=ready 但文件不存在：{rel}（改为 n/a 新建或 missing+spike）"
                    )
                    sys.exit(1)
        ac_ids = tp.get("acIds")
        if ac_ids is None:
            one = tp.get("acId")
            ac_ids = [one] if one else []
        if isinstance(ac_ids, str):
            ac_ids = [ac_ids]
        for ac in ac_ids or []:
            key = str(ac).strip()
            covered.add(key)
            if key:
                ac_infras.setdefault(key, set()).add(infra or "unknown")
    for ac_id, infras in sorted(ac_infras.items()):
        has_impl = bool(infras & {"n/a", "ready"})
        if has_impl or "missing" not in infras:
            continue
        ac_meta = spec_ac_by_id(h, ac_id) if h else None
        owner = str((ac_meta or {}).get("verifyOwner", "")).lower()
        pri = str((ac_meta or {}).get("priority", "")).lower()
        if owner == "human" or pri == "conditional":
            continue
        print(
            FAIL
            + f"{label} AC {ac_id!r} 仅有 infra=missing 触点，须另含 n/a 或 ready 实现落点"
            + "（missing 仅作 spike/human 补充，不可单独覆盖 impl/deferred AC）"
        )
        sys.exit(1)
    if required_ac and not required_ac <= covered:
        print(
            FAIL
            + f"{label} AC 未在 touchpoints 覆盖："
            + ", ".join(sorted(required_ac - covered))
        )
        sys.exit(1)


def design_wave_touchpoints(design: dict) -> list[tuple[str, list]]:
    """Return (wave_id, touchpoints) for each designed wave."""
    waves = design.get("waves")
    if isinstance(waves, list) and waves:
        out: list[tuple[str, list]] = []
        for w in waves:
            if not isinstance(w, dict):
                print(FAIL + "design.waves 含非法项")
                sys.exit(1)
            wid = str(w.get("id", "")).strip()
            if not wid:
                print(FAIL + "design.waves[].id 不能为空")
                sys.exit(1)
            tps = w.get("touchpoints") or []
            out.append((wid, tps))
        return out
    flat = design.get("touchpoints") or []
    if flat:
        return [("", flat)]
    return []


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

    spec = h.get("spec") or {}
    design = h.get("design") or {}
    plan_ids = plan_wave_ids(spec)
    designed = design_wave_touchpoints(design)

    if len(plan_ids) > 1:
        if not designed or designed[0][0] == "":
            print(
                FAIL
                + "多波 deliveryPlan 须使用 handoff.design.waves[]，每波完整 touchpoints；"
                + "禁止仅 wave-1 touchpoints + design.md 后续摘要"
            )
            sys.exit(1)
        by_id = {wid: tps for wid, tps in designed}
        missing_waves = [wid for wid in plan_ids if wid not in by_id]
        if missing_waves:
            print(
                FAIL
                + "design.waves 缺少 deliveryPlan 波次："
                + ", ".join(missing_waves)
            )
            sys.exit(1)
        extra = sorted(set(by_id) - set(plan_ids))
        if extra:
            print(FAIL + "design.waves 含非 deliveryPlan 波次：" + ", ".join(extra))
            sys.exit(1)
        for wid in plan_ids:
            required = ac_ids_for_spec_wave(spec, wid)
            tps = by_id[wid]
            validate_touchpoints(tps, required, f"波次 {wid!r}", h)
            if "AC-5" in required:
                text = spec_ac_text_by_id(h, "AC-5")
                if "5" in text or "五" in text:
                    n_files, n_sym = supplementary_ac_touchpoint_richness(tps, "AC-5")
                    if n_files < 2 and n_sym < 2:
                        print(
                            FAIL
                            + f"波次 {wid!r} AC-5 要求多子报告设计：touchpoints 须至少 2 个不同 files "
                            + f"或 2 个不同 symbols（当前 files={n_files} symbols={n_sym}）"
                        )
                        sys.exit(1)
    else:
        acs = spec.get("acs") or []
        core_ids = {
            str(a.get("id", "")).strip()
            for a in acs
            if isinstance(a, dict) and str(a.get("priority", "core")).lower() == "core"
        }
        core_ids.discard("")
        if not designed:
            print(FAIL + "touchpoints 为空")
            sys.exit(1)
        _, tps = designed[0]
        validate_touchpoints(tps, core_ids, "design", h)

    if not pathlib.Path("design.md").is_file():
        print(FAIL + "缺少 design.md")
        sys.exit(1)
    print("design 关卡通过。")
    sys.exit(0)


if __name__ == "__main__":
    main()