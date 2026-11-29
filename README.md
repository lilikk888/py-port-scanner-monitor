# 多线程端口扫描与节点存活延迟监控仪 (Pro)

一个基于 Python 纯标准库开发、零第三方依赖的轻量级网络节点探测与实时延迟监控工具。专为多平台便携运维、网络故障诊断及课程答辩设计。

---

## 🌟 核心功能亮点

- **零依赖 & 开箱即用**：完全基于 Python 3 标准库（Tkinter, Socket, SSL, Threading, Hashlib, Wave, Winsound），拷贝即运行。
- **操作员登录与注册系统**：支持本地多用户注册、SHA-256 密码哈希加密存储、显示/隐藏密码。
- **哨兵端口代理检测**：自动试探冷门高位端口识别透明代理/TUN 劫持，防止传统扫描器在代理环境下满屏误报。
- **协议级主动 Banner 抓取**：支持 SSH、HTTP、HTTPS (TLS 1.3 握手) 深度交互探测，识别真实服务版本，区分真假开放端口。
- **节点存活与双模延迟监控**：支持 TCP 握手测速（带 Banner 防代答校验）与 ICMP Ping 测速，实时绘制平滑滚动延迟折线图。
- **防串台多线程会话管理**：切换目标主机时自动重置旧监控线程与图表，杜绝数据残留。
- **物理建模竖琴背景音乐**：内置 Karplus-Strong 拨弦物理建模算法合成竖琴版《卡农》，默认静音，支持一键开关。

---

## 📸 运行效果展示

### 1. 登录与注册界面
![登录界面](assets/login_screen.jpg)

### 2. 多线程扫描与实时监控看板
![监控看板](assets/monitor_screen.jpg)

---

## 🚀 运行环境与启动

支持 Python 3.5 到 Python 3.13+ 全版本跨平台运行（Windows 环境支持完整音频体验）。

```bash
# 克隆或下载本仓库
git clone [https://github.com/你的用户名/py-port-scanner-monitor.git](https://github.com/你的用户名/py-port-scanner-monitor.git)
cd py-port-scanner-monitor

# 启动软件
python port_scanner.py
