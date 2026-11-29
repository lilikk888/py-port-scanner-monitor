# -*- coding: utf-8 -*-
"""
项目名称：多线程端口扫描与节点存活延迟监控仪 (最终精简答辩版)
技术栈：Python 3 + Tkinter + Socket + SSL + Threading + Hashlib + Wave + Winsound
特点：纯 Python 标准库开发，零第三方依赖，拷贝到学校机房电脑直接运行。

核心功能：
1. 操作员登录与注册：支持 SHA-256 密码加密本地存储、显示/隐藏密码
2. 柔和背景音乐：后台自动合成竖琴版《卡农》轻音乐 (bgm_harp.wav)，默认静音，支持一键开关
3. 哨兵端口代理检测：自动识别本机 TUN/透明代理劫持，防止满屏误报
4. 协议级主动探测与 Banner 抓取：支持 SSH、HTTP、HTTPS (TLS 握手) 等真实服务指纹识别
5. 节点存活与双模延迟曲线：支持 TCP 握手测速 (带防代答 Banner 校验) 与 ICMP Ping 测速
"""

import tkinter as tk
from tkinter import ttk, messagebox
import socket
import ssl
import threading
import subprocess
import hashlib
import json
import time
import math
import wave
import struct
import random
import re
import os
from queue import Queue
from collections import deque

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

# ==================== 1. 全局配置与常量 ====================

USERS_FILE = "scanner_users.json"
BGM_FILE = "bgm_harp.wav"

COMMON_PORTS = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    80: "HTTP", 110: "POP3", 135: "RPC", 139: "NetBIOS", 143: "IMAP",
    443: "HTTPS", 445: "SMB", 1433: "MSSQL", 1521: "Oracle",
    2222: "SSH-Alt", 3306: "MySQL", 3389: "RDP", 5432: "PostgreSQL",
    6379: "Redis", 8000: "HTTP-Alt", 8080: "HTTP-Proxy", 8443: "HTTPS-Alt",
    8888: "Panel", 27017: "MongoDB"
}

SENTINEL_PORTS = [59431, 62873, 64917]

COLOR_BG = "#0F172A"
COLOR_PANEL = "#1E293B"
COLOR_INPUT = "#0F172A"
COLOR_TEXT = "#F1F5F9"
COLOR_MUTED = "#94A3B8"
COLOR_GREEN = "#22C55E"
COLOR_YELLOW = "#F59E0B"
COLOR_RED = "#EF4444"
COLOR_BLUE = "#38BDF8"

is_scanning = False
is_monitoring = False
is_music_playing = False
is_closing = False
monitor_session_id = 0
current_monitor_ip = None
current_user = "admin"

scan_results = []
latency_history = deque(maxlen=40)
ping_sent = 0
ping_lost = 0


# ==================== 2. 用户认证模块（SHA-256 加密存储） ====================

def hash_password(password):
    """使用 SHA-256 对密码进行不可逆哈希加密"""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def load_users():
    """加载本地用户数据，默认内置账号 admin / 123456"""
    default_users = {"admin": hash_password("123456")}
    if not os.path.exists(USERS_FILE):
        save_users(default_users)
        return default_users
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and data:
                return data
    except Exception:
        pass
    return default_users


def save_users(users_dict):
    try:
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(users_dict, f, ensure_ascii=False, indent=4)
    except Exception:
        pass


def verify_login(username, password):
    users = load_users()
    return username in users and users[username] == hash_password(password)


def register_user(username, password):
    username = username.strip()
    if not (3 <= len(username) <= 16):
        return False, "用户名长度需在 3 ~ 16 位之间！"
    if len(password) < 4:
        return False, "密码长度至少需要 4 位！"
    users = load_users()
    if username in users:
        return False, "该用户名已存在，请更换其他用户名！"
    users[username] = hash_password(password)
    save_users(users)
    return True, "注册成功！现在可以直接点击登录。"


# ==================== 3. 柔和背景音乐模块（竖琴拨弦合成 + 一键开关） ====================

def pluck_string(freq, duration, sr=22050, volume=0.35):
    """Karplus-Strong 拨弦算法：模拟真实竖琴/木吉他温暖音色"""
    n_samples = int(sr * duration)
    period = max(2, int(sr / freq))
    buf = [random.uniform(-1.0, 1.0) for _ in range(period)]
    out = [0.0] * n_samples
    idx = 0
    for i in range(n_samples):
        val = buf[idx]
        nxt = buf[(idx + 1) % period]
        buf[idx] = 0.996 * 0.5 * (val + nxt)
        out[i] = val * volume
        idx = (idx + 1) % period
    return out


