#!/usr/bin/env python3
"""iem=>hifi 四级合规多源 IEM 频响检索、拉取与本地解析引擎。

遵循 100% 开放、透明、合规原则（零付费 API Key，绝不绕过任何站点 WAF/403/468 防护）：
1. Tier 1 · 开放 B&K 5128 Squiglink 优先池（Earphones Archive 5128 / Fox Told Me So 5128 / Listener 5128）；
2. Tier 2 · 开放 IEC 711 Squiglink 联邦测台池（Super* Review / Paul Wasabii / Aftersound / TimTuned / Precog / HBB / Jaytiss / Pragmatic 等，支持 --all-squig 动态扩展全网 125 站）；
3. Tier 3 · Hangout.Audio (Crinacle 5128 & 711) 实时索引检索与直达对比链接生成；
4. Tier 4 · 本地多格式无损解析导入（支持 HuiHiFi 官方 RAW_FR JSON、Hangout/Squiglink/REW TXT、AutoEq CSV），自动嗅探测台类型并多源融合。
"""
from __future__ import annotations

import concurrent.futures
import csv
import json
import math
import re
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

USER_AGENT = "iem-to-hifi/1.0 (+https://github.com/juneloveirise/iem-to-hifi)"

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

    # 检查每个查询词元是否精确命中独立词元或安全边界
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
        # 特殊兼容无空格连写，如 "Blessing3" vs "Blessing 3"
        if len(q_norm) >= 5 and q_norm in full_norm:
            if not (q_norm[-1].isdigit() and re.search(re.escape(q_norm) + r"\d", full_norm)):
                coverage = 0.90
            else:
                return 0.0
        else:
            return 0.0

    # 额外惩戒无关多余词，让精准型号排最前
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
    """可选从 https://squig.link/squigsites.json 动态扩展更多开放 711 测台。"""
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
                if db.get("type") == "IEMs":
                    fld = db.get("folder", "/")
                    full_b = (base_root + fld).rstrip("/") + "/"
                    if full_b.rstrip("/") not in known_bases:
                        known_bases.add(full_b.rstrip("/"))
                        extras.append({
                            "id": f"squig_{u}_711",
                            "name": f"{st.get('name', u)} (IEC 711)",
                            "rig": "711",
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
                # 5128 测台加权优先展示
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
            f"HuiHiFi (https://huihifi.com/) 当前启用了防脚本 468 保护；如需融入 HuiHiFi B&K 4128C / GRAS 5010 曲线，"
            f"请在浏览器检索『{query}』并将页面数据保存为 JSON/TXT 后通过 --local-fr 传入。"
        ),
    }


def parse_fr_text_table(text: str) -> tuple[np.ndarray, np.ndarray]:
    """解析 REW / Squiglink / Hangout / AutoEq CSV/TSV/空格分隔的频响文本。"""
    freqs: list[float] = []
    spls: list[float] = []
    for raw_ln in text.splitlines():
        ln = raw_ln.strip()
        if not ln or ln.startswith(("*", "#", "//")):
            continue
        parts = re.split(r"[\s,;]+", ln)
        if len(parts) < 2:
            continue
        try:
            f = float(parts[0])
            db = float(parts[1])
            if 5.0 <= f <= 40000.0 and math.isfinite(db):
                freqs.append(f)
                spls.append(db)
        except ValueError:
            continue
    if len(freqs) < 25:
        raise ValueError(f"有效频响采样点过少 ({len(freqs)} 点)，请检查输入文件格式。")
    arr_f = np.asarray(freqs, dtype=np.float64)
    arr_y = np.asarray(spls, dtype=np.float64)
    order = np.argsort(arr_f)
    arr_f, arr_y = arr_f[order], arr_y[order]
    uniq_f, idx = np.unique(arr_f, return_index=True)
    return uniq_f, arr_y[idx]


