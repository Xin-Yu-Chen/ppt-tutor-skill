"""零依赖的 OpenAI 兼容 Chat Completions 客户端（urllib 实现）。

兼容：OpenAI / DeepSeek / 豆包（火山方舟 Ark）/ 任意 OpenAI 兼容网关。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

PROVIDERS = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "key_env": ["OPENAI_API_KEY"],
        "model": "gpt-4o-mini",
        "note": "OpenAI 官方；JSON 模式用 response_format=json_object",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "key_env": ["DEEPSEEK_API_KEY"],
        "model": "deepseek-chat",
        "note": "DeepSeek 开放平台；也支持 response_format=json_object",
    },
    "doubao": {
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "key_env": ["ARK_API_KEY", "DOUBAO_API_KEY"],
        "model": "doubao-1-5-pro-32k-250115",
        "note": "火山方舟：model 可填模型名或推理接入点 ID（ep-xxxx），以控制台为准",
    },
    "custom": {
        "base_url": "",
        "key_env": ["LLM_API_KEY"],
        "model": "",
        "note": "任意 OpenAI 兼容网关，需 --base-url 与 --model",
    },
}


class ProviderError(RuntimeError):
    pass


def _key_for(name: str, explicit: str | None):
    if explicit:
        return explicit
    for env in PROVIDERS[name]["key_env"]:
        if os.environ.get(env):
            return os.environ[env]
    raise ProviderError(
        f"没找到 {name} 的 API Key，请设置环境变量 {' 或 '.join(PROVIDERS[name]['key_env'])}，"
        f"或传 --api-key。"
    )


def _post(url: str, key: str, payload: dict, timeout: int = 180) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:600]
        raise ProviderError(f"HTTP {e.code}: {body}") from e
    except urllib.error.URLError as e:
        raise ProviderError(f"网络错误: {e.reason}") from e


def chat(provider: str, messages: list[dict], *, model: str | None = None,
         api_key: str | None = None, base_url: str | None = None,
         temperature: float = 0.3, max_tokens: int = 4096,
         json_mode: str = "auto", timeout: int = 180) -> str:
    """返回助手回复文本。json_mode: auto / on / off。"""
    if provider not in PROVIDERS:
        raise ProviderError(f"未知 provider: {provider}，可选: {', '.join(PROVIDERS)}")
    cfg = PROVIDERS[provider]
    key = _key_for(provider, api_key)
    base = (base_url or cfg["base_url"] or "").rstrip("/")
    mdl = model or cfg["model"]
    if not base or not mdl:
        raise ProviderError("custom provider 需要同时提供 --base-url 与 --model")
    url = base + "/chat/completions"

    def _call(use_json: bool) -> str:
        payload = {
            "model": mdl,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if use_json:
            payload["response_format"] = {"type": "json_object"}
        data = _post(url, key, payload, timeout=timeout)
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as e:
            raise ProviderError(f"响应结构异常: {json.dumps(data, ensure_ascii=False)[:400]}") from e

    if json_mode == "on":
        return _call(True)
    if json_mode == "off":
        return _call(False)
    # auto：先试 JSON 模式，接口不支持就退回普通模式
    try:
        return _call(True)
    except ProviderError as e:
        if "response_format" in str(e) or "HTTP 400" in str(e):
            return _call(False)
        raise