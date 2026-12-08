import asyncio
import json
import logging
from typing import Any, Dict, Optional, Tuple
import httpx
from ...config import settings

logger = logging.getLogger("briefready.llm")


class LLMServiceError(Exception):
    """Raised when an external LLM provider fails or returns unusable output."""


class LLMService:
    """
    Provider-agnostic LLM gateway for BriefReady.
    Supports Grok (xAI), Groq, OpenAI-compatible APIs, and Google Gemini via environment variables,
    with strict key protection and safe fallback reporting.
    """

    @staticmethod
    def is_live_enabled() -> bool:
        mode = (settings.ai_mode or "auto").strip().lower()
        if mode in ("demo", "rule_based"):
            return False
        has_key = bool(
            settings.resolved_grok_api_key
            or (settings.groq_api_key or "").strip()
            or (settings.openai_api_key or "").strip()
            or (settings.gemini_api_key or "").strip()
        )
        return has_key

    @staticmethod
    def active_provider() -> str:
        if not LLMService.is_live_enabled():
            return "rule_based"
        if settings.resolved_grok_api_key:
            return "grok"
        if (settings.groq_api_key or "").strip():
            return "groq"
        if (settings.openai_api_key or "").strip():
            return "openai"
        if (settings.gemini_api_key or "").strip():
            return "gemini"
        return "rule_based"

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.1,
        timeout_seconds: float = 45.0,
    ) -> Tuple[str, str]:
        """
        Execute a JSON-formatted LLM completion and return (raw_text, model_name).
        Raises LLMServiceError on network, auth, or malformed response errors.
        """
        provider = self.active_provider()
        if provider == "rule_based":
            raise LLMServiceError("No live LLM API key configured or AI_MODE is set to rule_based/demo.")

        try:
            if provider == "grok":
                return await self._call_openai_compatible(
                    base_url=settings.grok_base_url,
                    api_key=settings.resolved_grok_api_key,
                    model=settings.grok_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=temperature,
                    timeout_seconds=timeout_seconds,
                )
            if provider == "groq":
                return await self._call_openai_compatible(
                    base_url=settings.groq_base_url,
                    api_key=settings.groq_api_key.strip(),
                    model=settings.groq_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=temperature,
                    timeout_seconds=timeout_seconds,
                )
            if provider == "openai":
                return await self._call_openai_compatible(
                    base_url=settings.openai_base_url,
                    api_key=settings.openai_api_key.strip(),
                    model=settings.openai_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=temperature,
                    timeout_seconds=timeout_seconds,
                )
            return await self._call_gemini(system_prompt, user_prompt, temperature, timeout_seconds)
        except httpx.HTTPStatusError as exc:
            logger.warning("LLM HTTP error status=%s provider=%s", exc.response.status_code, provider)
            raise LLMServiceError(f"LLM provider returned HTTP {exc.response.status_code}.") from exc
        except (httpx.RequestError, KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning("LLM request failed provider=%s error=%s", provider, type(exc).__name__)
            raise LLMServiceError(f"LLM provider request failed ({type(exc).__name__}).") from exc

    async def _call_openai_compatible(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        timeout_seconds: float,
    ) -> Tuple[str, str]:
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "model": model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 429:
                retry_after = resp.headers.get("retry-after")
                delay = min(5.0, float(retry_after)) if retry_after and retry_after.replace(".", "", 1).isdigit() else 2.0
                await asyncio.sleep(delay)
                resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 400 and "response_format" in resp.text.lower():
                # Retry without response_format for models/endpoints that require prompt-only JSON
                payload.pop("response_format", None)
                resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            content = json.dumps(content)
        return content, model

    async def _call_gemini(
        self, system_prompt: str, user_prompt: str, temperature: float, timeout_seconds: float
    ) -> Tuple[str, str]:
        model = settings.gemini_model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {"Content-Type": "application/json", "x-goog-api-key": settings.gemini_api_key.strip()}
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return text, model


def format_currency_value(amount: Optional[float], currency: str = "₹") -> str:
    if amount is None:
        return "Not specified"
    num = float(amount)
    if num.is_integer():
        return f"{currency}{int(num):,}"
    return f"{currency}{num:,.2f}"


def resolve_authoritative_db_metadata(
    project: Optional[Dict[str, Any]],
    source_request: Optional[Dict[str, Any]],
) -> Tuple[Optional[str], Optional[str]]:
    """Read authoritative budget and timeline directly from MongoDB project/request records."""
    db_budget_str: Optional[str] = None
    db_timeline_str: Optional[str] = None

    if project and project.get("budget") is not None:
        db_budget_str = format_currency_value(project.get("budget"), project.get("currency", "₹"))
    elif source_request and source_request.get("budget") is not None:
        db_budget_str = format_currency_value(source_request.get("budget"), source_request.get("currency", "₹"))

    deadline_val = (
        (project.get("deadline") if project else None)
        or (source_request.get("expected_deadline") if source_request else None)
        or (project.get("original_deadline") if project else None)
    )
    days_val = (
        (project.get("duration_days") if project else None)
        or (source_request.get("duration_days") if source_request else None)
        or (project.get("original_duration_days") if project else None)
    )
    if deadline_val:
        db_timeline_str = f"{deadline_val} ({days_val} days)" if days_val else str(deadline_val)

    return db_budget_str, db_timeline_str


llm_service = LLMService()
