// -*- coding: utf-8 -*-
// main.js — MusAgent 音乐工坊 Windows 客户端（Electron 壳）
// 职责：记住 B 机服务器地址 → 测活 → 加载工坊页面；连不上给配置页。
// 服务器侧：MUSAGENT_HOST=0.0.0.0 python musagent/web_api.py（:8000）
const { app, BrowserWindow, Menu, ipcMain, net, shell, dialog } = require("electron");
const fs = require("fs");
const path = require("path");

const CFG_FILE = () => path.join(app.getPath("userData"), "server.json");

function loadCfg() {
  try {
    return JSON.parse(fs.readFileSync(CFG_FILE(), "utf-8"));
  } catch {
    return {};
  }
}

function saveCfg(cfg) {
  try {
    fs.writeFileSync(CFG_FILE(), JSON.stringify(cfg, null, 2), "utf-8");
  } catch (e) {
    console.error("配置写入失败:", e);
  }
}

// 归一化：容忍用户输 "192.168.1.5"、"192.168.1.5:8000"、"http://.../path" 各种写法
function normalizeUrl(raw) {
  let u = (raw || "").trim();
  if (!u) return null;
  if (!/^https?:\/\//i.test(u)) u = "http://" + u;
  try {
    const parsed = new URL(u);
    if (!parsed.port) parsed.port = "8000";
    parsed.pathname = "/";
    parsed.search = "";
    parsed.hash = "";
    return parsed.toString().replace(/\/$/, "");
  } catch {
    return null;
  }
}

// 主进程测活（无 CORS 限制）：GET /api/health，4s 超时
async function testServer(baseUrl) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4000);
  try {
    const resp = await net.fetch(baseUrl + "/api/health", { signal: controller.signal });
    if (!resp.ok) return { ok: false, error: `服务器回了 HTTP ${resp.status}` };
    const data = await resp.json();
    return { ok: true, health: data };
  } catch (e) {
    const why = e.name === "AbortError" ? "连接超时（4 秒无响应）" : `连不上：${e.message}`;
    return { ok: false, error: why };
  } finally {
    clearTimeout(timer);
  }
}

// 服务器可能正在启动（本地版服务端要几秒热身）：先试 6 轮再放弃
async function testServerWithRetry(baseUrl, rounds = 6) {
  let last = { ok: false, error: "未知错误" };
  for (let i = 0; i < rounds; i++) {
    last = await testServer(baseUrl);
    if (last.ok) return last;
    await new Promise((r) => setTimeout(r, 1500));
  }
  return last;
}

let win = null;

function showConnectPage(errMsg) {
  win.loadFile("connect.html", errMsg ? { query: { err: errMsg } } : undefined);
}

async function connectTo(baseUrl) {
  const r = await testServer(baseUrl);
  if (r.ok) {
    saveCfg({ serverUrl: baseUrl });
    win.loadURL(baseUrl + "/");
  }
  return r;
}

function buildMenu() {
  const menu = Menu.buildFromTemplate([
    {
      label: "应用",
      submenu: [
        {
          label: "更换服务器",
          accelerator: "CmdOrCtrl+Shift+S",
          click: () => showConnectPage(),
        },
        { label: "刷新页面", accelerator: "CmdOrCtrl+R", click: () => win.reload() },
        { type: "separator" },
        { label: "开发者工具", accelerator: "F12", click: () => win.webContents.toggleDevTools() },
        { type: "separator" },
        { label: "退出", role: "quit" },
      ],
    },
    {
      label: "视图",
      submenu: [
        { label: "放大", role: "zoomIn" },
        { label: "缩小", role: "zoomOut" },
        { label: "重置缩放", role: "resetZoom" },
        { type: "separator" },
        { label: "全屏", role: "togglefullscreen" },
      ],
    },
  ]);
  Menu.setApplicationMenu(menu);
}

function createWindow() {
  win = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 1024,
    minHeight: 640,
    title: "音乐工坊 · MusAgent",
    backgroundColor: "#0f1115",
    autoHideMenuBar: true, // Alt 呼出菜单，平时是干净的应用窗口
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  // 外部链接（如赛事页）交给系统浏览器，不在壳里开
  win.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: "deny" };
  });

  // 工坊页面加载失败（服务器掉线/关机）→ 回配置页并带上原因
  win.webContents.on("did-fail-load", (_e, _code, desc, url) => {
    if (url && url.startsWith("http")) showConnectPage(desc);
  });

  buildMenu();

  const cfg = loadCfg();
  if (cfg.serverUrl) {
    // 有记忆地址：重试测活（服务端热身要几秒），失败自动落回配置页
    testServerWithRetry(cfg.serverUrl).then((r) => {
      if (r.ok) win.loadURL(cfg.serverUrl + "/");
      else showConnectPage(r.error);
    });
  } else {
    showConnectPage();
  }
}

// 配置页 ↔ 主进程
ipcMain.handle("musagent:test", async (_e, raw) => {
  const url = normalizeUrl(raw);
  if (!url) return { ok: false, error: "地址格式不对，例：192.168.1.5 或 http://192.168.1.5:8000" };
  return { url, ...(await testServer(url)) };
});

ipcMain.handle("musagent:connect", async (_e, raw) => {
  const url = normalizeUrl(raw);
  if (!url) return { ok: false, error: "地址格式不对，例：192.168.1.5 或 http://192.168.1.5:8000" };
  return { url, ...(await connectTo(url)) };
});

ipcMain.handle("musagent:remembered", () => loadCfg().serverUrl || "");

app.whenReady().then(createWindow);

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
