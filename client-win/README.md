# 音乐工坊 Windows 客户端（client-win）

一句话 → 原创纯音乐：这个 exe 是**窗口壳**，真正干活的是 B 机（生成服务器）。
客户端通过局域网调用 B 机的 `musagent/web_api.py`（FastAPI，:8000），
页面就是服务器自带的前端，壳只负责：记地址、测活、开窗口。

## 给 Windows 用户（队友/演示）

1. 拿到 `音乐工坊-MusAgent客户端-vX.X.X.exe`（portable 版，免安装，双击即用）
2. 先让 B 机开服务（见下节），同一局域网
3. 双击 exe → 首次出现连接页 → 填 B 机局域网地址（如 `192.168.1.5`，端口默认 8000）→ 连接
4. 地址会记住，下次双击直接进工坊；换网络了按 `Alt` 呼出菜单 → 应用 → 更换服务器

## B 机开服务（生成服务器）

```bash
cd <仓库根目录>
# 正式生成（真引擎，需 GPU + 权重 + 大脑 key 就位）：
MUSAGENT_HOST=0.0.0.0 .venv/bin/python musagent/web_api.py
# 开发打桩（无 GPU，ffmpeg 合成音频测链路）：
MUSAGENT_HOST=0.0.0.0 MUSAGENT_FAKE_ENGINE=1 .venv/bin/python musagent/web_api.py
```

- `MUSAGENT_HOST=0.0.0.0` 是 2026-08-26 加的局域网开关，不设则仍锁 127.0.0.1
- 启动时终端会打印 `🌐 局域网模式：客户端访问 http://<IP>:8000`，把这个地址填给客户端
- 防火墙放行 8000 端口；演示前用客户端的「测一下」确认

## 开发（本目录）

```bash
npm install          # 装 electron + electron-builder
npm start            # 本机跑壳（Linux 下也能开发调试）
npm run dist         # 打 Windows portable exe → dist/
```

打包在 Linux 上完成（electron-builder 自带 wine 处理 exe 元数据），无需 Windows 机器。
产物是 portable 单文件 exe，不写注册表，U 盘拷走即用。

## 文件

| 文件 | 作用 |
|---|---|
| `main.js` | 主进程：窗口、地址记忆（userData/server.json）、测活、菜单 |
| `preload.js` | contextBridge：配置页 ↔ 主进程的唯一通道 |
| `connect.html` | 首次/掉线时的连接配置页（深色 UI） |
| `icon.png` | 应用图标（PIL 生成，512²） |
