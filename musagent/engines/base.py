# -*- coding: utf-8 -*-
"""
engines/base.py — 引擎抽象接口（MusAgent v2.0）

所有生成引擎（ACE-Step / DiffRhythm / MusicGen）实现同一接口，
编排器只面向 Engine 编程，不感知具体引擎。契约隔离原则继承自 v1。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GenRequest:
    """引擎无关的生成请求。引擎实现负责把字段映射到自身参数。"""
    prompt: str                      # 英文风格提示词（prompt_compile 工具产出）
    duration_sec: int = 95           # 目标时长（M0 定稿：95s 整曲直出）
    seed: int | None = None          # 可复现
    bpm: int | None = None           # 参考值；引擎不支持时写入提示词文本
    key: str | None = None
    instrumental: bool = True        # v2 产品定位：纯音乐
    extra: dict = field(default_factory=dict)


@dataclass
class GenResult:
    """引擎无关的生成结果。"""
    audio_path: Path
    engine: str                      # 引擎标识（含版本），留痕用
    gen_seconds: float
    seed: int | None
    request: GenRequest
    meta: dict = field(default_factory=dict)  # 引擎特有信息（如分块/步数）


class Engine(ABC):
    """生成引擎接口。整曲直出，不做分段缝合。"""

    name: str = "base"

    @abstractmethod
    def available(self) -> tuple[bool, str]:
        """本机是否可跑（显存/依赖/权重）。返回 (可用?, 原因)。"""
        ...

    @abstractmethod
    def generate(self, req: GenRequest, outdir: Path) -> GenResult:
        """生成一首整曲，落盘 outdir，返回结果。"""
        ...
