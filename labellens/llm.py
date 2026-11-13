"""Model backends behind one interface, so the same agent runs on GPT-6 Luna and Qwen3.5-9B.

The agent keeps a backend-neutral history:
  {"role": "system" | "user", "content": str, "images": [data URLs]?}
  {"role": "assistant", "text": str, "calls": [{"id", "name", "arguments"}], "raw": backend items}
  {"role": "tool", "id": call id, "name": tool name, "output": str}

ResponsesBackend   OpenAI Responses API (GPT-5.4+ needs it for tools + reasoning)
ChatBackend        any OpenAI-compatible Chat Completions server (Together, vLLM, ...)

Configure with env vars:
  LABELLENS_BACKEND   responses (default) | chat | ollama
  LABELLENS_MODEL     model id (default gpt-6-luna)
  LABELLENS_BASE_URL  for chat backends, e.g. https://api.together.xyz/v1
  LABELLENS_API_KEY   key for that server (falls back to TOGETHER_API_KEY, then OPENAI_API_KEY)
"""
import base64
import mimetypes
import os
from dataclasses import dataclass, field

# USD per million tokens (input, output). Proposal prices; edit when they change.
PRICES = {"gpt-6-luna": (0.10, 0.50), "Qwen/Qwen3.5-9B": (0.17, 0.25), "gpt-4o-mini": (0.15, 0.60)}


@dataclass
class Reply:
    calls: list = field(default_factory=list)     # [{"id", "name", "arguments"}]
    text: str = ""
    raw: object = None                            # backend items to replay in the next request
    tokens_in: int = 0
    tokens_out: int = 0


def image_data_url(path):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


class ResponsesBackend:
    name = "responses"

    def __init__(self, client, model, effort=None):
        self.client, self.model, self.effort = client, model, effort

    @staticmethod
    def tool_specs(tools):
        return [{"type": "function", "name": t["name"], "description": t["description"],
                 "parameters": t["parameters"], "strict": False} for t in tools]

    def to_input(self, history):
        items = []
        for h in history:
            if h["role"] in ("system", "user"):
                if h.get("images"):
                    content = [{"type": "input_text", "text": h["content"]}] + [
                        {"type": "input_image", "image_url": u} for u in h["images"]]
                    items.append({"role": h["role"], "content": content})
                else:
                    items.append({"role": h["role"], "content": h["content"]})
            elif h["role"] == "assistant":
                if h.get("raw") is not None and h.get("backend") == self.name:
                    items += list(h["raw"])
                else:
                    if h.get("text"):
                        items.append({"role": "assistant", "content": h["text"]})
                    items += [{"type": "function_call", "call_id": c["id"], "name": c["name"],
                               "arguments": c["arguments"]} for c in h["calls"]]
            elif h["role"] == "tool":
                items.append({"type": "function_call_output", "call_id": h["id"], "output": h["output"]})
        return items

    def call(self, history, tools, tool_choice="required"):
        kwargs = dict(model=self.model, input=self.to_input(history), tools=self.tool_specs(tools))
        if isinstance(tool_choice, str) and tool_choice not in ("auto", "required", "none"):
            kwargs["tool_choice"] = {"type": "function", "name": tool_choice}
        else:
            kwargs["tool_choice"] = tool_choice
        if self.effort:
            kwargs["reasoning"] = {"effort": self.effort}
        resp = self.client.responses.create(**kwargs)
        calls = [{"id": o.call_id, "name": o.name, "arguments": o.arguments or "{}"}
                 for o in resp.output if getattr(o, "type", None) == "function_call"]
        u = getattr(resp, "usage", None)
        return Reply(calls=calls, text=getattr(resp, "output_text", "") or "", raw=list(resp.output),
                     tokens_in=(getattr(u, "input_tokens", 0) or 0) if u else 0,
                     tokens_out=(getattr(u, "output_tokens", 0) or 0) if u else 0)

    def vision(self, prompt, image_path):
        resp = self.client.responses.create(model=self.model, input=[{"role": "user", "content": [
            {"type": "input_text", "text": prompt}, {"type": "input_image", "image_url": image_data_url(image_path)}]}])
        u = getattr(resp, "usage", None)
        return resp.output_text, (getattr(u, "input_tokens", 0) or 0) if u else 0, \
            (getattr(u, "output_tokens", 0) or 0) if u else 0


