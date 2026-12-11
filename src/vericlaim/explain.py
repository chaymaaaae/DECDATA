"""Optional Gemini explanation adapter for structured claim results."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


class GrokExplainer:
    def __init__(self, api_key: str | None = None, model: str | None = None,
                 base_url: str | None = None) -> None:
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip() if api_key is None else api_key.strip()
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() if model is None else model.strip()
        configured_url = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
        self.base_url = (configured_url if base_url is None else base_url).rstrip("/")

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def explain(self, case: dict) -> dict:
        if not self.configured:
            return {"available": False, "message": "Gemini is not configured. Set GEMINI_API_KEY in the local .env file."}

        decision = case["decision"]
        store = case["evidence_store"]
        structured_case = {
            "claim": case["claim"],
            "decision": decision,
            "consistency": store.get("consistency", {}),
            "fraud": store.get("fraud", {}),
            "evidence": store.get("evidences", []),
        }
        prompt = (
            "Explain this VeriClaim automobile insurance result for a human reviewer. "
            "Use only the supplied structured data. Never invent a fact, policy rule, "
            "damage finding, amount, confidence, or citation. Distinguish missing data, "
            "technical extraction failure, inconsistency, low confidence, and fraud signals. "
            "A fraud signal is not proof of fraud. Return strict JSON with exactly these keys: "
            "summary (string), why_review (array of strings), reviewer_checklist (array of strings), "
            "evidence_ids (array of strings).\n\nDATA:\n" +
            json.dumps(structured_case, ensure_ascii=False, separators=(",", ":"))
        )
        openai_compatible = "/openai" in self.base_url
        if openai_compatible:
            body = json.dumps({
                "model": self.model,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": "You are a careful insurance review assistant. Output JSON only."},
                    {"role": "user", "content": prompt},
                ],
            }).encode("utf-8")
            endpoint = f"{self.base_url}/chat/completions"
            headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        else:
            body = json.dumps({
                "systemInstruction": {"parts": [{"text": "You are a careful insurance review assistant. Output JSON only."}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
            }).encode("utf-8")
            endpoint = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
            headers = {"Content-Type": "application/json"}
        request = urllib.request.Request(
            endpoint,
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                payload = json.loads(response.read().decode("utf-8"))
            content = (
                payload["choices"][0]["message"]["content"]
                if openai_compatible
                else payload["candidates"][0]["content"]["parts"][0]["text"]
            )
            if not isinstance(content, str):
                raise ValueError("Gemini returned a non-text explanation")
            content = content.strip()
            if content.startswith("```"):
                content = content.removeprefix("```").removeprefix("json").removesuffix("```").strip()
            explanation = json.loads(content)
            if not isinstance(explanation, dict):
                raise ValueError("Gemini returned an invalid explanation object")
            return {"available": True, **explanation, "model": self.model}
        except urllib.error.HTTPError as exc:
            try:
                provider_message = json.loads(exc.read().decode("utf-8"))
                provider_message = provider_message.get("error", {}).get("message", "")
            except (OSError, ValueError, json.JSONDecodeError):
                provider_message = ""
            suffix = f": {provider_message}" if provider_message else ""
            return {"available": False, "message": f"Gemini explanation unavailable (HTTP {exc.code}){suffix}"}
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError) as exc:
            return {"available": False, "message": f"Gemini explanation unavailable: {type(exc).__name__}"}
