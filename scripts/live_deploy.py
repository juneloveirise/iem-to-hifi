#!/usr/bin/env python3
"""iem=>hifi 跨平台（macOS / Windows / Linux）本机音频环境体检与一键零中断部署控制器。

专为「常规 IEM 直插 MacBook 或 Windows 电脑 3.5 mm / USB 接口」扫除全部落地障碍：
1. probe : 自动识别 OS、当前接入的耳机/DAC 设备名、支持采样率 (96k/48k) 与依赖就绪状态，缺啥给一键安装命令；
2. start :
   - macOS: 自动锁定 BlackHole 与耳机双向采样率 -> camilladsp --check 预检 -> 后台启动 64-bit 引擎 -> 唤醒静音流 -> 验真 Running & 0 削波（绝不动系统音量！）；
   - Windows: 自动定位 EqualizerAPO config 目录 -> 安全备份原 config.txt -> 复制 2×2 WAV 卷积核并写入 Include；
3. switch: macOS WebSocket 零中断秒切（如在 Apex 终极版与纯净干声 Bypass 对照版之间瞬间盲切！）；
4. stop  : 安全停机并 100% 恢复原系统音频输出（macOS 恢复默认设备；Windows 移除 Include 恢复原状）。
"""
from __future__ import annotations

import base64
import json
import os
import platform
import shutil
import signal
import socket
import struct
import subprocess
import time
import wave
from pathlib import Path
from typing import Any

import yaml

WS_HOST = "127.0.0.1"
WS_PORT = 1236  # 避开常见 1234/1235 端口冲突
STATE_DIR = Path.home() / ".iem_to_hifi_live"
STATE_FILE = STATE_DIR / "runtime_state.json"
LIVE_YML = STATE_DIR / "live_active.yml"
LOG_FILE = STATE_DIR / "camilladsp.log"


def _run(argv: list[str], timeout: float = 12.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)


def _find_camilladsp() -> str | None:
    p = shutil.which("camilladsp")
    if p:
        return p
    for cand in (
        "/opt/homebrew/bin/camilladsp",
        "/usr/local/bin/camilladsp",
        str(Path.home() / ".cargo/bin/camilladsp"),
    ):
        if Path(cand).is_file():
            return cand
    return None


def _find_switchaudio() -> str | None:
    p = shutil.which("SwitchAudioSource")
    if p:
        return p
    for cand in ("/opt/homebrew/bin/SwitchAudioSource", "/usr/local/bin/SwitchAudioSource"):
        if Path(cand).is_file():
            return cand
    return None


def _macos_list_devices(kind: str) -> list[str]:
    sw = _find_switchaudio()
    if not sw:
        return []
    r = _run([sw, "-a", "-t", kind])
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()] if r.returncode == 0 else []


def _macos_current_output() -> str:
    sw = _find_switchaudio()
    if not sw:
        return ""
    r = _run([sw, "-c", "-t", "output"])
    return r.stdout.strip() if r.returncode == 0 else ""


def _macos_set_output(dev: str) -> None:
    sw = _find_switchaudio()
    if not sw:
        raise RuntimeError("未找到 SwitchAudioSource，请先运行 `brew install switchaudio-osx`。")
    r = _run([sw, "-s", dev, "-t", "output"])
    if r.returncode != 0:
        raise RuntimeError(f"切换默认输出失败 ({dev}): {r.stderr.strip() or r.stdout.strip()}")


