"""LLM provider abstraction for Doom CLI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    """Normalized tool call from an LLM."""

    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    """Normalized response from an LLM."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class GeminiProvider:
    """Gemini API provider using google-genai."""

    def __init__(self, api_key: str, model: str) -> None:
        from google import genai

        self.client = genai.Client(api_key=api_key)
        self.model = model

    def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tool_schemas: list[dict[str, Any]],
    ) -> LLMResponse:
        """Send conversation history and tool schemas to Gemini."""
        from google.genai import types

        function_decls = [
            types.FunctionDeclaration(
                name=t["name"],
                description=t["description"],
                parameters=t["parameters"],
            )
            for t in tool_schemas
        ]
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[types.Tool(function_declarations=function_decls)],
        )

        contents: list[types.Content] = []
        for msg in messages:
            role = "user" if msg["role"] in ("user", "tool") else "model"
            parts: list[types.Part] = []
            if msg["role"] == "tool":
                parts.append(
                    types.Part.from_function_response(
                        name=msg["name"],
                        response={"result": msg["content"]},
                    )
                )
            elif msg.get("text"):
                parts.append(types.Part.from_text(text=msg["text"]))
            for tc in msg.get("tool_calls", []):
                parts.append(types.Part.from_function_call(name=tc.name, args=tc.args))
            if parts:
                contents.append(types.Content(role=role, parts=parts))

        response = self.client.models.generate_content(
            model=self.model,
            contents=contents,
            config=config,
        )

        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []

        if response.candidates:
            for part in response.candidates[0].content.parts:
                if getattr(part, "text", None):
                    text_parts.append(part.text)
                if getattr(part, "function_call", None):
                    fc = part.function_call
                    tool_calls.append(ToolCall(name=fc.name, args=dict(fc.args or {})))

        return LLMResponse(text="\n".join(text_parts), tool_calls=tool_calls)


class OllamaProvider:
    """Local Ollama provider using its HTTP /api/chat endpoint."""

    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tool_schemas: list[dict[str, Any]],
    ) -> LLMResponse:
        """Send conversation history and tool schemas to local Ollama."""
        import json
        import urllib.request

        ollama_messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        for msg in messages:
            if msg["role"] == "tool":
                ollama_messages.append({"role": "tool", "content": msg["content"]})
            elif msg["role"] == "assistant":
                entry: dict[str, Any] = {"role": "assistant", "content": msg.get("text", "")}
                if msg.get("tool_calls"):
                    entry["tool_calls"] = [
                        {"function": {"name": tc.name, "arguments": tc.args}}
                        for tc in msg["tool_calls"]
                    ]
                ollama_messages.append(entry)
            else:
                ollama_messages.append({"role": "user", "content": msg.get("text", "")})

        tools_payload = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in tool_schemas
        ]

        payload = json.dumps(
            {
                "model": self.model,
                "messages": ollama_messages,
                "tools": tools_payload,
                "stream": False,
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        message = data.get("message", {})
        text = message.get("content", "") or ""
        tool_calls: list[ToolCall] = []
        for tc in message.get("tool_calls", []) or []:
            fn = tc.get("function", {})
            tool_calls.append(ToolCall(name=fn.get("name", ""), args=fn.get("arguments") or {}))

        return LLMResponse(text=text, tool_calls=tool_calls)
