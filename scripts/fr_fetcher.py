#!/usr/bin/env python3
"""iem=>hifi v2.0.0 四级合规多源 IEM 频响检索、HuiHiFi / Hangout 全格式解析与多台架融合引擎。

遵循 100% 开放、透明、合规原则（零付费 API Key，绝不绕过任何站点 WAF/403/468/CAPTCHA 防护）：
1. Tier 1 · 开放 B&K 5128 Squiglink 优先池（Earphones Archive 5128 / Fox Told Me So 5128 / Listener 5128）；
2. Tier 2 · 开放 IEC 711 Squiglink 联邦测台池（Super* Review / Paul Wasabii / Aftersound / TimTuned / Precog / HBB / Jaytiss / Pragmatic 等，支持 --all-squig 动态扩展全网 125+ 站）；
3. Tier 3 · Hangout.Audio (Crinacle B&K 5128 & IEC 711) 实时索引检索与直达对比/导出链接生成；
4. Tier 4 · HuiHiFi (B&K 4128C / GRAS) 与 Hangout.Audio / Squiglink / REW / AutoEq 本地全格式无损导入（支持 HuiHiFi 官方评测 RAW_FR JSON、双通道 L/R 自动配对融合与声道一致性预检、网页复制文本表格、CSV/TSV/TXT）。
"""
from __future__ import annotations

import concurrent.futures
import json
import math
import re
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

USER_AGENT = "iem-to-hifi/2.0 (+https://github.com/juneloveirise/iem-to-hifi)"

# 开放直连优先测台池（全部实测 200 OK 公开可读）
OPEN_5128_SOURCES: list[dict[str, str]] = [
    {"id": "earphonesarchive_5128", "name": "Earphones Archive (B&K 5128)", "rig": "5128", "base": "https://earphonesarchive.squig.link/"},
    {"id": "foxtoldmeso_5128", "name": "Fox Told Me So (B&K 5128)", "rig": "5128", "base": "https://foxtoldmeso.squig.link/"},
    {"id": "listener_5128", "name": "Listener (B&K 5128)", "rig": "5128", "base": "https://listener.squig.link/5128/"},
]

OPEN_711_SOURCES: list[dict[str, str]] = [
    {"id": "superreview_711", "name": "Super* Review (IEC 711)", "rig": "711", "base": "https://squig.link/"},
    {"id": "pw_711", "name": "Paul Wasabii (IEC 711)", "rig": "711", "base": "https://pw.squig.link/"},
    {"id": "aftersound_711", "name": "Aftersound (IEC 711)", "rig": "711", "base": "https://aftersound.squig.link/"},
    {"id": "timmyv_711", "name": "TimTuned / Gizaudio (IEC 711)", "rig": "711", "base": "https://timmyv.squig.link/"},
    {"id": "precog_711", "name": "Precogvision (IEC 711)", "rig": "711", "base": "https://precog.squig.link/"},
    {"id": "hbb_711", "name": "HBB (IEC 711)", "rig": "711", "base": "https://hbb.squig.link/"},
    {"id": "jaytiss_711", "name": "Jaytiss (IEC 711)", "rig": "711", "base": "https://jaytiss.squig.link/"},
    {"id": "pragmatic_711", "name": "Pragmatic Audio (IEC 711)", "rig": "711", "base": "https://pragmaticaudio.squig.link/"},
    {"id": "listener_711", "name": "Listener (IEC 711)", "rig": "711", "base": "https://listener.squig.link/iems/"},
]

# 仅做公开索引检索与直达页面链接生成（遵守站点直链保护规则）
INDEX_ONLY_SOURCES: list[dict[str, str]] = [
    {
        "id": "hangout_5128",
        "name": "Hangout.Audio / Crinacle (B&K 5128 Index)",
        "rig": "5128",
        "base": "https://graph.hangout.audio/iem/5128/",
        "web_share_prefix": "https://graph.hangout.audio/iem/5128/?share=",
    },
    {
        "id": "hangout_711",
        "name": "Hangout.Audio / Crinacle (IEC 711 Index)",
        "rig": "711",
        "base": "https://graph.hangout.audio/iem/711/",
        "web_share_prefix": "https://graph.hangout.audio/iem/711/?share=",
    },
]