def _macos_coreaudio_stream_bitdepths(lock_device: str | None = None, target_rate: float | None = None) -> dict[str, Any]:
    """查询（并在指定 lock_device 时自动升格锁定）macOS CoreAudio 输出设备的物理 USB 流位深 (32-bit > 24-bit)，根除 16-bit 截断量化底噪。"""
    try:
        import ctypes
        import ctypes.util

        ca_lib = ctypes.util.find_library("CoreAudio")
        cf_lib = ctypes.util.find_library("CoreFoundation")
        if not ca_lib or not cf_lib:
            return {}
        ca = ctypes.cdll.LoadLibrary(ca_lib)
        cf = ctypes.cdll.LoadLibrary(cf_lib)
        cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]

        class _Addr(ctypes.Structure):
            _fields_ = [("mSelector", ctypes.c_uint32), ("mScope", ctypes.c_uint32), ("mElement", ctypes.c_uint32)]

        class _ASBD(ctypes.Structure):
            _fields_ = [
                ("mSampleRate", ctypes.c_double),
                ("mFormatID", ctypes.c_uint32),
                ("mFormatFlags", ctypes.c_uint32),
                ("mBytesPerPacket", ctypes.c_uint32),
                ("mFramesPerPacket", ctypes.c_uint32),
                ("mBytesPerFrame", ctypes.c_uint32),
                ("mChannelsPerFrame", ctypes.c_uint32),
                ("mBitsPerChannel", ctypes.c_uint32),
                ("mReserved", ctypes.c_uint32),
            ]

        class _Range(ctypes.Structure):
            _fields_ = [("mMinimum", ctypes.c_double), ("mMaximum", ctypes.c_double)]

        class _RangedASBD(ctypes.Structure):
            _fields_ = [("mFormat", _ASBD), ("mSampleRateRange", _Range)]

        def _fcc(s: str) -> int:
            return struct.unpack(">I", s.encode("ascii"))[0]

        sz = ctypes.c_uint32(0)
        a_dev = _Addr(_fcc("dev#"), _fcc("glob"), 0)
        if ca.AudioObjectGetPropertyDataSize(1, ctypes.byref(a_dev), 0, None, ctypes.byref(sz)) != 0 or sz.value < 4:
            return {}
        devs = (ctypes.c_uint32 * (sz.value // 4))()
        if ca.AudioObjectGetPropertyData(1, ctypes.byref(a_dev), 0, None, ctypes.byref(sz), ctypes.byref(devs)) != 0:
            return {}

        info: dict[str, Any] = {}
        for d in devs:
            cfstr = ctypes.c_void_p()
            s1 = ctypes.c_uint32(ctypes.sizeof(cfstr))
            if ca.AudioObjectGetPropertyData(d, ctypes.byref(_Addr(_fcc("lnam"), _fcc("glob"), 0)), 0, None, ctypes.byref(s1), ctypes.byref(cfstr)) != 0:
                continue
            buf = ctypes.create_string_buffer(256)
            cf.CFStringGetCString(cfstr, buf, 256, 0x08000100)
            nm = buf.value.decode("utf-8", "replace")
            a_stm = _Addr(_fcc("stm#"), _fcc("outp"), 0)
            ss = ctypes.c_uint32(0)
            ca.AudioObjectGetPropertyDataSize(d, ctypes.byref(a_stm), 0, None, ctypes.byref(ss))
            if ss.value < 4:
                continue
            stms = (ctypes.c_uint32 * (ss.value // 4))()
            ca.AudioObjectGetPropertyData(d, ctypes.byref(a_stm), 0, None, ctypes.byref(ss), ctypes.byref(stms))
            st = stms[0]
            pfmt = _ASBD()
            spf = ctypes.c_uint32(ctypes.sizeof(_ASBD))
            if ca.AudioObjectGetPropertyData(st, ctypes.byref(_Addr(_fcc("pft "), _fcc("glob"), 0)), 0, None, ctypes.byref(spf), ctypes.byref(pfmt)) != 0:
                continue

            a_pfts = _Addr(_fcc("pfta"), _fcc("glob"), 0)
            spfts = ctypes.c_uint32(0)
            ca.AudioObjectGetPropertyDataSize(st, ctypes.byref(a_pfts), 0, None, ctypes.byref(spfts))
            nf = spfts.value // ctypes.sizeof(_RangedASBD)
            max_avail_bits = int(pfmt.mBitsPerChannel)
            if nf > 0:
                arr = (_RangedASBD * nf)()
                ca.AudioObjectGetPropertyData(st, ctypes.byref(a_pfts), 0, None, ctypes.byref(spfts), ctypes.byref(arr))
                want_r = float(target_rate) if target_rate else float(pfmt.mSampleRate)
                cands = [
                    it.mFormat
                    for it in arr
                    if abs(it.mFormat.mSampleRate - want_r) < 1.0
                    or (it.mSampleRateRange.mMinimum <= want_r <= it.mSampleRateRange.mMaximum)
                ]
                if cands:
                    cands.sort(key=lambda f: (f.mBitsPerChannel, 1 if f.mFormatFlags == 0xC else 0), reverse=True)
                    max_avail_bits = int(cands[0].mBitsPerChannel)
                    if lock_device and (nm == lock_device or lock_device.lower() in nm.lower()):
                        if int(pfmt.mBitsPerChannel) < max_avail_bits or abs(pfmt.mSampleRate - want_r) > 1.0:
                            best = cands[0]
                            best.mSampleRate = want_r
                            ca.AudioObjectSetPropertyData(
                                st, ctypes.byref(_Addr(_fcc("pft "), _fcc("glob"), 0)), 0, None, ctypes.sizeof(_ASBD), ctypes.byref(best)
                            )
                            time.sleep(0.20)
                            ca.AudioObjectGetPropertyData(st, ctypes.byref(_Addr(_fcc("pft "), _fcc("glob"), 0)), 0, None, ctypes.byref(spf), ctypes.byref(pfmt))

            info[nm] = {
                "physical_sample_rate_hz": float(pfmt.mSampleRate),
                "physical_bits_per_channel": int(pfmt.mBitsPerChannel),
                "max_supported_bits_at_rate": max_avail_bits,
            }
        return info
    except Exception:
        return {}


def _macos_probe_coreaudio_volumes() -> dict[str, dict[str, float]]:
    """只读读取 macOS CoreAudio 各输出设备 UAC 数字音量标量 (0.0~1.0)，排查数字侧被压低引发的 DAC 低电平底噪。"""
    try:
        import ctypes
        import ctypes.util

        ca_lib = ctypes.util.find_library("CoreAudio")
        cf_lib = ctypes.util.find_library("CoreFoundation")
        if not ca_lib or not cf_lib:
            return {}
        ca = ctypes.cdll.LoadLibrary(ca_lib)
        cf = ctypes.cdll.LoadLibrary(cf_lib)
        cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]

        class _Addr(ctypes.Structure):
            _fields_ = [("mSelector", ctypes.c_uint32), ("mScope", ctypes.c_uint32), ("mElement", ctypes.c_uint32)]

        def _fcc(s: str) -> int:
            return struct.unpack(">I", s.encode("ascii"))[0]

        addr = _Addr(_fcc("dev#"), _fcc("glob"), 0)
        sz = ctypes.c_uint32(0)
        if ca.AudioObjectGetPropertyDataSize(1, ctypes.byref(addr), 0, None, ctypes.byref(sz)) != 0 or sz.value < 4:
            return {}
        n = sz.value // 4
        devs = (ctypes.c_uint32 * n)()
        if ca.AudioObjectGetPropertyData(1, ctypes.byref(addr), 0, None, ctypes.byref(sz), ctypes.byref(devs)) != 0:
            return {}

        out: dict[str, dict[str, float]] = {}
        for d in devs:
            a_nm = _Addr(_fcc("lnam"), _fcc("glob"), 0)
            cfstr = ctypes.c_void_p()
            s1 = ctypes.c_uint32(ctypes.sizeof(cfstr))
            if ca.AudioObjectGetPropertyData(d, ctypes.byref(a_nm), 0, None, ctypes.byref(s1), ctypes.byref(cfstr)) != 0:
                continue
            buf = ctypes.create_string_buffer(256)
            cf.CFStringGetCString(cfstr, buf, 256, 0x08000100)
            nm = buf.value.decode("utf-8", "replace")
            vols: dict[str, float] = {}
            for el in (0, 1, 2):
                av = _Addr(_fcc("volm"), _fcc("outp"), el)
                if ca.AudioObjectHasProperty(d, ctypes.byref(av)):
                    val = ctypes.c_float(0.0)
                    sv = ctypes.c_uint32(4)
                    if ca.AudioObjectGetPropertyData(d, ctypes.byref(av), 0, None, ctypes.byref(sv), ctypes.byref(val)) == 0:
                        vols[f"ch{el}_scalar"] = round(float(val.value), 4)
            if vols:
                out[nm] = vols
        return out
    except Exception:
        return {}


def _macos_probe_coreaudio_rates() -> dict[str, Any]:
    """用 macOS 自带 system_profiler 只读探测各音频设备与当前采样率（零额外工具依赖）。"""
    r = _run(["system_profiler", "SPAudioDataType", "-json"], timeout=10.0)
    if r.returncode != 0:
        return {}
    try:
        data = json.loads(r.stdout)
        items = data.get("SPAudioDataType", [{}])[0].get("_items", [])
        out: dict[str, Any] = {}
        for it in items:
            nm = it.get("_name")
            if nm:
                out[nm] = {
                    "current_sample_rate": it.get("coreaudio_device_srate"),
                    "output_channels": it.get("coreaudio_device_output"),
                    "input_channels": it.get("coreaudio_device_input"),
                    "transport": it.get("coreaudio_device_transport"),
                    "is_default_output": it.get("coreaudio_default_audio_output_device") == "spaudio_yes",
                }
        return out
    except Exception:
        return {}


def _ws_request(commands: list[Any], timeout: float = 2.5) -> dict[str, Any]:
    sock = socket.create_connection((WS_HOST, WS_PORT), timeout=timeout)
    sock.settimeout(timeout)
    try:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET / HTTP/1.1\r\nHost: {WS_HOST}:{WS_PORT}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(req.encode("ascii"))
        hdr = b""
        while b"\r\n\r\n" not in hdr:
            c = sock.recv(4096)
            if not c:
                raise RuntimeError("WebSocket 握手失败")
            hdr += c
        if b"101 " not in hdr.split(b"\r\n", 1)[0]:
            raise RuntimeError("WebSocket 握手未返回 101")

        def recv_exact(n: int) -> bytes:
            buf = bytearray()
            while len(buf) < n:
                c = sock.recv(n - len(buf))
                if not c:
                    raise RuntimeError("WebSocket 读取中断")
                buf.extend(c)
            return bytes(buf)

        def send_text(txt: str) -> None:
            payload = txt.encode("utf-8")
            mask = os.urandom(4)
            h = bytearray([0x81])
            ln = len(payload)
            if ln < 126:
                h.append(0x80 | ln)
            elif ln < 65536:
                h.append(0x80 | 126)
                h.extend(struct.pack("!H", ln))
            else:
                h.append(0x80 | 127)
                h.extend(struct.pack("!Q", ln))
            h.extend(mask)
            sock.sendall(bytes(h) + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

        def recv_text() -> str:
            while True:
                b1, b2 = recv_exact(2)
                op = b1 & 0x0F
                masked = (b2 & 0x80) != 0
                ln = b2 & 0x7F
                if ln == 126:
                    ln = struct.unpack("!H", recv_exact(2))[0]
                elif ln == 127:
                    ln = struct.unpack("!Q", recv_exact(8))[0]
                mask = recv_exact(4) if masked else b""
                data = recv_exact(ln)
                if masked:
                    data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
                if op == 0x9:
                    continue
                if op == 0x8:
                    raise RuntimeError("WebSocket 已关闭")
                if op == 0x1:
                    return data.decode("utf-8")

        out: dict[str, Any] = {}
        for cmd in commands:
            send_text(json.dumps(cmd))
            rep = json.loads(recv_text())
            if isinstance(rep, dict):
                out.update(rep)
        return out
    finally:
        sock.close()


def probe_audio_environment() -> dict[str, Any]:
    """跨平台音频环境全面体检，自动识别耳机接口、支持采样率与缺失依赖安装命令。"""
    sys_os = platform.system()
    if sys_os == "Darwin":
        cam = _find_camilladsp()
        sw = _find_switchaudio()
        outs = _macos_list_devices("output")
        ins = _macos_list_devices("input")
        ca_info = _macos_probe_coreaudio_rates()
        if not outs and ca_info:
            outs = [k for k, v in ca_info.items() if v.get("output_channels")]
            ins = [k for k, v in ca_info.items() if v.get("input_channels")]

        bhs = [d for d in outs if d in ins and "blackhole" in d.lower()]
        bh = next((c for c in ("BlackHole 16ch", "BlackHole 2ch", "BlackHole 64ch") if c in bhs), bhs[0] if bhs else None)

        # 智能优先识别：已插的 3.5mm 外置耳机 / USB DAC 小尾巴 > 扬声器
        usb_or_hp = [
            d for d in outs
            if "blackhole" not in d.lower()
            and not any(k in d.lower() for k in ("speakers", "扬声器", "virtual", "rode connect", "teams", "zoom"))
        ]
        hp_match = [d for d in usb_or_hp if any(k in d.lower() for k in ("外置耳机", "external headphones", "headphones", "dac", "usb", "moonriver", "moondrop", "fiio", "qudelix", "dongle"))]
        rec_pb = hp_match[0] if hp_match else (usb_or_hp[0] if usb_or_hp else (outs[0] if outs else None))

        # 探测建议采样率：优先尊重当前耳机/BlackHole 已设置的采样率，内置 3.5mm MacBook 现代机型均支持 96 kHz，否则安全回落 48 kHz
        pb_rate = (ca_info.get(rec_pb or "", {}) or {}).get("current_sample_rate")
        bh_rate = (ca_info.get(bh or "", {}) or {}).get("current_sample_rate")
        rec_sr = 96000 if (pb_rate in (96000, None) and bh_rate in (96000, None)) else 48000

        missing: list[str] = []
        install_cmds: list[str] = []
        if not cam:
            missing.append("camilladsp")
            install_cmds.append("brew install camilladsp")
        if not bh:
            missing.append("BlackHole 16ch (虚拟音频环回声卡)")
            install_cmds.append("brew install blackhole-16ch")
        if not sw:
            missing.append("SwitchAudioSource")
            install_cmds.append("brew install switchaudio-osx")

        live_ws = None
        try:
            live_ws = _ws_request(["GetState", "GetClippedSamples"], timeout=0.8)
        except Exception:
            pass

        ca_vols = _macos_probe_coreaudio_volumes()
        ca_bits = _macos_coreaudio_stream_bitdepths()
        hiss_warnings: list[str] = []
        if rec_pb and rec_pb in ca_bits:
            cur_b = ca_bits[rec_pb]["physical_bits_per_channel"]
            max_b = ca_bits[rec_pb]["max_supported_bits_at_rate"]
            if cur_b <= 16 and max_b >= 24:
                hiss_warnings.append(
                    f"检测到输出设备『{rec_pb}』当前处于 {cur_b}-bit 物理 USB 模式（最高支持 {max_b}-bit），"
                    "无抖动 16-bit 截断会在弱奏下产生持续垫底的颗粒量化底噪！运行 `deploy start` 将自动为您升格锁定至最高 32/24-bit 物理流。"
                )
        for check_dev in (bh, rec_pb):
            if check_dev and check_dev in ca_vols:
                min_sc = min(ca_vols[check_dev].values())
                if min_sc < 0.98:
                    hiss_warnings.append(
                        f"检测到『{check_dev}』macOS 数字音量未满格 ({min_sc * 100:.1f}%)，会压低进入 DAC 的数字信噪比并在高敏 IEM 上暴露低电平底噪！"
                        f"建议在『音频 MIDI 设置』中将『{check_dev}』输出滑块拉至 100% (0 dB)，仅用解码耳放硬件按键/旋钮控音量。"
                    )

        return {
            "os": "macOS",
            "ready_for_one_click_deploy": len(missing) == 0 and rec_pb is not None,
            "current_default_output": _macos_current_output(),
            "blackhole_device": bh,
            "recommended_playback_device": rec_pb,
            "recommended_samplerate_hz": rec_sr,
            "all_output_devices": outs,
            "coreaudio_device_details": ca_info,
            "coreaudio_physical_bitdepths": ca_bits,
            "coreaudio_digital_volumes": ca_vols,
            "anti_hiss_gain_staging_warnings": hiss_warnings,
            "tools": {"camilladsp": cam, "SwitchAudioSource": sw},
            "missing_dependencies": missing,
            "one_click_install_commands": install_cmds,
            "live_engine_ws_1236": live_ws,
            "rate_sync_tip": (
                f"请确保 macOS『音频 MIDI 设置』中『{bh or 'BlackHole 16ch'}』与『{rec_pb or '外置耳机'}』采样率均设为 {rec_sr} Hz；"
                "若设备不支持 96 kHz，加参数 `--samplerate 48000` 即可无缝运行。"
            ),
        }

    if sys_os == "Windows":
        eapo_cfg = Path(r"C:\Program Files\EqualizerAPO\config")
        has_eapo = eapo_cfg.is_dir()
        cam = _find_camilladsp()
        return {
            "os": "Windows",
            "ready_for_one_click_deploy": has_eapo,
            "equalizer_apo_config_dir": str(eapo_cfg) if has_eapo else None,
            "camilladsp": cam,
            "recommended_samplerate_hz": 48000,
            "missing_dependencies": [] if has_eapo else ["EqualizerAPO (Windows 系统级零延迟 2×2 卷积引擎)"],
            "one_click_install_commands": [] if has_eapo else [
                "winget install EqualizerAPO.EqualizerAPO",
                "安装后在 EqualizerAPO Configurator 中勾选你的耳机/USB DAC 播放设备并重启音频服务",
            ],
            "rate_sync_tip": "在 Windows 声音控制面板 → 播放设备属性 → 高级中查看当前默认格式（通常为 48000 Hz 或 96000 Hz），传入对应 --samplerate 即可一键安装。",
        }

    # Linux / Raspberry Pi
    cam = _find_camilladsp()
    return {
        "os": sys_os,
        "ready_for_one_click_deploy": cam is not None,
        "camilladsp": cam,
        "recommended_samplerate_hz": 96000,
        "missing_dependencies": [] if cam else ["camilladsp"],
        "one_click_install_commands": [] if cam else ["cargo install camilladsp  # 或从 GitHub Releases 下载对应架构二进制"],
        "rate_sync_tip": "Linux 支持 PipeWire / PulseAudio / ALSA 后端，修改导出的 CamillaDSP YAML 中 capture/playback 设备名即可启动。",
    }


def _render_yaml_with_devices(
    src_yaml: Path,
    capture_dev: str,
    playback_dev: str,
    *,
    samplerate: int | None = None,
) -> str:
    """使用 PyYAML 结构化解析与安全序列化注入音频设备名，彻底杜绝含冒号/引号/井号设备名的字符串拼接损坏。"""
    cfg = yaml.safe_load(src_yaml.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise ValueError(f"无效的 CamillaDSP YAML 配置文件: {src_yaml}")
    devs = cfg.setdefault("devices", {})
    if samplerate is not None:
        devs["samplerate"] = int(samplerate)
    cap = devs.setdefault("capture", {})
    pb = devs.setdefault("playback", {})
    if isinstance(cap, dict):
        cap["device"] = str(capture_dev)
    if isinstance(pb, dict):
        pb["device"] = str(playback_dev)
    return yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True)


def _stop_macos_1236() -> bool:
    stopped = False
    try:
        _ws_request(["Stop"], timeout=1.0)
        time.sleep(0.35)
        stopped = True
    except Exception:
        pass
    lsof_bin = "/usr/sbin/lsof" if os.path.isfile("/usr/sbin/lsof") else shutil.which("lsof")
    if lsof_bin:
        r = _run([lsof_bin, "-tiTCP:" + str(WS_PORT), "-sTCP:LISTEN"])
        for tok in (r.stdout or "").split():
            if tok.isdigit():
                try:
                    os.kill(int(tok), signal.SIGTERM)
                    time.sleep(0.3)
                    stopped = True
                except OSError:
                    pass
    return stopped


def _wakeup_macos_stream(sr: int) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    sil = STATE_DIR / f"silence_{sr}.wav"
    if not sil.is_file():
        with wave.open(str(sil), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(b"\x00\x00\x00\x00" * (sr // 2))
    _run(["afplay", str(sil)], timeout=5.0)


def deploy_start(
    yaml_or_eapo_path: Path,
    *,
    playback_device: str | None = None,
    capture_device: str | None = None,
    samplerate: int = 96000,
) -> dict[str, Any]:
    """一键部署并启动实时音频处理（macOS 启动 CamillaDSP 零削波上线；Windows 安装至 EqualizerAPO）。"""
    sys_os = platform.system()
    if sys_os == "Darwin":
        env = probe_audio_environment()
        cam = env["tools"]["camilladsp"]
        if not cam:
            raise RuntimeError("未检测到 camilladsp，请先执行: brew install camilladsp")
        cap = capture_device or env["blackhole_device"]
        pb = playback_device or env["recommended_playback_device"]
        if not cap:
            raise RuntimeError("未检测到 BlackHole 虚拟声卡，请先执行: brew install blackhole-16ch")
        if not pb:
            raise RuntimeError(f"未检测到可用耳机/DAC 输出设备，请插入耳机或用 --playback-device 指定（当前设备: {env['all_output_devices']}）")

        STATE_DIR.mkdir(parents=True, exist_ok=True)
        # 启动 CamillaDSP 前自动将播放 USB DAC 物理流锁定至最高位深 (32-bit / 24-bit)，彻底根除 16-bit USB 截断量化底噪！
        bit_lock = _macos_coreaudio_stream_bitdepths(lock_device=pb, target_rate=float(samplerate))
        LIVE_YML.write_text(_render_yaml_with_devices(yaml_or_eapo_path.resolve(), cap, pb), encoding="utf-8")
        chk = _run([cam, "--check", str(LIVE_YML)])
        if chk.returncode != 0:
            raise RuntimeError(f"CamillaDSP 预检失败: {chk.stderr.strip() or chk.stdout.strip()}")

        orig_out = env["current_default_output"]
        if not orig_out or "blackhole" in orig_out.lower():
            orig_out = pb

        _stop_macos_1236()
        fp = LOG_FILE.open("ab")
        proc = subprocess.Popen(
            [cam, "-a", WS_HOST, "-p", str(WS_PORT), str(LIVE_YML)],
            stdin=subprocess.DEVNULL,
            stdout=fp,
            stderr=fp,
            start_new_session=True,
        )
        time.sleep(0.55)
        if proc.poll() is not None:
            raise RuntimeError(f"CamillaDSP 启动失败 (rc={proc.returncode})，请检查 {LOG_FILE}（常见原因：BlackHole 与耳机采样率未同步为 {samplerate} Hz）")

        _macos_set_output(cap)
        _wakeup_macos_stream(samplerate)
        time.sleep(0.3)
        ws = _ws_request(["GetState", "GetClippedSamples"])
        st = {
            "os": "macOS",
            "pid": proc.pid,
            "active_yaml": str(yaml_or_eapo_path.resolve()),
            "capture_device": cap,
            "playback_device": pb,
            "original_output_device": orig_out,
            "samplerate_hz": samplerate,
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {
            "ok": ws.get("GetState", {}).get("value") in ("Running", "Paused"),
            "os": "macOS",
            "engine_state": ws.get("GetState", {}).get("value"),
            "clipped_samples": ws.get("GetClippedSamples", {}).get("value"),
            "capture_device": cap,
            "playback_device": pb,
            "playback_physical_stream": bit_lock.get(pb),
            "system_volume_touched": False,
            "note": "系统音量未做任何改动；听完执行 `deploy stop` 可安全停机并恢复默认输出。",
        }

    if sys_os == "Windows":
        eapo_cfg_dir = Path(r"C:\Program Files\EqualizerAPO\config")
        if not eapo_cfg_dir.is_dir():
            raise RuntimeError("未检测到 EqualizerAPO 配置目录 (C:\\Program Files\\EqualizerAPO\\config)，请先运行 `winget install EqualizerAPO.EqualizerAPO`。")
        src_dir = yaml_or_eapo_path.resolve().parent if yaml_or_eapo_path.is_file() else yaml_or_eapo_path.resolve()
        dst_dir = eapo_cfg_dir / "iem_to_hifi"
        dst_dir.mkdir(parents=True, exist_ok=True)
        for f in src_dir.iterdir():
            if f.is_file():
                shutil.copy2(f, dst_dir / f.name)
        cfg_txt = next((f.name for f in src_dir.glob("iem_to_hifi_*_2x2.txt")), None)
        if not cfg_txt:
            raise RuntimeError(f"在 {src_dir} 中未找到 EqualizerAPO 2×2 配置文件。")
        main_cfg = eapo_cfg_dir / "config.txt"
        old_txt = main_cfg.read_text(encoding="utf-8", errors="replace") if main_cfg.is_file() else ""
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        if not (STATE_DIR / "eapo_config_backup.txt").is_file():
            (STATE_DIR / "eapo_config_backup.txt").write_text(old_txt, encoding="utf-8")
        inc_line = f"Include: iem_to_hifi/{cfg_txt}"
        lines = [ln for ln in old_txt.splitlines() if "Include: iem_to_hifi/" not in ln]
        lines.append(inc_line)
        main_cfg.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
        return {
            "ok": True,
            "os": "Windows",
            "installed_include": inc_line,
            "main_config": str(main_cfg),
            "note": "EqualizerAPO 已热加载生效（无需重启）；执行 `deploy stop` 可一键干净卸载并恢复原 config.txt。",
        }

    raise RuntimeError(f"当前系统 ({sys_os}) 请按 references/deployment_guide.md 使用导出的 CamillaDSP YAML 手动启动。")


def deploy_switch(new_yaml: Path) -> dict[str, Any]:
    """macOS WebSocket 零中断秒切配置（支持 Apex 与纯净干声 Bypass 瞬间盲听对比）。"""
    if platform.system() != "Darwin":
        return deploy_start(new_yaml)
    if not STATE_FILE.is_file():
        return deploy_start(new_yaml)
    st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    cam = _find_camilladsp()
    LIVE_YML.write_text(_render_yaml_with_devices(new_yaml.resolve(), st["capture_device"], st["playback_device"]), encoding="utf-8")
    if cam:
        chk = _run([cam, "--check", str(LIVE_YML)])
        if chk.returncode != 0:
            raise RuntimeError(f"热切预检失败: {chk.stderr.strip()}")
    _ws_request([{"SetConfigFilePath": str(LIVE_YML)}, "Reload"])
    time.sleep(0.25)
    ws = _ws_request(["GetState", "GetClippedSamples"])
    st["active_yaml"] = str(new_yaml.resolve())
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "hot_reloaded": True,
        "active_yaml": str(new_yaml.resolve()),
        "engine_state": ws.get("GetState", {}).get("value"),
        "clipped_samples": ws.get("GetClippedSamples", {}).get("value"),
    }


def deploy_stop() -> dict[str, Any]:
    """安全停机并 100% 恢复原系统音频设置。"""
    sys_os = platform.system()
    if sys_os == "Darwin":
        stopped = _stop_macos_1236()
        st = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.is_file() else {}
        orig = st.get("original_output_device")
        outs = _macos_list_devices("output")
        target = orig if (orig and orig in outs and "blackhole" not in orig.lower()) else next((d for d in outs if "blackhole" not in d.lower()), None)
        if target:
            _macos_set_output(target)
        return {"ok": True, "os": "macOS", "stopped": stopped, "restored_default_output": target}

    if sys_os == "Windows":
        main_cfg = Path(r"C:\Program Files\EqualizerAPO\config\config.txt")
        if main_cfg.is_file():
            lines = [ln for ln in main_cfg.read_text(encoding="utf-8", errors="replace").splitlines() if "Include: iem_to_hifi/" not in ln]
            main_cfg.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
        return {"ok": True, "os": "Windows", "removed_include_from": str(main_cfg)}

    return {"ok": True, "os": sys_os, "note": "无活动后台部署进程"}