def parse_huihifi_json(obj: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, str, str]:
    """解析 HuiHiFi 官方评估 JSON (支持 data.datas[*].project.code == 'RAW_FR' 的 children[*].dataSet 及扁平结构)。"""
    data = obj.get("data", obj)
    title = str(data.get("title", "HuiHiFi Local IEM"))
    datas = data.get("datas", [])
    pts: list[Any] = []
    for item in datas:
        if not isinstance(item, dict):
            continue
        proj = item.get("project") if isinstance(item.get("project"), dict) else {}
        code = str(proj.get("code") or item.get("type") or "").upper()
        if code in ("RAW_FR", "FR"):
            # 官方嵌套结构：children[*].dataSet = [['Freq(Hz)', 'SPL(dB)'], ['20', '98.755'], ...]
            children = item.get("children") or []
            if children and isinstance(children[0], dict):
                # 优先选 defaultShow == True 的默认曲线，否则取第 1 条
                chosen_ch = next((c for c in children if c.get("defaultShow") and c.get("dataSet")), children[0])
                pts = chosen_ch.get("dataSet") or []
            if not pts:
                pts = item.get("dataSet") or item.get("data") or item.get("points") or []
            if pts:
                break
    if not pts:
        raise ValueError("JSON 中未找到 HuiHiFi RAW_FR 字段或 dataSet 曲线点。")
    freqs, spls = [], []
    for pt in pts:
        try:
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                f, y = float(pt[0]), float(pt[1])
            elif isinstance(pt, dict):
                f = float(pt.get("x", pt.get("freq", pt.get("hz", 0))))
                y = float(pt.get("y", pt.get("spl", pt.get("db", 0))))
            else:
                continue
        except (ValueError, TypeError):
            continue
        if 5.0 <= f <= 40000.0 and math.isfinite(y):
            freqs.append(f)
            spls.append(y)
    if len(freqs) < 25:
        raise ValueError("HuiHiFi JSON 中有效 RAW_FR 采样点不足。")
    arr_f = np.asarray(freqs, dtype=np.float64)
    arr_y = np.asarray(spls, dtype=np.float64)
    order = np.argsort(arr_f)
    arr_f, arr_y = arr_f[order], arr_y[order]
    uniq_f, idx = np.unique(arr_f, return_index=True)
    rig = "4128c" if "4128" in json.dumps(data, ensure_ascii=False) else "gras"
    return uniq_f, arr_y[idx], title, rig


def parse_local_fr_file(path: Path, rig_override: str | None = None) -> tuple[np.ndarray, np.ndarray, str, str]:
    """自动识别本地 HuiHiFi JSON / AutoEq CSV / Squiglink & REW TXT 频响文件。"""
    raw = path.read_text(encoding="utf-8", errors="replace")
    low_name = path.name.lower()
    if path.suffix.lower() == ".json":
        obj = json.loads(raw)
        f, y, title, rig = parse_huihifi_json(obj)
        return f, y, title, (rig_override or rig)

    f, y = parse_fr_text_table(raw)
    rig = rig_override
    if not rig:
        if "5128" in low_name or "5128" in raw[:400].lower():
            rig = "5128"
        elif "4128" in low_name or "hui" in low_name:
            rig = "4128c"
        elif "711" in low_name or "iec" in low_name or "coupler" in raw[:400].lower():
            rig = "711"
        else:
            rig = "711"
    return f, y, path.stem, rig


def _download_squig_pair(base_url: str, file_key: str) -> tuple[np.ndarray, np.ndarray, str] | None:
    """下载 Squiglink 开放站点单款耳塞曲线（自动同时抓取 L/R 并平均，若仅单文件则直接读取）。"""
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
        y_r_interp = np.interp(f_common, got_r[0], got_r[1])
        return f_common, 0.5 * (got_l[1] + y_r_interp), used_url.replace("%20R.txt", "%20L/R.txt")
    if got_l:
        return got_l[0], got_l[1], used_url
    if got_r:
        return got_r[0], got_r[1], used_url

    u_single = b + urllib.parse.quote(file_key + ".txt")
    try:
        txt = _http_get_text(u_single, timeout=8.0)
        f, y = parse_fr_text_table(txt)
        return f, y, u_single
    except Exception:
        return None


def _align_to_grid(f_raw: np.ndarray, y_raw: np.ndarray, grid_hz: np.ndarray) -> np.ndarray:
    """在对数频率轴上线性插值至公共网格，并以 500 Hz 归零。"""
    y_g = np.interp(np.log10(grid_hz), np.log10(f_raw), y_raw)
    y_500 = float(np.interp(math.log10(500.0), np.log10(grid_hz), y_g))
    return y_g - y_500


