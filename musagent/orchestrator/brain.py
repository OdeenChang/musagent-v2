# -*- coding: utf-8 -*-
"""
brain.py — LLM 大脑封装（MusAgent v2.0 · M1）

职责：编排器的"思考"部分——草拟 prompt、复盘指标、做继续/换参/交付决策。
协议：Anthropic Messages（Kimi Code 端点兼容）。

凭证解析顺序（不硬编码任何 key）：
  1. 环境变量 ANTHROPIC_AUTH_TOKEN / ANTHROPIC_BASE_URL / ANTHROPIC_MODEL
  2. ~/.claude/settings.json 的 env 段（本机 Kimi Code 配置所在）

设计约束（v1 教训）：
  - 大脑只产出"决策与文本"，绝不直接碰音频；手脚全在 tools.py
  - 每次调用要求 JSON 回复，解析失败重试一次并留痕
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
import urllib.error
from pathlib import Path


class BrainError(RuntimeError):
    pass


def _load_credentials() -> tuple[str, str, str]:
    """返回 (base_url, token, model)。找不到时抛 BrainError。"""
    base = os.environ.get("ANTHROPIC_BASE_URL")
    token = os.environ.get("ANTHROPIC_AUTH_TOKEN") or os.environ.get("KIMI_API_KEY")
    model = os.environ.get("ANTHROPIC_MODEL")
    if not (base and token):
        settings = Path.home() / ".claude" / "settings.json"
        if settings.exists():
            env = json.loads(settings.read_text(encoding="utf-8")).get("env", {})
            base = base or env.get("ANTHROPIC_BASE_URL")
            token = token or env.get("ANTHROPIC_AUTH_TOKEN") or env.get("KIMI_API_KEY")
            model = model or env.get("ANTHROPIC_MODEL")
    if not (base and token):
        raise BrainError("未找到 Kimi 凭证（ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN/KIMI_API_KEY，"
                         "环境变量或 ~/.claude/settings.json 均需缺失）")
    return base.rstrip("/"), token, (model or "k3")


def _load_credentials_soft() -> tuple[str | None, str | None, str | None]:
    """容忍版：找不到返回 (None, None, None)，由调用方决定何时报错。"""
    try:
        return _load_credentials()
    except BrainError:
        return None, None, None


def extract_json(text: str) -> dict:
    """从 LLM 回复中提取第一个 JSON 对象（容忍前后废话）。"""
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise BrainError(f"回复中无 JSON：{text[:300]}")
    return json.loads(m.group(0))


class Brain:
    """Kimi API 大脑。每次 think() 是一次独立的 messages 调用（无会话态，
    历史由调用方显式拼入——decision_log 即记忆，符合留痕原则）。"""

    def __init__(self, base_url: str | None = None, token: str | None = None,
                 model: str | None = None, timeout: int = 120):
        auto_base, auto_token, auto_model = _load_credentials_soft()
        self.base_url = (base_url or auto_base or "").rstrip("/")
        self.token = token or auto_token
        self.model = model or auto_model or "k3"
        self.timeout = timeout
        if not (self.base_url and self.token):
            raise BrainError("未配置大脑凭证（界面填写/环境变量/~/.claude/settings.json 均缺失）")

    def think(self, system: str, user: str, max_tokens: int = 2000) -> str:
        """一次思考。返回文本内容；调用方自行 extract_json。"""
        body = json.dumps({
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/v1/messages",
            data=body,
            headers={
                "content-type": "application/json",
                "x-api-key": self.token,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise BrainError(f"Kimi API HTTP {e.code}: {e.read()[:500]}") from e
        except urllib.error.URLError as e:
            raise BrainError(f"Kimi API 连接失败（大脑需要联网）：{e}") from e
        blocks = payload.get("content", [])
        texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
        if not texts:
            raise BrainError(f"回复无文本块：{str(payload)[:300]}")
        return "".join(texts)

    def think_json(self, system: str, user: str, max_tokens: int = 2000,
                   retries: int = 1) -> dict:
        """思考并要求 JSON。解析失败重试 retries 次（重试时附上前次坏输出）。"""
        last_err = None
        prompt = user
        for attempt in range(retries + 1):
            try:
                return extract_json(self.think(system, prompt, max_tokens))
            except (BrainError, json.JSONDecodeError) as e:
                last_err = e
                prompt = (f"{user}\n\n[系统] 你上一次的回复无法解析为 JSON"
                          f"（{e}）。这次只输出一个 JSON 对象，不要任何其他文字。")
        raise BrainError(f"JSON 解析重试耗尽：{last_err}")
