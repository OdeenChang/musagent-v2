// preload.js — 配置页与主进程之间的桥（contextIsolation 下唯一通道）
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("musagent", {
  test: (url) => ipcRenderer.invoke("musagent:test", url),
  connect: (url) => ipcRenderer.invoke("musagent:connect", url),
  remembered: () => ipcRenderer.invoke("musagent:remembered"),
});
