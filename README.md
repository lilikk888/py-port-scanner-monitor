# 多线程端口扫描与节点存活延迟监控仪 (Pro)

一个基于 Python 纯标准库开发、零第三方依赖的轻量级网络节点探测与实时延迟监控工具。专为多平台便携运维、网络故障诊断及课程答辩设计。

## 🌟 核心功能亮点

- **零依赖 & 开箱即用**：完全基于 Python 3 标准库（Tkinter, Socket, SSL, Threading, Hashlib, Wave, Winsound），拷贝即运行。
- **操作员登录与注册系统**：支持本地多用户注册、SHA-256 密码哈希加密存储、显示/隐藏密码。
- **哨兵端口代理检测**：自动试探冷门高位端口识别透明代理/TUN 劫持，防止传统扫描器在代理环境下满屏误报。
- **协议级主动 Banner 抓取**：支持 SSH、HTTP、HTTPS (TLS 1.3 握手) 深度交互探测，识别真实服务版本。
- **节点存活与双模延迟监控**：支持 TCP 握手测速（带 Banner 防代答校验）与 ICMP Ping 测速，实时绘制延迟折线图。
- **物理建模竖琴背景音乐**：内置 Karplus-Strong 拨弦算法合成竖琴版《卡农》，默认静音，支持一键开关。

## 📸 运行效果展示

### 1. 登录与注册界面
<img width="1152" height="864" alt="f3c5c189-c87d-4a3b-98ab-76efec553067" src="https://github.com/user-attachments/assets/6fb1bffe-0b65-4ddc-8245-6962a42c0f87" />


### 2. 多线程扫描与实时监控看板
<img width="1344" height="756" alt="231c7072-6106-467b-9ca2-edcfc223e259" src="https://github.com/user-attachments/assets/99cbacc4-3cb8-4761-acb0-3848219024c9" />



## 🚀 运行环境与启动

支持 Python 3.5 到 Python 3.13+ 全版本运行（Windows 环境支持完整音频体验）。

```bash
git clone [https://github.com/lilikk888/py-port-scanner-monitor.git](https://github.com/lilikk888/py-port-scanner-monitor.git)
cd py-port-scanner-monitor
python port_scanner.py
```

## ⚙️ 项目架构说明

```text
├── port_scanner.py         # 核心源码 (831 行，Python 3.5+ 全版本兼容，单文件)
├── README.md               # 项目说明文档
└── LICENSE                 # MIT 开源许可证
```

## ⚖️ 免责声明

本工具仅用于授权网络环境下的学习、研究、故障诊断及运维监测。请勿用于未经授权的网络扫描，使用者因违规使用产生的任何后果由使用者自行承担。

## 📄 开源协议

本项目基于 **MIT License** 开源。