def build_fallback_download_guide(query: str, hangout_refs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """当目标耳机无法自动直连抓取时，返回结构化兜底检索网址与本地 TXT/CSV/JSON 导入说明。"""
    q_enc = urllib.parse.quote(query or "")
    hangout_links = [
        {"label": f"{h['source_name']} · {h['full_name']}", "url": h["web_url"]}
        for h in (hangout_refs or [])
    ]
    return {
        "status": "MANUAL_FR_FALLBACK_REQUIRED",
        "query": query,
        "message": (
            f"未能在开放直连测台自动下载『{query}』的原始频响曲线。"
            "请前往以下任一权威频响网站搜索该型号并导出/下载频响 .txt / .csv / .json 文件，"
            "或直接上传你已有的频响测量文件，然后使用 `--local-fr <文件路径>` 重新运行即可自动接力完成全套极限调教！"
        ),
        "recommended_websites": [
            *hangout_links,
            {
                "label": "Hangout.Audio / Crinacle (B&K 5128 优先)",
                "url": "https://graph.hangout.audio/iem/5128/",
                "how_to": "搜索耳塞型号 → 点击 Equalizer/Export 导出频响 .txt，或另存数据文件后通过 --local-fr 传入",
            },
            {
                "label": "Hangout.Audio / Crinacle (IEC 711 历史全库)",
                "url": "https://graph.hangout.audio/iem/711/",
                "how_to": "覆盖 1,200+ 款耳塞，同样支持搜索并导出频响 .txt",
            },
            {
                "label": "HuiHiFi 毁HiFi (国内 B&K 4128C / GRAS 5010 权威库)",
                "url": "https://huihifi.com/",
                "how_to": "在浏览器打开搜索型号（如国内新品/国产卷王），保存评测 JSON 或频响 TXT 后通过 --local-fr 传入（已内置 HuiHiFi RAW_FR JSON 解析器！）",
            },
            {
                "label": "Earphones Archive (B&K 5128 开放库)",
                "url": f"https://earphonesarchive.squig.link/?share={q_enc}" if q_enc else "https://earphonesarchive.squig.link/",
                "how_to": "510+ 款 B&K 5128 测量，支持直接导出曲线 .txt",
            },
            {
                "label": "Squiglink 全球 125+ 评测站聚合入口",
                "url": "https://squig.link/",
                "how_to": "可在顶部站点列表搜索各路 UP 主与评测室的 5128 / 711 实测曲线并下载 .txt",
            },
        ],
        "supported_local_formats": [
            "REW / Squiglink / Hangout 频响文本 (*.txt，两列或三列：Hz SPL [Phase])",
            "AutoEq 标准 CSV (*.csv，列头 frequency,raw)",
            "HuiHiFi 官方评估接口 JSON (*.json，自动提取 data.datas[*].RAW_FR)",
        ],
        "resume_command_example": f'python3 scripts/iem_to_hifi.py run --iem "{query}" --local-fr "/path/to/your_iem_fr.txt" --rig 5128',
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
    """端到端检索并拉取多源实测曲线族，同时兼容本地 HuiHiFi/Hangout/REW 文件融合。"""
    grid_hz = np.geomspace(20.0, 20000.0, n_grid)
    curves: list[MeasuredCurve] = []
    search_summary: dict[str, Any] | None = None
    hangout_refs: list[dict[str, Any]] = []

    # 1. 先解析全部用户传入的本地实测曲线（最高优先级权重）
    for lp_str in local_files or []:
        lp = Path(lp_str).expanduser().resolve()
        f, y, label, rig = parse_local_fr_file(lp, rig_override=rig_override)
        y_g = _align_to_grid(f, y, grid_hz)
        curves.append(MeasuredCurve(
            source_id=f"local_{lp.stem}",
            source_name=f"Local File ({lp.name})",
            rig=rig,
            label=label,
            url_or_path=str(lp),
            n_raw_points=len(f),
            hz_min=round(float(f[0]), 2),
            hz_max=round(float(f[-1]), 2),
            weight=1.35 if rig in ("5128", "4128c") else 1.10,
            fr_db_on_grid=[round(float(v), 4) for v in y_g],
        ))

    # 2. 在线跨测台检索与拉取
    if query:
        search_summary = search_iem(query, include_extra_squig=include_extra_squig, top_k=30)
        all_hits = search_summary["hits"]
        # 如果核心 12 站无命中，自动启用全网 125 站二次检索！
        dl_hits = [h for h in all_hits if h["direct_downloadable"]]
        if not dl_hits and not include_extra_squig:
            search_summary = search_iem(query, include_extra_squig=True, top_k=30)
            all_hits = search_summary["hits"]
            dl_hits = [h for h in all_hits if h["direct_downloadable"]]

        hangout_refs = [h for h in all_hits if not h["direct_downloadable"]][:4]

        # 挑选最优匹配：按最高分过滤，保留前 max_online_curves 条（优先 5128，再补充多 711 测台防单机偏差）
        if dl_hits:
            top_sc = dl_hits[0]["score"]
            chosen = [h for h in dl_hits if h["score"] >= max(62.0, top_sc - 14.0)]
            seen_src: set[str] = set()
            selected_jobs: list[tuple[dict[str, Any], str]] = []
            for h in chosen:
                if h["source_id"] in seen_src:
                    continue
                seen_src.add(h["source_id"])
                # 每个测台最多取前 2 个变体（如不同耳套/滤网）
                for fk in h["file_keys"][:2]:
                    selected_jobs.append((h, fk))
                    if len(selected_jobs) >= max_online_curves:
                        break
                if len(selected_jobs) >= max_online_curves:
                    break

            def _dl_one(job: tuple[dict[str, Any], str]) -> MeasuredCurve | None:
                h, fk = job
                res = _download_squig_pair(h["base_url"], fk)
                if res is None:
                    return None
                f, y, u = res
                y_g = _align_to_grid(f, y, grid_hz)
                w = 1.25 if h["rig"] == "5128" else 0.85
                return MeasuredCurve(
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
                )

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                for c in ex.map(_dl_one, selected_jobs):
                    if c is not None:
                        curves.append(c)

    if not curves:
        fallback = build_fallback_download_guide(query or "custom_iem", hangout_refs)
        raise RuntimeError(json.dumps(fallback, ensure_ascii=False, indent=2))

    # 归一化权重并判断主导测台体系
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
        "hangout_index_matches": hangout_refs,
        "huihifi_tip": (search_summary or {}).get("huihifi_manual_tip", ""),
    }
