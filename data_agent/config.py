"""配置管理：从环境变量 / .env 文件读取 LLM 连接信息。

支持任意 OpenAI 兼容接口（OpenAI 官方、Azure、本地 vLLM、DeepSeek、
通义千问兼容端点、月之暗面 Kimi 等），只要填对 base_url 和 api_key 即可。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


def _load_dotenv_files() -> None:
    """优先加载当前工作目录的 .env，其次加载用户主目录的 ~/.data-agent.env。"""
    if load_dotenv is None:
        return
    # 当前目录 .env（项目级配置）
    cwd_env = Path.cwd() / ".env"
    if cwd_env.exists():
        load_dotenv(cwd_env, override=False)
    # 全局配置（方便所有项目复用同一把 key）
    home_env = Path.home() / ".data-agent.env"
    if home_env.exists():
        load_dotenv(home_env, override=False)


@dataclass
class Config:
    """运行时配置。"""

    api_key: str
    base_url: str
    model: str
    temperature: float
    max_tokens: int
    request_timeout: int

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


def load_config() -> Config:
    """加载配置。环境变量优先级高于 .env 文件。"""
    _load_dotenv_files()

    return Config(
        api_key=os.getenv("DATA_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY", ""),
        base_url=(
            os.getenv("DATA_AGENT_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        ),
        model=os.getenv("DATA_AGENT_MODEL", "gpt-4o-mini"),
        temperature=float(os.getenv("DATA_AGENT_TEMPERATURE", "0.1")),
        max_tokens=int(os.getenv("DATA_AGENT_MAX_TOKENS", "2000")),
        request_timeout=int(os.getenv("DATA_AGENT_TIMEOUT", "60")),
    )