@dataclass
class SearchHit:
    source_id: str
    source_name: str
    rig: str
    brand: str
    model: str
    full_name: str
    file_keys: list[str]
    base_url: str
    score: float
    direct_downloadable: bool
    web_url: str


@dataclass
class MeasuredCurve:
    source_id: str
    source_name: str
    rig: str  # "5128" | "711" | "4128c" | "gras" | "unknown"
    label: str
    url_or_path: str
    n_raw_points: int
    hz_min: float
    hz_max: float
    weight: float
    fr_db_on_grid: list[float]  # 相对 500 Hz 对齐的统一对数网格 SPL (dB)


def _http_get_text(url: str, timeout: float = 10.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _tokens(s: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", s.lower()) if t]


def match_score(query: str, brand: str, model: str) -> float:
    """稳健的耳塞型号模糊匹配打分（避免如 P50 误命中 P500 或短串噪声）。"""
    q_toks = _tokens(query)
    if not q_toks:
        return 0.0
    full = f"{brand} {model}".strip()
    full_low = full.lower()
    full_norm = _norm(full)
    q_norm = _norm(query)
    m_norm = _norm(model)
    full_toks = _tokens(full)

    if q_norm == full_norm or q_norm == m_norm:
        return 100.0

    exact_hits = 0
    prefix_hits = 0
    for qt in q_toks:
        if qt in full_toks:
            exact_hits += 1
        elif any(ft.startswith(qt) and not (qt[-1].isdigit() and len(ft) > len(qt) and ft[len(qt)].isdigit()) for ft in full_toks):
            prefix_hits += 1
        elif len(qt) >= 4 and qt in full_norm:
            prefix_hits += 1

    coverage = (exact_hits + 0.72 * prefix_hits) / len(q_toks)
    if coverage < 0.75:
        if len(q_norm) >= 5 and q_norm in full_norm:
            if not (q_norm[-1].isdigit() and re.search(re.escape(q_norm) + r"\d", full_norm)):
                coverage = 0.90
            else:
                return 0.0
        else:
            return 0.0

    extra_toks = max(0, len(full_toks) - len(q_toks))
    bonus_sub = 8.0 if query.lower().strip() in full_low else 0.0
    return round(70.0 * coverage + bonus_sub - 1.8 * extra_toks, 2)


def _fetch_phone_book(src: dict[str, str], direct: bool) -> list[tuple[dict[str, str], bool, list[dict[str, Any]]]]:
    try:
        raw = _http_get_text(src["base"].rstrip("/") + "/data/phone_book.json", timeout=8.0)
        data = json.loads(raw)
        if isinstance(data, list):
            return [(src, direct, data)]
    except Exception:
        pass
    return []


def discover_all_squig_sources(max_extra_711: int = 35) -> list[dict[str, str]]:
    """可选从 https://squig.link/squigsites.json 动态扩展更多开放 711 / 5128 测台。"""
    known_bases = {s["base"].rstrip("/") for s in OPEN_5128_SOURCES + OPEN_711_SOURCES}
    extras: list[dict[str, str]] = []
    try:
        sites = json.loads(_http_get_text("https://squig.link/squigsites.json", timeout=10.0))
        for st in sites:
            ut = st.get("urlType")
            u = st.get("username", "")
            if ut == "subdomain":
                base_root = f"https://{u}.squig.link"
            elif ut == "root":
                base_root = "https://squig.link"
            else:
                continue
            for db in st.get("dbs", []):
                if db.get("type") in ("IEMs", "5128"):
                    fld = db.get("folder", "/")
                    full_b = (base_root + fld).rstrip("/") + "/"
                    if full_b.rstrip("/") not in known_bases:
                        known_bases.add(full_b.rstrip("/"))
                        rig_guess = "5128" if ("5128" in full_b or db.get("type") == "5128") else "711"
                        extras.append({
                            "id": f"squig_{u}_{rig_guess}",
                            "name": f"{st.get('name', u)} ({'B&K 5128' if rig_guess == '5128' else 'IEC 711'})",
                            "rig": rig_guess,
                            "base": full_b,
                        })
                        if len(extras) >= max_extra_711:
                            return extras
    except Exception:
        pass
    return extras


def search_iem(query: str, *, include_extra_squig: bool = False, top_k: int = 25) -> dict[str, Any]:
    """跨 B&K 5128、IEC 711 开放 Squiglink 与 Hangout.Audio 索引并发检索指定 IEM。"""
    tasks: list[tuple[dict[str, str], bool]] = (
        [(s, True) for s in OPEN_5128_SOURCES]
        + [(s, True) for s in OPEN_711_SOURCES]
        + [(s, False) for s in INDEX_ONLY_SOURCES]
    )
    if include_extra_squig:
        tasks.extend([(s, True) for s in discover_all_squig_sources()])

    books: list[tuple[dict[str, str], bool, list[dict[str, Any]]]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(_fetch_phone_book, s, d) for s, d in tasks]
        for f in concurrent.futures.as_completed(futs):
            books.extend(f.result())

    hits: list[SearchHit] = []
    for src, direct, pb in books:
        for brand_obj in pb:
            brand = str(brand_obj.get("name", "")).strip()
            for phone in brand_obj.get("phones", []):
                model = str(phone.get("name", "")).strip()
                sc = match_score(query, brand, model)
                if sc < 55.0:
                    continue
                fraw = phone.get("file", [])
                fkeys = [str(x) for x in fraw] if isinstance(fraw, list) else ([str(fraw)] if fraw else [])
                if not fkeys:
                    continue
                rig_bonus = 6.0 if src["rig"] == "5128" else 0.0
                dl_bonus = 3.0 if direct else 0.0
                if "web_share_prefix" in src:
                    wurl = src["web_share_prefix"] + urllib.parse.quote(fkeys[0])
                else:
                    wurl = src["base"] + "?share=" + urllib.parse.quote(fkeys[0])
                hits.append(SearchHit(
                    source_id=src["id"],
                    source_name=src["name"],
                    rig=src["rig"],
                    brand=brand,
                    model=model,
                    full_name=f"{brand} {model}".strip(),
                    file_keys=fkeys,
                    base_url=src["base"],
                    score=round(sc + rig_bonus + dl_bonus, 2),
                    direct_downloadable=direct,
                    web_url=wurl,
                ))

    hits.sort(key=lambda h: (-h.score, 0 if h.rig == "5128" else 1, 0 if h.direct_downloadable else 1, h.full_name))
    return {
        "query": query,
        "sources_queried": len(tasks),
        "sources_responded": len(books),
        "hits": [asdict(h) for h in hits[:top_k]],
        "huihifi_manual_tip": (
            f"HuiHiFi (https://huihifi.com/) 启用了防脚本 468 保护；如需使用 HuiHiFi B&K 4128C / GRAS 数据，"
            f"请在浏览器检索『{query}』并将接口 JSON 或频响 TXT/CSV 保存后通过 --local-fr 传入（已内置原生 4128C DF 校准与 JSON 解析）。"
        ),
    }


def parse_fr_text_table(text: str) -> tuple[np.ndarray, np.ndarray]:
    """解析 Hangout.Audio / HuiHiFi 网页复制表 / Squiglink / REW / AutoEq 的 CSV/TSV/空格频响文本。"""
    freqs: list[float] = []
    spls: list[float] = []
    for raw_ln in text.splitlines():
        ln = raw_ln.strip().strip('"').strip("'")
        if not ln or ln.startswith(("*", "#", "//", ";")):
            continue
        cleaned = ln.replace('"', " ").replace("'", " ")
        parts = [p for p in re.split(r"[\s,;|]+", cleaned.strip()) if p]
        if len(parts) < 2:
            continue
        try:
            f_str = parts[0].lower().rstrip("hz")
            if f_str.endswith("k") and len(f_str) > 1:
                f = float(f_str[:-1]) * 1000.0
            else:
                f = float(f_str)
            db = float(parts[1].lower().rstrip("db"))
            if 5.0 <= f <= 48000.0 and math.isfinite(db):
                freqs.append(f)
                spls.append(db)
        except ValueError:
            continue
    if len(freqs) < 25:
        raise ValueError(f"有效频响采样点过少 ({len(freqs)} 点)，请确认文件包含两列 (Hz, dB) 频响数据。")
    arr_f = np.asarray(freqs, dtype=np.float64)
    arr_y = np.asarray(spls, dtype=np.float64)
    order = np.argsort(arr_f)
    arr_f, arr_y = arr_f[order], arr_y[order]
    uniq_f, idx = np.unique(arr_f, return_index=True)
    return uniq_f, arr_y[idx]


def _extract_pts_array(pts: list[Any]) -> tuple[np.ndarray, np.ndarray] | None:
    freqs: list[float] = []
    spls: list[float] = []
    for pt in pts:
        try:
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                f, y = float(pt[0]), float(pt[1])
            elif isinstance(pt, dict):
                f = float(pt.get("x", pt.get("freq", pt.get("frequency", pt.get("hz", 0)))))
                y = float(pt.get("y", pt.get("spl", pt.get("raw", pt.get("db", 0)))))
            else:
                continue
        except (ValueError, TypeError):
            continue
        if 5.0 <= f <= 48000.0 and math.isfinite(y):
            freqs.append(f)
            spls.append(y)
    if len(freqs) < 25:
        return None
    arr_f = np.asarray(freqs, dtype=np.float64)
    arr_y = np.asarray(spls, dtype=np.float64)
    order = np.argsort(arr_f)
    arr_f, arr_y = arr_f[order], arr_y[order]
    uniq_f, idx = np.unique(arr_f, return_index=True)
    return uniq_f, arr_y[idx]


def parse_huihifi_json(obj: Any) -> tuple[np.ndarray, np.ndarray, str, str]:
    """解析 HuiHiFi 官方评估 JSON 及通用频响 JSON（支持单声道、左右双声道自动配对平均与扁平数组）。"""
    if isinstance(obj, list):
        res = _extract_pts_array(obj)
        if res is None:
            raise ValueError("JSON 数组中有效频响采样点不足。")
        return res[0], res[1], "Local JSON FR", "4128c"

    if not isinstance(obj, dict):
        raise ValueError("不支持的 JSON 顶层结构。")

    # 兼容扁平 {"frequency": [...], "spl"/"raw": [...]} 结构
    if "frequency" in obj or "freqs" in obj:
        f_arr = obj.get("frequency") or obj.get("freqs") or []
        y_arr = obj.get("spl") or obj.get("raw") or obj.get("db") or []
        res = _extract_pts_array(list(zip(f_arr, y_arr)))
        if res is not None:
            rig_hint = str(obj.get("rig", "4128c")).lower()
            rig = "5128" if "5128" in rig_hint else ("711" if "711" in rig_hint else "4128c")
            return res[0], res[1], str(obj.get("title") or obj.get("name") or "Local JSON IEM"), rig

    data = obj.get("data", obj) if isinstance(obj.get("data"), dict) else obj
    title = str(data.get("title") or obj.get("title") or "HuiHiFi Local IEM")
    datas = data.get("datas", [])
    extracted_children: list[tuple[str, bool, np.ndarray, np.ndarray]] = []

    for item in datas:
        if not isinstance(item, dict):
            continue
        proj = item.get("project") if isinstance(item.get("project"), dict) else {}
        code = str(proj.get("code") or item.get("type") or "").upper()
        if code in ("RAW_FR", "FR"):
            children = item.get("children") or []
            for ch in children:
                if not isinstance(ch, dict):
                    continue
                ds = ch.get("dataSet") or ch.get("data") or ch.get("points") or []
                parsed = _extract_pts_array(ds)
                if parsed is not None:
                    ch_name = str(ch.get("title") or ch.get("name") or "")
                    # 排除特意模拟漏气 (open/leak) 的非默认辅助线
                    is_leak = any(k in ch_name.lower() for k in ("漏气", "非气密", "leak", "unsealed"))
                    if not is_leak or ch.get("defaultShow"):
                        extracted_children.append((ch_name, bool(ch.get("defaultShow")), parsed[0], parsed[1]))
            if not extracted_children:
                ds = item.get("dataSet") or item.get("data") or item.get("points") or []
                parsed = _extract_pts_array(ds)
                if parsed is not None:
                    extracted_children.append(("RAW_FR", True, parsed[0], parsed[1]))
            if extracted_children:
                break

    if not extracted_children:
        for k in ("dataSet", "points", "curve", "fr"):
            if isinstance(data.get(k), list):
                parsed = _extract_pts_array(data[k])
                if parsed is not None:
                    extracted_children.append((k, True, parsed[0], parsed[1]))
                    break

    if not extracted_children:
        raise ValueError("JSON 中未找到 HuiHiFi RAW_FR 字段或有效 (Hz, dB) 频响数组。")

    # 若存在 defaultShow 的左右双声道（如 L/R 或 左/右），自动做对数网格双耳平均；否则取 defaultShow 首条
    defaults = [c for c in extracted_children if c[1]]
    pool = defaults if defaults else extracted_children
    if len(pool) >= 2:
        f_ref = pool[0][2]
        ys = [np.interp(np.log10(f_ref), np.log10(c[2]), c[3]) for c in pool[:2]]
        f_out, y_out = f_ref, 0.5 * (ys[0] + ys[1])
    else:
        f_out, y_out = pool[0][2], pool[0][3]

    blob_low = json.dumps(data, ensure_ascii=False)[:6000].lower()
    if "5128" in blob_low:
        rig = "5128"
    elif "4128" in blob_low or "RAW_FR" in json.dumps(data, ensure_ascii=False)[:6000]:
        rig = "4128c"
    else:
        rig = "gras"
    return f_out, y_out, title, rig


def parse_local_fr_file(path: Path, rig_override: str | None = None) -> tuple[np.ndarray, np.ndarray, str, str]:
    """自动识别本地 HuiHiFi JSON/TXT、Hangout.Audio 5128/711 TXT/CSV、AutoEq CSV 与 Squiglink/REW TXT。"""
    raw = path.read_text(encoding="utf-8", errors="replace")
    low_name = path.name.lower()
    str_strip = raw.lstrip()
    if path.suffix.lower() == ".json" or str_strip.startswith(("{", "[")):
        obj = json.loads(raw)
        f, y, title, rig = parse_huihifi_json(obj)
        return f, y, title, (rig_override or rig)

    f, y = parse_fr_text_table(raw)
    rig = rig_override
    header_low = raw[:600].lower()
    if not rig:
        if any(k in low_name or k in header_low for k in ("5128", "type 4.3", "type4.3", "b&k 5128", "bk5128")):
            rig = "5128"
        elif any(k in low_name or k in header_low for k in ("4128", "huihifi", "hui_", "_hui", "毁hifi")):
            rig = "4128c"
        elif any(k in low_name or k in header_low for k in ("711", "iec", "coupler", "ra0045", "kb5000", "gras")):
            rig = "711"
        else:
            rig = "711"
    return f, y, path.stem, rig


def _download_squig_pair(base_url: str, file_key: str) -> tuple[np.ndarray, np.ndarray, str, float | None] | None:
    """下载 Squiglink 开放站点单款耳塞曲线（自动同时抓取 L/R 并记录双耳声道偏差）。"""
    b = base_url.rstrip("/") + "/data/"
    got_l = got_r = None
    used_url = ""
    for ch, suf in (("L", " L.txt"), ("R", " R.txt")):
        u = b + urllib.parse.quote(file_key + suf)
        try:
            txt = _http_get_text(u, timeout=8.0)
            f, y = parse_fr_text_table(txt)
            if ch == "L":
                got_l = (f, y)
            else:
                got_r = (f, y)
            used_url = u
        except Exception:
            pass
    if got_l and got_r:
        f_common = got_l[0]
        y_l = got_l[1]
        y_r_interp = np.interp(f_common, got_r[0], got_r[1])
        mk = (f_common >= 100.0) & (f_common <= 8000.0)
        d_lr = (y_l - float(np.interp(500.0, f_common, y_l))) - (y_r_interp - float(np.interp(500.0, f_common, y_r_interp)))
        lr_mismatch = float(np.sqrt(np.mean(d_lr[mk] ** 2))) if np.any(mk) else 0.0
        return f_common, 0.5 * (y_l + y_r_interp), used_url.replace("%20R.txt", "%20L/R.txt"), round(lr_mismatch, 3)
    if got_l:
        return got_l[0], got_l[1], used_url, None
    if got_r:
        return got_r[0], got_r[1], used_url, None

    u_single = b + urllib.parse.quote(file_key + ".txt")
    try:
        txt = _http_get_text(u_single, timeout=8.0)
        f, y = parse_fr_text_table(txt)
        return f, y, u_single, None
    except Exception:
        return None


def _align_to_grid(f_raw: np.ndarray, y_raw: np.ndarray, grid_hz: np.ndarray) -> np.ndarray:
    """在对数频率轴上线性插值至公共网格，并以 500 Hz 归零。"""
    y_g = np.interp(np.log10(grid_hz), np.log10(f_raw), y_raw)
    y_500 = float(np.interp(math.log10(500.0), np.log10(grid_hz), y_g))
    return y_g - y_500


def build_fallback_download_guide(query: str, hangout_refs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """当目标耳机需手动提供频响时，返回 HuiHiFi 与 Hangout.Audio 结构化导入指引。"""
    q_enc = urllib.parse.quote(query or "")
    hangout_links = [
        {
            "label": f"{h['source_name']} · {h['full_name']} (直达链接)",
            "url": h["web_url"],
            "how_to": f"打开后导出频响 .txt，并使用 --local-fr <文件> --rig {h['rig']} 运行",
        }
        for h in (hangout_refs or [])
    ]
    return {
        "status": "MANUAL_FR_FALLBACK_REQUIRED",
        "query": query,
        "message": (
            f"未能在开放直连测台自动下载『{query}』的原始频响曲线。"
            "你可以从 Hangout.Audio 或 HuiHiFi 导出该耳塞的 .txt / .csv / .json 频响数据，"
            "然后通过 `--local-fr <文件路径>` 一键调出 v2.0 定稿『静电头戴琥珀弥散版』听感（同时生成纯软件版与 8 段硬件 EQ 协同版）！"
        ),
        "recommended_websites": [
            *hangout_links,
            {
                "label": "HuiHiFi 毁HiFi (国内 B&K 4128C / GRAS 权威库 · 原生一等支持)",
                "url": "https://huihifi.com/",
                "how_to": "搜索耳塞型号 → 保存评测页面接口 JSON（含 RAW_FR）或复制/导出两列 (Hz, dB) TXT/CSV → 传入 `--local-fr your_hui.json --rig 4128c`",
            },
            {
                "label": "Hangout.Audio / Crinacle (B&K 5128 权威库 · 原生一等支持)",
                "url": "https://graph.hangout.audio/iem/5128/",
                "how_to": "搜索耳塞型号 → 在 Graph 工具栏导出频响 .txt（支持单文件或 L.txt + R.txt 双文件同时传入）→ `--local-fr your_5128.txt --rig 5128`",
            },
            {
                "label": "Hangout.Audio / Crinacle (IEC 711 1,700+ 款全库)",
                "url": "https://graph.hangout.audio/iem/711/",
                "how_to": "搜索耳塞型号 → 导出频响 .txt → `--local-fr your_711.txt --rig 711`",
            },
            {
                "label": "Earphones Archive (B&K 5128 开放库)",
                "url": f"https://earphonesarchive.squig.link/?share={q_enc}" if q_enc else "https://earphonesarchive.squig.link/",
                "how_to": "支持直接导出 B&K 5128 测量曲线 .txt",
            },
            {
                "label": "Squiglink 全球 125+ 评测站聚合入口",
                "url": "https://squig.link/",
                "how_to": "可搜索全球各评测室的 5128 / 711 实测曲线并下载 .txt",
            },
        ],
        "supported_local_formats": [
            "HuiHiFi 官方评测接口 JSON (*.json，自动提取 RAW_FR 并配对 L/R，原生内置 B&K 4128C 弥散场基准)",
            "Hangout.Audio / Squiglink / REW 频响文本 (*.txt，支持单文件或 `--local-fr L.txt --local-fr R.txt` 双通道输入)",
            "AutoEq / 表格导出 CSV (*.csv，两列：frequency,raw 或 Hz,SPL)",
        ],
        "resume_command_examples": {
            "huihifi_4128c": f'python3 scripts/iem_to_hifi.py run --iem "{query}" --local-fr "/path/to/huihifi.json" --rig 4128c --edition both',
            "hangout_5128": f'python3 scripts/iem_to_hifi.py run --iem "{query}" --local-fr "/path/to/hangout_5128.txt" --rig 5128 --edition both',
            "hangout_711": f'python3 scripts/iem_to_hifi.py run --iem "{query}" --local-fr "/path/to/hangout_711.txt" --rig 711 --edition both',
        },
        "resume_command_example": f'python3 scripts/iem_to_hifi.py run --iem "{query}" --local-fr "/path/to/your_iem_fr.txt" --rig 5128 --edition both',
    }


def fetch_iem_bundle(
    query: str | None = None,
    *,
    local_files: list[str] | None = None,
    rig_override: str | None = None,
    include_extra_squig: bool = False,
    max_online_curves: int = 8,
    n_grid: int = 1000,
) -> dict[str, Any]:
    """端到端检索并拉取多源实测曲线族，同时兼容本地 HuiHiFi / Hangout / Squiglink / REW 文件融合。"""
    grid_hz = np.geomspace(20.0, 20000.0, n_grid)
    curves: list[MeasuredCurve] = []
    search_summary: dict[str, Any] | None = None
    hangout_refs: list[dict[str, Any]] = []
    lr_mismatches: list[float] = []

    # 1. 先解析全部用户传入的本地实测曲线（HuiHiFi 4128C / Hangout 5128 & 711 享最高优先级权重）
    local_parsed: list[tuple[Path, np.ndarray, str]] = []
    for lp_str in local_files or []:
        lp = Path(lp_str).expanduser().resolve()
        f, y, label, rig = parse_local_fr_file(lp, rig_override=rig_override)
        y_g = _align_to_grid(f, y, grid_hz)
        local_parsed.append((lp, y_g, rig))
        curves.append(MeasuredCurve(
            source_id=f"local_{lp.stem}",
            source_name=f"Local File ({lp.name})",
            rig=rig,
            label=label,
            url_or_path=str(lp),
            n_raw_points=len(f),
            hz_min=round(float(f[0]), 2),
            hz_max=round(float(f[-1]), 2),
            weight=1.45 if rig in ("5128", "4128c") else 1.20,
            fr_db_on_grid=[round(float(v), 4) for v in y_g],
        ))

    # 若用户同时传入同台架 L/R 两个文件，自动记录双耳匹配度供健康度诊断
    if len(local_parsed) == 2 and local_parsed[0][2] == local_parsed[1][2]:
        n0, n1 = local_parsed[0][0].stem.lower(), local_parsed[1][0].stem.lower()
        if (n0.endswith((" l", "_l", "-l")) and n1.endswith((" r", "_r", "-r"))) or (
            n1.endswith((" l", "_l", "-l")) and n0.endswith((" r", "_r", "-r"))
        ):
            mk = (grid_hz >= 100.0) & (grid_hz <= 8000.0)
            lr_mismatches.append(round(float(np.sqrt(np.mean((local_parsed[0][1][mk] - local_parsed[1][1][mk]) ** 2))), 3))

    # 2. 在线跨测台检索与拉取
    if query:
        search_summary = search_iem(query, include_extra_squig=include_extra_squig, top_k=30)
        all_hits = search_summary["hits"]
        dl_hits = [h for h in all_hits if h["direct_downloadable"]]
        if not dl_hits and not include_extra_squig:
            search_summary = search_iem(query, include_extra_squig=True, top_k=30)
            all_hits = search_summary["hits"]
            dl_hits = [h for h in all_hits if h["direct_downloadable"]]

        hangout_refs = [h for h in all_hits if not h["direct_downloadable"]][:4]

        if dl_hits:
            top_sc = dl_hits[0]["score"]
            chosen = [h for h in dl_hits if h["score"] >= max(62.0, top_sc - 14.0)]
            seen_src: set[str] = set()
            selected_jobs: list[tuple[dict[str, Any], str]] = []
            for h in chosen:
                if h["source_id"] in seen_src:
                    continue
                seen_src.add(h["source_id"])
                for fk in h["file_keys"][:2]:
                    selected_jobs.append((h, fk))
                    if len(selected_jobs) >= max_online_curves:
                        break
                if len(selected_jobs) >= max_online_curves:
                    break

            def _dl_one(job: tuple[dict[str, Any], str]) -> tuple[MeasuredCurve, float | None] | None:
                h, fk = job
                res = _download_squig_pair(h["base_url"], fk)
                if res is None:
                    return None
                f, y, u, lrm = res
                y_g = _align_to_grid(f, y, grid_hz)
                w = 1.25 if h["rig"] == "5128" else 0.85
                return (
                    MeasuredCurve(
                        source_id=h["source_id"],
                        source_name=h["source_name"],
                        rig=h["rig"],
                        label=f"{h['full_name']} [{fk}]",
                        url_or_path=u,
                        n_raw_points=len(f),
                        hz_min=round(float(f[0]), 2),
                        hz_max=round(float(f[-1]), 2),
                        weight=w,
                        fr_db_on_grid=[round(float(v), 4) for v in y_g],
                    ),
                    lrm,
                )

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                for out_item in ex.map(_dl_one, selected_jobs):
                    if out_item is not None:
                        c, lrm = out_item
                        curves.append(c)
                        if lrm is not None:
                            lr_mismatches.append(lrm)

    if not curves:
        fallback = build_fallback_download_guide(query or "custom_iem", hangout_refs)
        raise RuntimeError(json.dumps(fallback, ensure_ascii=False, indent=2))

    tot_w = sum(c.weight for c in curves)
    for c in curves:
        c.weight = round(c.weight / tot_w, 4)

    rigs_present = sorted({c.rig for c in curves})
    has_5128 = any(c.rig == "5128" for c in curves)
    has_4128c = any(c.rig == "4128c" for c in curves)
    dominant_rig = "5128" if has_5128 else ("4128c" if has_4128c else "711")

    return {
        "iem_name": query or curves[0].label,
        "dominant_rig": dominant_rig,
        "rigs_present": rigs_present,
        "grid_hz": [round(float(x), 4) for x in grid_hz],
        "curves": [asdict(c) for c in curves],
        "measured_lr_mismatch_rmse_db": round(float(np.median(lr_mismatches)), 3) if lr_mismatches else None,
        "hangout_index_matches": hangout_refs,
        "huihifi_tip": (search_summary or {}).get("huihifi_manual_tip", ""),
    }