class ChatBackend:
    """OpenAI-compatible Chat Completions (Together AI for Qwen3.5-9B)."""
    name = "chat"

    def __init__(self, client, model, effort=None):
        self.client, self.model, self.effort = client, model, effort

    @staticmethod
    def tool_specs(tools):
        return [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                  "parameters": t["parameters"]}} for t in tools]

    @staticmethod
    def to_messages(history):
        msgs = []
        for h in history:
            if h["role"] in ("system", "user"):
                if h.get("images"):
                    content = [{"type": "text", "text": h["content"]}] + [
                        {"type": "image_url", "image_url": {"url": u}} for u in h["images"]]
                    msgs.append({"role": h["role"], "content": content})
                else:
                    msgs.append({"role": h["role"], "content": h["content"]})
            elif h["role"] == "assistant":
                m = {"role": "assistant", "content": h.get("text") or ""}
                if h["calls"]:
                    m["tool_calls"] = [{"id": c["id"], "type": "function",
                                        "function": {"name": c["name"], "arguments": c["arguments"]}}
                                       for c in h["calls"]]
                msgs.append(m)
            elif h["role"] == "tool":
                msgs.append({"role": "tool", "tool_call_id": h["id"], "content": h["output"]})
        return msgs

    def call(self, history, tools, tool_choice="required"):
        if isinstance(tool_choice, str) and tool_choice not in ("auto", "required", "none"):
            choice = {"type": "function", "function": {"name": tool_choice}}
        else:
            choice = tool_choice
        kwargs = dict(model=self.model, messages=self.to_messages(history), tools=self.tool_specs(tools),
                      tool_choice=choice)
        if self.effort:
            kwargs["reasoning_effort"] = self.effort
        resp = self.client.chat.completions.create(**kwargs)
        msg = resp.choices[0].message
        calls = [{"id": c.id, "name": c.function.name, "arguments": c.function.arguments or "{}"}
                 for c in (msg.tool_calls or [])]
        u = getattr(resp, "usage", None)
        return Reply(calls=calls, text=msg.content or "", raw=None,
                     tokens_in=(getattr(u, "prompt_tokens", 0) or 0) if u else 0,
                     tokens_out=(getattr(u, "completion_tokens", 0) or 0) if u else 0)

    def vision(self, prompt, image_path):
        resp = self.client.chat.completions.create(model=self.model, messages=[{"role": "user", "content": [
            {"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": image_data_url(image_path)}}]}])
        u = getattr(resp, "usage", None)
        return resp.choices[0].message.content or "", (getattr(u, "prompt_tokens", 0) or 0) if u else 0, \
            (getattr(u, "completion_tokens", 0) or 0) if u else 0


def make_backend(client=None, model=None, backend=None, effort=None):
    """Build the backend from arguments or env vars. `client` is injected in tests."""
    backend = backend or os.environ.get("LABELLENS_BACKEND", "responses")
    default_model = "qwen3-vl:2b" if backend == "ollama" else "gpt-6-luna"
    model = model or os.environ.get("LABELLENS_MODEL", default_model)
    effort = effort or os.environ.get("LABELLENS_EFFORT") or None
    if client is None:
        from openai import OpenAI
        base = os.environ.get("LABELLENS_BASE_URL")
        key = os.environ.get("LABELLENS_API_KEY") or (os.environ.get("TOGETHER_API_KEY") if base else None) \
            or os.environ.get("OPENAI_API_KEY")
        if backend == "ollama":
            base = base or "http://127.0.0.1:11434/v1"
            key = os.environ.get("LABELLENS_API_KEY") or "ollama"
        client = OpenAI(base_url=base, api_key=key, max_retries=5, timeout=120) if base else \
            OpenAI(api_key=key, max_retries=5, timeout=120)
    cls = ChatBackend if backend in ("chat", "ollama") else ResponsesBackend
    return cls(client, model, effort)


def cost_usd(model, tokens_in, tokens_out):
    p_in, p_out = PRICES.get(model, (0.0, 0.0))
    return (tokens_in * p_in + tokens_out * p_out) / 1e6