def generate_harp_bgm():
    """自动合成一段舒缓的竖琴版《卡农》分解和弦轻音乐"""
    if os.path.exists(BGM_FILE):
        return
    sr = 22050
    notes_seq = [
        (0.0, 261.63, 2.2), (0.5, 329.63, 1.8), (1.0, 392.00, 1.8), (1.5, 523.25, 2.0),
        (2.0, 196.00, 2.2), (2.5, 246.94, 1.8), (3.0, 293.66, 1.8), (3.5, 392.00, 2.0),
        (4.0, 220.00, 2.2), (4.5, 261.63, 1.8), (5.0, 329.63, 1.8), (5.5, 440.00, 2.0),
        (6.0, 164.81, 2.2), (6.5, 246.94, 1.8), (7.0, 329.63, 1.8), (7.5, 392.00, 2.0),
        (8.0, 174.61, 2.2), (8.5, 220.00, 1.8), (9.0, 261.63, 1.8), (9.5, 349.23, 2.0),
        (10.0, 130.81, 2.2), (10.5, 196.00, 1.8), (11.0, 261.63, 1.8), (11.5, 329.63, 2.0),
        (12.0, 174.61, 2.2), (12.5, 220.00, 1.8), (13.0, 261.63, 1.8), (13.5, 349.23, 2.0),
        (14.0, 196.00, 2.2), (14.5, 246.94, 1.8), (15.0, 293.66, 1.8), (15.5, 392.00, 2.2),
    ]
    beat_sec = 0.55
    mix = [0.0] * int(sr * (16 * beat_sec + 1.2))
    random.seed(42)
    for beat, freq, dur in notes_seq:
        start_idx = int(beat * beat_sec * sr)
        for i, v in enumerate(pluck_string(freq, dur, sr)):
            if start_idx + i < len(mix):
                mix[start_idx + i] += v

    fade_len = int(sr * 0.4)
    for i in range(fade_len):
        mix[-(i + 1)] *= (i / fade_len)

    try:
        with wave.open(BGM_FILE, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            frames = bytearray()
            for v in mix:
                frames.extend(struct.pack("<h", max(-32767, min(32767, int(v * 24000)))))
            wf.writeframes(frames)
    except Exception:
        pass


def start_music():
    global is_music_playing
    if not HAS_WINSOUND:
        return
    generate_harp_bgm()
    if os.path.exists(BGM_FILE):
        winsound.PlaySound(BGM_FILE, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
        is_music_playing = True
        btn_music.config(text="🔊 音乐：开", bg="#059669")


def stop_music():
    global is_music_playing
    if HAS_WINSOUND:
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
    is_music_playing = False
    if "btn_music" in globals() and not is_closing:
        try:
            btn_music.config(text="🔇 音乐：关", bg="#475569")
        except tk.TclError:
            pass


def toggle_music():
    if is_music_playing:
        stop_music()
    else:
        if not HAS_WINSOUND:
            messagebox.showinfo("提示", "背景音乐播放仅在 Windows 系统下可用。")
            return
        start_music()


# ==================== 4. 网络探测核心（哨兵检测 + 协议级 Banner 抓取） ====================

def clean_host_input(raw_text):
    s = re.sub(r"^https?://", "", raw_text.strip(), flags=re.IGNORECASE)
    return s.split("/")[0].split(":")[0]


def resolve_host(host_str):
    try:
        return socket.gethostbyname(host_str)
    except socket.gaierror:
        return None


def clean_ascii(raw_bytes):
    text = raw_bytes.decode("utf-8", errors="ignore").strip()
    return re.sub(r"[^\x20-\x7E]", "", text.splitlines()[0])[:52] if text else ""


def check_sentinel_proxy(ip, timeout):
    """哨兵端口检测：3 个冷门高位端口全连上说明存在透明代理/TUN 劫持"""
    open_cnt = 0
    for sp in SENTINEL_PORTS:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(min(timeout, 1.0))
        try:
            if sock.connect_ex((ip, sp)) == 0:
                open_cnt += 1
        except Exception:
            pass
        finally:
            sock.close()
    return open_cnt == len(SENTINEL_PORTS)


def grab_banner(ip, host_raw, port, timeout, is_proxy=False):
    """协议级主动探测与真实 Banner 抓取"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    t0 = time.perf_counter()
    try:
        if sock.connect_ex((ip, port)) != 0:
            return False, "", 0.0
        connect_ms = (time.perf_counter() - t0) * 1000
        sock.settimeout(timeout)
        banner = ""

        if port in (443, 8443):
            try:
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                with ctx.wrap_socket(sock, server_hostname=host_raw) as ssock:
                    tls_ver = ssock.version() or "TLS"
                    cipher = ssock.cipher()[0] if ssock.cipher() else ""
                    real_ms = (time.perf_counter() - t0) * 1000
                    return True, f"{tls_ver} ({cipher[:26]})", (real_ms if is_proxy else connect_ms)
            except Exception:
                return True, "", connect_ms

        elif port in (22, 2222):
            try:
                sock.sendall(b"SSH-2.0-PyScanner_1.0\r\n")
                banner = clean_ascii(sock.recv(256))
            except Exception:
                pass

        elif port in (80, 8000, 8080, 8888):
            try:
                sock.sendall(f"HEAD / HTTP/1.1\r\nHost: {host_raw}\r\nConnection: close\r\n\r\n".encode())
                banner = clean_ascii(sock.recv(512))
            except Exception:
                pass

        else:
            try:
                sock.settimeout(min(timeout, 1.2))
                banner = clean_ascii(sock.recv(256))
            except socket.timeout:
                try:
                    sock.settimeout(timeout)
                    sock.sendall(f"HEAD / HTTP/1.0\r\nHost: {host_raw}\r\n\r\n".encode())
                    banner = clean_ascii(sock.recv(256))
                except Exception:
                    pass
            except Exception:
                pass

        real_ms = (time.perf_counter() - t0) * 1000
        return True, banner, (real_ms if (is_proxy and banner) else connect_ms)
    except Exception:
        return False, "", 0.0
    finally:
        try:
            sock.close()
        except Exception:
            pass


def probe_icmp_ping(host, timeout):
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        cmd = ["ping", "-n", "1", "-w", str(int(timeout * 1000)), host] if os.name == "nt" else ["ping", "-c", "1", "-W", str(max(1, int(timeout))), host]
        out = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags).stdout
        match = re.search(r"(?:时间|time)[=<]\s*(\d+(?:\.\d+)?)\s*ms", out, re.IGNORECASE)
        if match:
            return float(match.group(1))
        return 0.5 if ("时间<1ms" in out or "time<1ms" in out.lower()) else None
    except Exception:
        return None


def probe_tcp_ping(ip, host_raw, port, timeout, require_banner=False):
    """TCP 测速：检测到 TUN 代理时启用 Banner 校验，防止本机 0.5ms 假代答"""
    if require_banner:
        is_open, banner, rtt_ms = grab_banner(ip, host_raw, port, timeout, is_proxy=True)
        return rtt_ms if (is_open and banner) else None

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    t0 = time.perf_counter()
    try:
        return (time.perf_counter() - t0) * 1000 if sock.connect_ex((ip, port)) == 0 else None
    except Exception:
        return None
    finally:
        sock.close()


# ==================== 5. 扫描调度与实时监控曲线 ====================

def safe_after(delay, callback):
    if not is_closing:
        try:
            root.after(delay, callback)
        except tk.TclError:
            pass


def get_timeout_sec():
    try:
        return float(combo_timeout.get().replace("秒", "").strip())
    except ValueError:
        return 3.0


def on_mode_changed(event=None):
    st = tk.NORMAL if "自定义" in combo_mode.get() else tk.DISABLED
    entry_p_start.config(state=st)
    entry_p_end.config(state=st)


def reset_monitor_panel(new_host_tip=None):
    """切换新主机时自动停止旧监控并清空曲线，防串台"""
    global is_monitoring, monitor_session_id, current_monitor_ip, ping_sent, ping_lost
    is_monitoring = False
    monitor_session_id += 1
    current_monitor_ip = None
    latency_history.clear()
    ping_sent = ping_lost = 0
    btn_ping.config(text="📈 启动存活监控", bg="#059669")
    lbl_alive.config(text="● 未监控", fg=COLOR_MUTED)
    lbl_chart_title.config(text=f"节点存活与实时延迟曲线（已切换至 {new_host_tip}）" if new_host_tip else "节点存活与实时延迟曲线")
    lbl_ping_stats.config(text="已重置旧监控，点击“启动存活监控”开始测速" if new_host_tip else "提示：点击左侧扫出的任意端口，可自动填入右侧 TCP 监控端口")
    draw_latency_chart()


def start_port_scan():
    global is_scanning, scan_results
    if is_scanning:
        return

    host = clean_host_input(entry_host.get())
    if not host:
        messagebox.showwarning("提示", "请输入目标 IP 或域名！")
        return

    ip = resolve_host(host)
    if not ip:
        messagebox.showerror("解析失败", f"无法解析主机：{host}")
        return

    if (is_monitoring or len(latency_history) > 0) and current_monitor_ip != ip:
        reset_monitor_panel(new_host_tip=ip)

    timeout = get_timeout_sec()
    if "常用" in combo_mode.get():
        ports_to_scan = sorted(COMMON_PORTS.keys())
    else:
        try:
            p1, p2 = int(entry_p_start.get().strip()), int(entry_p_end.get().strip())
            if not (1 <= p1 <= p2 <= 65535):
                raise ValueError
            ports_to_scan = list(range(p1, p2 + 1))
        except ValueError:
            messagebox.showwarning("提示", "端口范围必须是 1 ~ 65535 的整数，且起始 <= 结束！")
            return

    for row in tree.get_children():
        tree.delete(row)
    scan_results = []
    is_scanning = True
    btn_scan.config(text="⏹ 停止扫描", bg=COLOR_RED, command=stop_port_scan)
    lbl_proxy_warn.config(text="哨兵检测中...", fg=COLOR_MUTED)
    lbl_scan_status.config(text=f"正在扫描 {ip}（共 {len(ports_to_scan)} 个端口，超时 {timeout}s）...")
    progress["maximum"] = len(ports_to_scan)
    progress["value"] = 0

    threading.Thread(target=scan_manager_thread, args=(ip, host, ports_to_scan, timeout, var_strict.get()), daemon=True).start()


def stop_port_scan():
    global is_scanning
    is_scanning = False
    lbl_scan_status.config(text="正在中止扫描...")


def scan_manager_thread(ip, host_raw, ports, timeout, strict_filter):
    global is_scanning
    proxy_detected = check_sentinel_proxy(ip, timeout)
    if proxy_detected:
        tip = "⚠ 检测到代理/TUN 劫持！已启用主动协议探测 + Banner 过滤" if strict_filter else "⚠ 检测到代理/TUN 劫持（已关闭严格过滤）"
        safe_after(0, lambda: lbl_proxy_warn.config(text=tip, fg=COLOR_YELLOW))
    else:
        safe_after(0, lambda: lbl_proxy_warn.config(text="✔ 哨兵检测正常（无透明代理劫持）", fg=COLOR_GREEN))

    port_queue = Queue()
    for p in ports:
        port_queue.put(p)
    lock, completed = threading.Lock(), [0]

    def worker():
        while is_scanning and not is_closing and not port_queue.empty():
            try:
                port = port_queue.get_nowait()
            except Exception:
                break
            is_open, banner, rtt_ms = grab_banner(ip, host_raw, port, timeout, proxy_detected)
            if is_open and not (proxy_detected and strict_filter and not banner):
                rec = (port, COMMON_PORTS.get(port, "未知服务"), f"{rtt_ms:.1f} ms", banner or "（无主动回显 / 仅 TCP 握手）")
                tag = "verified_tag" if banner else "open_tag"
                with lock:
                    scan_results.append(rec)
                safe_after(0, lambda r=rec, t=tag: tree.insert("", tk.END, values=r, tags=(t,)))
            with lock:
                completed[0] += 1
                done = completed[0]
            safe_after(0, lambda v=done: progress.config(value=v))
            port_queue.task_done()

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(15, len(ports)))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    was_stopped = not is_scanning

    def finish_ui():
        global is_scanning
        is_scanning = False
        btn_scan.config(text="🔍 开始扫描", bg="#2563EB", command=start_port_scan)
        if scan_results:
            open_ports = [str(r[0]) for r in scan_results]
            if entry_mon_port.get().strip() not in open_ports:
                entry_mon_port.delete(0, tk.END)
                entry_mon_port.insert(0, open_ports[0])
        msg = f"扫描已手动中止：{ip} 已发现 {len(scan_results)} 个开放端口" if was_stopped else f"扫描完成：{ip} 共确认 {len(scan_results)} 个开放端口（已同步右侧监控端口）"
        lbl_scan_status.config(text=msg)

    safe_after(0, finish_ui)


def on_table_click(event):
    sel = tree.selection()
    if sel:
        vals = tree.item(sel[0], "values")
        if vals:
            entry_mon_port.delete(0, tk.END)
            entry_mon_port.insert(0, str(vals[0]))


def toggle_monitor():
    global is_monitoring, monitor_session_id, current_monitor_ip, ping_sent, ping_lost
    if is_monitoring:
        is_monitoring = False
        monitor_session_id += 1
        btn_ping.config(text="📈 启动存活监控", bg="#059669")
        lbl_alive.config(text="● 已暂停监控", fg=COLOR_MUTED)
        return

    host = clean_host_input(entry_host.get())
    if not host:
        messagebox.showwarning("提示", "请先输入目标 IP 或域名！")
        return
    ip = resolve_host(host)
    if not ip:
        messagebox.showerror("解析失败", f"无法解析主机：{host}")
        return

    mon_mode = combo_mon_mode.get()
    tcp_port = 80
    if "TCP" in mon_mode:
        try:
            tcp_port = int(entry_mon_port.get().strip())
            if not (1 <= tcp_port <= 65535):
                raise ValueError
        except ValueError:
            messagebox.showwarning("提示", "TCP 监控端口必须是 1~65535 的整数！")
            return

    timeout = get_timeout_sec()
    latency_history.clear()
    ping_sent = ping_lost = 0
    is_monitoring = True
    current_monitor_ip = ip
    monitor_session_id += 1
    my_sid = monitor_session_id

    lbl_chart_title.config(text=f"实时延迟曲线 — {ip}:{tcp_port} (TCP)" if "TCP" in mon_mode else f"实时延迟曲线 — {ip} (ICMP)")
    btn_ping.config(text="⏹ 停止监控", bg=COLOR_RED)
    threading.Thread(target=monitor_worker, args=(my_sid, ip, host, mon_mode, tcp_port, timeout, var_strict.get()), daemon=True).start()


def monitor_worker(sid, ip, host_raw, mon_mode, tcp_port, timeout, strict_filter):
    global ping_sent, ping_lost
    require_banner = False
    if "TCP" in mon_mode and strict_filter:
        proxy_detected = check_sentinel_proxy(ip, timeout)
        if not is_monitoring or is_closing or sid != monitor_session_id:
            return
        if proxy_detected:
            require_banner = True
            safe_after(0, lambda: lbl_chart_title.config(text=f"实时延迟曲线 — {ip}:{tcp_port} (TCP+Banner防代答)"))

    while is_monitoring and not is_closing and sid == monitor_session_id:
        ms = probe_tcp_ping(ip, host_raw, tcp_port, timeout, require_banner) if "TCP" in mon_mode else probe_icmp_ping(ip, timeout)
        if not is_monitoring or is_closing or sid != monitor_session_id:
            break
        ping_sent += 1
        if ms is None:
            ping_lost += 1
        latency_history.append(ms)
        safe_after(0, draw_latency_chart)
        time.sleep(1.0)


def draw_latency_chart(event=None):
    canvas.delete("all")
    w = max(420, canvas.winfo_width()) if canvas.winfo_width() < 100 else canvas.winfo_width()
    h = max(340, canvas.winfo_height()) if canvas.winfo_height() < 100 else canvas.winfo_height()
    pad_l, pad_r, pad_t, pad_b = 48, 18, 20, 26
    chart_w, chart_h = w - pad_l - pad_r, h - pad_t - pad_b

    valid_vals = [v for v in latency_history if v is not None]
    y_max = max(20.0, math.ceil((max(valid_vals) if valid_vals else 50.0) / 10.0) * 10.0 + 10.0)

    for i in range(5):
        ratio = i / 4.0
        y = pad_t + chart_h * (1 - ratio)
        canvas.create_line(pad_l, y, w - pad_r, y, fill="#334155", dash=(2, 3))
        canvas.create_text(pad_l - 6, y, text=f"{int(y_max * ratio)}ms", fill=COLOR_MUTED, font=("Consolas", 8), anchor="e")

    if latency_history:
        step_x = chart_w / max(1, latency_history.maxlen - 1)
        prev_pt = None
        for idx, val in enumerate(latency_history):
            x = pad_l + idx * step_x
            if val is None:
                canvas.create_line(x, pad_t, x, pad_t + chart_h, fill=COLOR_RED, dash=(2, 2))
                prev_pt = None
            else:
                y = pad_t + chart_h * (1 - min(val, y_max) / y_max)
                dot_col = COLOR_GREEN if val < 60 else (COLOR_YELLOW if val < 180 else COLOR_RED)
                if prev_pt:
                    canvas.create_line(prev_pt[0], prev_pt[1], x, y, fill=COLOR_BLUE, width=2)
                canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=dot_col, outline="")
                prev_pt = (x, y)

        latest = latency_history[-1]
        lbl_alive.config(text=f"● 节点在线 ({latest:.1f} ms)" if latest is not None else "● 节点超时 / 不可达", fg=COLOR_GREEN if latest is not None else COLOR_RED)
        loss_rate = (ping_lost / ping_sent * 100) if ping_sent > 0 else 0.0
        if valid_vals:
            lbl_ping_stats.config(text=f"平均：{sum(valid_vals)/len(valid_vals):.1f} ms  |  最小：{min(valid_vals):.1f} ms  |  峰值：{max(valid_vals):.1f} ms  |  丢包率：{loss_rate:.1f}%")
        else:
            lbl_ping_stats.config(text=f"暂无有效响应（请确认端口已开放或调大超时） | 丢包率：{loss_rate:.1f}%")


def on_closing():
    global is_closing, is_scanning, is_monitoring, monitor_session_id
    is_closing = True
    is_scanning = is_monitoring = False
    monitor_session_id += 1
    stop_music()
    root.destroy()


# ==================== 6. 登录界面与主界面搭建 ====================

def show_login_window():
    login_win = tk.Toplevel(root)
    login_win.title("系统登录 — 端口扫描与节点监控仪")
    login_win.configure(bg=COLOR_BG)
    login_win.resizable(False, False)

    card = tk.Frame(login_win, bg=COLOR_PANEL, padx=32, pady=24, highlightbackground="#334155", highlightthickness=1)
    card.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

    tk.Label(card, text="🛡 网络节点诊断与监控系统", font=("微软雅黑", 14, "bold"), bg=COLOR_PANEL, fg=COLOR_BLUE).pack(pady=(0, 6))
    tk.Label(card, text="请先验证操作员身份（仅限扫描授权主机）", font=("微软雅黑", 9), bg=COLOR_PANEL, fg=COLOR_MUTED).pack(pady=(0, 18))

    form = tk.Frame(card, bg=COLOR_PANEL)
    form.pack()

    tk.Label(form, text="账  号：", font=("微软雅黑", 10), bg=COLOR_PANEL, fg=COLOR_TEXT).grid(row=0, column=0, sticky="e", pady=7)
    ent_user = tk.Entry(form, font=("Consolas", 10), width=22, bg=COLOR_INPUT, fg="white", insertbackground="white")
    ent_user.insert(0, "admin")
    ent_user.grid(row=0, column=1, padx=(6, 0), pady=7, ipady=2)

    tk.Label(form, text="密  码：", font=("微软雅黑", 10), bg=COLOR_PANEL, fg=COLOR_TEXT).grid(row=1, column=0, sticky="e", pady=7)
    ent_pwd = tk.Entry(form, font=("Consolas", 10), width=22, show="*", bg=COLOR_INPUT, fg="white", insertbackground="white")
    ent_pwd.insert(0, "123456")
    ent_pwd.grid(row=1, column=1, padx=(6, 0), pady=7, ipady=2)

    var_show = tk.BooleanVar(value=False)
    tk.Checkbutton(
        form, text="显示密码", variable=var_show, command=lambda: ent_pwd.config(show="" if var_show.get() else "*"),
        font=("微软雅黑", 9), bg=COLOR_PANEL, fg=COLOR_MUTED, selectcolor=COLOR_INPUT, activebackground=COLOR_PANEL
    ).grid(row=2, column=1, sticky="w", padx=(4, 0), pady=(2, 4))

    def do_login(event=None):
        global current_user
        u, p = ent_user.get().strip(), ent_pwd.get().strip()
        if verify_login(u, p):
            current_user = u
            root.title(f"多线程端口扫描与节点存活延迟监控仪 (Pro)  |  当前操作员：{current_user}")
            login_win.destroy()
            root.deiconify()
            draw_latency_chart()
        else:
            messagebox.showerror("登录失败", "账号或密码错误！", parent=login_win)

    def do_register():
        ok, msg = register_user(ent_user.get().strip(), ent_pwd.get().strip())
        (messagebox.showinfo if ok else messagebox.showwarning)("提示", msg, parent=login_win)

    btn_box = tk.Frame(card, bg=COLOR_PANEL)
    btn_box.pack(pady=(18, 4))
    tk.Button(btn_box, text="登  录", font=("微软雅黑", 10, "bold"), bg="#2563EB", fg="white", width=12, pady=5, command=do_login).pack(side=tk.LEFT, padx=10)
    tk.Button(btn_box, text="注  册", font=("微软雅黑", 10), bg="#475569", fg="white", width=12, pady=5, command=do_register).pack(side=tk.LEFT, padx=10)

    login_win.update_idletasks()
    win_w, win_h = max(440, login_win.winfo_reqwidth() + 10), max(320, login_win.winfo_reqheight() + 10)
    sx, sy = (login_win.winfo_screenwidth() - win_w) // 2, (login_win.winfo_screenheight() - win_h) // 2
    login_win.geometry(f"{win_w}x{win_h}+{sx}+{sy}")

    login_win.bind("<Return>", do_login)
    login_win.protocol("WM_DELETE_WINDOW", on_closing)
    ent_pwd.focus_set()


def build_main_ui():
    global root, entry_host, combo_mode, entry_p_start, entry_p_end, combo_timeout
    global var_strict, btn_scan, lbl_proxy_warn, btn_music, btn_ping, entry_mon_port
    global combo_mon_mode, tree, lbl_chart_title, lbl_alive, canvas, lbl_ping_stats
    global lbl_scan_status, progress

    root = tk.Tk()
    root.title("多线程端口扫描与节点存活延迟监控仪 (Pro)")
    root.geometry("1100x630")
    root.minsize(1000, 560)
    root.configure(bg=COLOR_BG)
    root.withdraw()

    FONT_TITLE, FONT_UI = ("微软雅黑", 11, "bold"), ("微软雅黑", 9)

    # 顶部第一行：扫描配置与音乐开关
    frame_top1 = tk.Frame(root, bg=COLOR_PANEL, padx=12, pady=8)
    frame_top1.pack(fill=tk.X, padx=12, pady=(10, 4))

    tk.Label(frame_top1, text="目标主机：", font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_TEXT).pack(side=tk.LEFT)
    entry_host = tk.Entry(frame_top1, font=("Consolas", 10), width=18, bg=COLOR_INPUT, fg=COLOR_BLUE, insertbackground="white")
    entry_host.insert(0, "127.0.0.1")
    entry_host.pack(side=tk.LEFT, padx=(2, 8))

    tk.Label(frame_top1, text="扫描模式：", font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_TEXT).pack(side=tk.LEFT)
    combo_mode = ttk.Combobox(frame_top1, values=["常用端口 (24个)", "自定义端口范围"], font=FONT_UI, width=14, state="readonly")
    combo_mode.current(0)
    combo_mode.bind("<<ComboboxSelected>>", on_mode_changed)
    combo_mode.pack(side=tk.LEFT, padx=(2, 6))

    entry_p_start = tk.Entry(frame_top1, font=("Consolas", 9), width=6, bg=COLOR_INPUT, fg="white", insertbackground="white", disabledbackground="#1E293B", disabledforeground="#64748B")
    entry_p_start.insert(0, "1")
    entry_p_start.config(state=tk.DISABLED)
    entry_p_start.pack(side=tk.LEFT)
    tk.Label(frame_top1, text="-", bg=COLOR_PANEL, fg=COLOR_MUTED).pack(side=tk.LEFT, padx=3)
    entry_p_end = tk.Entry(frame_top1, font=("Consolas", 9), width=6, bg=COLOR_INPUT, fg="white", insertbackground="white", disabledbackground="#1E293B", disabledforeground="#64748B")
    entry_p_end.insert(0, "1024")
    entry_p_end.config(state=tk.DISABLED)
    entry_p_end.pack(side=tk.LEFT, padx=(0, 8))

    tk.Label(frame_top1, text="超时：", font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_TEXT).pack(side=tk.LEFT)
    combo_timeout = ttk.Combobox(frame_top1, values=["1.5秒", "3.0秒", "5.0秒"], font=FONT_UI, width=6, state="readonly")
    combo_timeout.current(1)
    combo_timeout.pack(side=tk.LEFT, padx=(2, 8))

    var_strict = tk.BooleanVar(value=True)
    tk.Checkbutton(frame_top1, text="代理防误报", variable=var_strict, font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_TEXT, selectcolor=COLOR_INPUT, activebackground=COLOR_PANEL).pack(side=tk.LEFT, padx=(0, 8))

    btn_scan = tk.Button(frame_top1, text="🔍 开始扫描", font=FONT_UI, bg="#2563EB", fg="white", width=10, command=start_port_scan)
    btn_scan.pack(side=tk.LEFT, padx=3)

    btn_music = tk.Button(frame_top1, text="🔇 音乐：关", font=FONT_UI, bg="#475569", fg="white", width=11, command=toggle_music)
    btn_music.pack(side=tk.RIGHT)

    # 顶部第二行：哨兵状态 + 延迟监控控制
    frame_top2 = tk.Frame(root, bg=COLOR_PANEL, padx=12, pady=6)
    frame_top2.pack(fill=tk.X, padx=12, pady=(0, 6))

    lbl_proxy_warn = tk.Label(frame_top2, text="哨兵代理检测：待运行（仅限扫描自己授权的服务器）", font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_MUTED)
    lbl_proxy_warn.pack(side=tk.LEFT)

    btn_ping = tk.Button(frame_top2, text="📈 启动存活监控", font=FONT_UI, bg="#059669", fg="white", width=13, command=toggle_monitor)
    btn_ping.pack(side=tk.RIGHT, padx=(6, 0))

    entry_mon_port = tk.Entry(frame_top2, font=("Consolas", 9), width=6, bg=COLOR_INPUT, fg="white", insertbackground="white", disabledbackground="#1E293B", disabledforeground="#64748B")
    entry_mon_port.insert(0, "22")
    entry_mon_port.pack(side=tk.RIGHT, padx=(2, 4))
    tk.Label(frame_top2, text="TCP端口：", font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_MUTED).pack(side=tk.RIGHT)

    combo_mon_mode = ttk.Combobox(frame_top2, values=["TCP 握手测速 (推荐)", "ICMP Ping 测速"], font=FONT_UI, width=17, state="readonly")
    combo_mon_mode.current(0)
    combo_mon_mode.bind("<<ComboboxSelected>>", lambda e: entry_mon_port.config(state=tk.NORMAL if "TCP" in combo_mon_mode.get() else tk.DISABLED))
    combo_mon_mode.pack(side=tk.RIGHT, padx=(2, 8))
    tk.Label(frame_top2, text="监控方式：", font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_TEXT).pack(side=tk.RIGHT)

    # 主体左右分栏
    frame_main = tk.Frame(root, bg=COLOR_BG)
    frame_main.pack(fill=tk.BOTH, expand=True, padx=12, pady=2)

    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", background=COLOR_INPUT, foreground=COLOR_TEXT, fieldbackground=COLOR_INPUT, rowheight=26, font=FONT_UI)
    style.configure("Treeview.Heading", background="#334155", foreground="white", font=("微软雅黑", 9, "bold"))
    style.configure("Blue.Horizontal.TProgressbar", troughcolor="#0F172A", background="#38BDF8", bordercolor="#334155", lightcolor="#38BDF8", darkcolor="#38BDF8")

    # 左侧：开放端口表格
    frame_left = tk.Frame(frame_main, bg=COLOR_PANEL, padx=10, pady=10)
    frame_left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
    tk.Label(frame_left, text="开放端口与真实 Banner 指纹识别", font=FONT_TITLE, bg=COLOR_PANEL, fg=COLOR_BLUE).pack(anchor="w", pady=(0, 6))

    tree = ttk.Treeview(frame_left, columns=("port", "svc", "rtt", "banner"), show="headings")
    for col, txt, w, min_w, st, anc in [
        ("port", "端口", 58, 52, False, "center"),
        ("svc", "推测服务", 90, 82, False, "center"),
        ("rtt", "响应耗时", 78, 72, False, "center"),
        ("banner", "握手 Banner / TLS 指纹", 280, 180, True, "w")
    ]:
        tree.heading(col, text=txt)
        tree.column(col, width=w, minwidth=min_w, stretch=st, anchor=anc)
    tree.tag_configure("verified_tag", foreground=COLOR_GREEN)
    tree.tag_configure("open_tag", foreground=COLOR_YELLOW)
    tree.bind("<<TreeviewSelect>>", on_table_click)

    sb = ttk.Scrollbar(frame_left, orient=tk.VERTICAL, command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    sb.pack(side=tk.RIGHT, fill=tk.Y)

    # 右侧：节点存活与延迟曲线
    frame_right = tk.Frame(frame_main, bg=COLOR_PANEL, padx=10, pady=10)
    frame_right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(6, 0))

    header_r = tk.Frame(frame_right, bg=COLOR_PANEL)
    header_r.pack(fill=tk.X, pady=(0, 6))
    lbl_chart_title = tk.Label(header_r, text="节点存活与实时延迟曲线", font=FONT_TITLE, bg=COLOR_PANEL, fg=COLOR_GREEN)
    lbl_chart_title.pack(side=tk.LEFT)
    lbl_alive = tk.Label(header_r, text="● 未监控", font=FONT_TITLE, bg=COLOR_PANEL, fg=COLOR_MUTED)
    lbl_alive.pack(side=tk.RIGHT)

    canvas = tk.Canvas(frame_right, width=420, height=340, bg=COLOR_INPUT, highlightthickness=1, highlightbackground="#334155")
    canvas.pack(fill=tk.BOTH, expand=True)
    canvas.bind("<Configure>", draw_latency_chart)

    lbl_ping_stats = tk.Label(frame_right, text="提示：点击左侧扫出的任意端口，可自动填入右侧 TCP 监控端口", font=("微软雅黑", 8), bg=COLOR_PANEL, fg=COLOR_MUTED, pady=8)
    lbl_ping_stats.pack(anchor="w")

    # 底部扫描进度栏
    frame_bottom = tk.Frame(root, bg=COLOR_PANEL, padx=14, pady=8)
    frame_bottom.pack(fill=tk.X, padx=12, pady=(4, 10))
    lbl_scan_status = tk.Label(frame_bottom, text="就绪：绿色=已抓到真实Banner/TLS确认服务，黄色=仅TCP握手成功", font=FONT_UI, bg=COLOR_PANEL, fg=COLOR_MUTED)
    lbl_scan_status.pack(side=tk.LEFT)
    progress = ttk.Progressbar(frame_bottom, length=240, mode="determinate", style="Blue.Horizontal.TProgressbar")
    progress.pack(side=tk.RIGHT)
    tk.Label(frame_bottom, text="扫描进度：", font=("微软雅黑", 8), bg=COLOR_PANEL, fg=COLOR_MUTED).pack(side=tk.RIGHT, padx=(0, 4))

    root.protocol("WM_DELETE_WINDOW", on_closing)


if __name__ == "__main__":
    threading.Thread(target=generate_harp_bgm, daemon=True).start()
    build_main_ui()
    show_login_window()
    root.mainloop()
