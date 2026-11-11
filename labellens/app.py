"""LabelLens web app (Gradio): a chat where you send text and photos and the agent answers.

    OPENAI_API_KEY=... python app.py            # http://127.0.0.1:7860
    LABELLENS_OFF=snapshot python app.py        # use the frozen snapshot instead of the live OFF API
    LABELLENS_SHARE=1 python app.py             # public https link, to use the phone camera

Photos go through the attach button of the message box (on a phone it offers the camera).
Each answer carries a collapsible "how I checked" bubble with the tool trace, and profile
changes the agent asks for show Approve / Reject buttons in the chat. The sidebar holds the
private profile. "Live barcode scan" (under the message box) decodes barcodes from the webcam
stream and asks about each new one. Browsers only allow the camera on https or localhost.

On Hugging Face Spaces, set OPENAI_API_KEY as a secret; the Space runs `python app.py`.
"""
import json
import os
import time

import gradio as gr

import labellens as ll
import off
from agent import AllergenTag
from llm import cost_usd

ALLERGENS = list(AllergenTag.__args__)
LABELS = {"en:peanuts": "Peanuts 花生", "en:nuts": "Tree nuts 坚果", "en:milk": "Milk 牛奶", "en:eggs": "Eggs 鸡蛋",
          "en:gluten": "Gluten 麸质", "en:soybeans": "Soy 大豆", "en:sesame-seeds": "Sesame 芝麻", "en:fish": "Fish 鱼",
          "en:crustaceans": "Crustaceans 甲壳类", "en:molluscs": "Molluscs 软体动物", "en:celery": "Celery 芹菜",
          "en:mustard": "Mustard 芥末", "en:lupin": "Lupin 羽扇豆",
          "en:sulphur-dioxide-and-sulphites": "Sulphites 亚硫酸盐"}
CHOICES = [(LABELS[a], a) for a in ALLERGENS]
VERDICT = {
    "zh": {"CONTAINS": "⛔ 含有你的过敏原", "MAY_CONTAIN": "⚠️ 可能含有你的过敏原", "NOT_LISTED": "✅ 没有列出你的过敏原",
           "UNKNOWN": "❔ 无法确定", "NOT_FOUND": "🔍 没有找到这个商品"},
    "en": {"CONTAINS": "⛔ Contains your allergens", "MAY_CONTAIN": "⚠️ May contain your allergens",
           "NOT_LISTED": "✅ None of your allergens listed", "UNKNOWN": "❔ Can't tell", "NOT_FOUND": "🔍 Product not found"},
}
TEXT = {
    "zh": {"ask": "这个我能吃吗？", "thinking": "正在查…", "how": "查证过程", "alts": "可以换成", "error": "出错了",
           "steps": "没能在步数限制内完成，换个问法再试一次？", "approved": "好的，已经更新你的档案。",
           "rejected": "好的，档案保持不变。", "change": "要修改你的档案", "approve": "✅ 批准", "reject": "拒绝"},
    "en": {"ask": "Can I eat this?", "thinking": "Checking…", "how": "How I checked", "alts": "Alternatives",
           "error": "Something went wrong", "steps": "I couldn't finish within the step limit. Try asking another way?",
           "approved": "Done, your profile is updated.", "rejected": "OK, your profile is unchanged.",
           "change": "Change your profile", "approve": "✅ Approve", "reject": "Reject"},
}
EXAMPLES = [
    {"text": "0016000264694 这个格兰诺拉棒我能吃吗？", "display_text": "0016000264694 这个格兰诺拉棒我能吃吗？"},
    {"text": "Is Nutella 3017620425035 OK for me?", "display_text": "Is Nutella 3017620425035 OK for me?"},
    {"text": "E322 是什么？", "display_text": "E322 是什么？"},
]
WELCOME = """## 🥜 LabelLens
拍一张条码或配料表，或者直接输入条码提问。
Snap a barcode or an ingredient label, or type a barcode and ask."""
RESCAN_AFTER_S = 15      # live scan: the same barcode triggers again only after this many seconds
BACK_CAMERA = gr.WebcamOptions(mirror=False, constraints={"video": {"facingMode": "environment"}})
THEME = gr.themes.Soft(primary_hue="emerald", neutral_hue="slate", radius_size="lg",
                       font=[gr.themes.GoogleFont("Inter"), "PingFang SC", "system-ui", "sans-serif"])
CSS = """
.gradio-container { max-width: 860px !important; margin: 0 auto !important; }
#chat, #chat.pending, #chat.generating { border: none !important; box-shadow: none !important; }
#composer { border-radius: 22px; }
#chat .message-row { margin-bottom: 4px; }
footer { display: none !important; }
@media (max-width: 640px) {
  .gradio-container { padding: 6px 10px !important; }
  #chat { height: calc(100dvh - 170px) !important; }
}
"""


def source():
    return off.SnapshotOFF() if os.environ.get("LABELLENS_OFF") == "snapshot" else off.LiveOFF()


CLIENT = None   # injected by tests; None = build an OpenAI client from env vars


def new_state(allergens, language, variant, client=None):
    """Per-browser state. Created on the first message: gr.State deep-copies its initial value,
    and the API client cannot be copied."""
    profile = {"allergens": sorted(allergens or []), "language": language}
    return {"session": ll.new_session(profile, variant, client=client or CLIENT, source=source()), "variant": variant}


def _t(state_or_lang, key):
    lang = state_or_lang if isinstance(state_or_lang, str) else state_or_lang["session"].profile.get("language", "zh")
    return TEXT.get(lang, TEXT["en"])[key]


def trace_md(trace):
    out = []
    for s in trace:
        k = s["kind"]
        if k == "model":
            out.append(f"🧠 model call · {s['s']} s · {s['tokens_in']}→{s['tokens_out']} tokens")
        elif k == "plan":
            out.append("🗺️ plan: " + " → ".join(p["tool"] for p in s["steps"]))
        elif k == "replan":
            out.append(f"🔁 replan: {'; '.join(s['reasons'])[:200]}")
        elif k == "tool":
            flag = " ❌" if s.get("error") else ""
            out.append(f"🔧 `{s['name']}`{flag} `{s['args'][:120]}`\n   ↳ {s['output'][:240]}")
            if s.get("verifier"):
                out.append(f"🛡️ verifier rejected: {'; '.join(s['verifier'])[:240]}")
            if s.get("verifier_override"):
                out.append("🛡️ verifier overrode the answer with verified fields")
        elif k in ("max_steps", "budget"):
            out.append(f"⛔ stopped: {k}")
    return "\n\n".join(out) or "_No tool calls._"


def stats_md(sess, seconds):
    m = sess.meter
    return (f"{m.calls} model calls · {m.tokens_in + m.tokens_out:,} tokens · "
            f"${cost_usd(sess.backend.model, m.tokens_in, m.tokens_out):.4f} · {seconds:.1f} s")


def product_name(sess, trace, code):
    """Name of the looked-up product: from the lookup_product output, else the local snapshot."""
    for s in trace:
        if s.get("kind") == "tool" and s.get("name") == "lookup_product":
            try:
                name = json.loads(s["output"]).get("product_name")
                if name:
                    return name
            except (ValueError, AttributeError):
                pass
    return (sess.source.products.get(code) or {}).get("product_name") if code else None


def pending_text(sess):
    ch = sess.pending_change
    parts = []
    if ch["add_allergens"]:
        parts.append("+ " + ", ".join(LABELS.get(a, a) for a in ch["add_allergens"]))
    if ch["remove_allergens"]:
        parts.append("− " + ", ".join(LABELS.get(a, a) for a in ch["remove_allergens"]))
    if ch.get("language"):
        parts.append(f"language → {ch['language']}")
    return "; ".join(parts)


def answer_messages(sess, final, trace, seconds):
    """The assistant's turn: a collapsed 'how I checked' bubble, then the answer."""
    how = {"role": "assistant", "content": stats_md(sess, seconds) + "\n\n" + trace_md(trace),
           "metadata": {"title": _t(sess.profile["language"], "how"), "status": "done", "duration": seconds}}
    lang = sess.profile.get("language", "zh")
    if final is None:
        return [how, {"role": "assistant", "content": _t(lang, "steps")}]
    head = VERDICT.get(lang, VERDICT["en"]).get(final["verdict"], final["verdict"])
    name = product_name(sess, trace, final.get("barcode"))
    sub = " · ".join(x for x in (name, final.get("barcode")) if x)
    text = f"**{head}**" + (f"\n<sub>{sub}</sub>" if sub else "") + f"\n\n{final['answer']}"
    if final.get("alternatives"):
        alts = [f"- {sess.source.products.get(c, {}).get('product_name', c)} · `{c}`" for c in final["alternatives"]]
        text += f"\n\n**{_t(lang, 'alts')}**\n" + "\n".join(alts)
    msg = {"role": "assistant", "content": text}
    if sess.pending_change:
        msg["content"] += f"\n\n**{_t(lang, 'change')}:** {pending_text(sess)}"
        msg["options"] = [{"value": "approve", "label": _t(lang, "approve")},
                          {"value": "reject", "label": _t(lang, "reject")}]
    return [how, msg]


def user_message(text, paths):
    content = [{"path": p} for p in paths] + ([text] if text else [])
    return {"role": "user", "content": content if len(content) != 1 else content[0]}


def respond(text, images, history, state, allergens=None, language="zh", variant="D"):
    """Run one turn. Returns (history, state). Also used by tests."""
    if state is None:
        state = new_state(allergens, language, variant)
    sess = state["session"]
    paths = [f if isinstance(f, str) else (f.get("path") if isinstance(f, dict) else f.name) for f in (images or [])]
    text = (text or "").strip()
    history = list(history or []) + [user_message(text, paths)]
    t0 = time.time()
    try:
        final, trace = sess.ask(text or _t(sess.profile["language"], "ask"), images=paths)
    except Exception as e:  # network / key problems: show them in the chat instead of crashing
        return history + [{"role": "assistant", "content": f"**{_t(language, 'error')}:** {e}"}], state
    return history + answer_messages(sess, final, trace, time.time() - t0), state


def _thinking(lang):
    return {"role": "assistant", "content": "", "metadata": {"title": TEXT.get(lang, TEXT["en"])["thinking"],
                                                              "status": "pending"}}


def chat(box, history, state, allergens, language, variant):
    """Message box submit: show the user's message at once, then the answer."""
    box = box or {}
    text, files = (box.get("text") or "").strip(), box.get("files") or []
    if not text and not files:
        yield history, gr.update(), state
        return
    paths = [f if isinstance(f, str) else f.get("path") for f in files]
    yield history + [user_message(text, paths), _thinking(language)], gr.update(value=None, interactive=False), state
    history, state = respond(text, paths, history, state, allergens, language, variant)
    yield history, gr.update(value=None, interactive=True), state


def ask_example(evt: gr.SelectData, history, state, allergens, language, variant):
    yield from chat({"text": evt.value["text"]}, history, state, allergens, language, variant)


def choose_option(evt: gr.SelectData, history, state):
    """Approve / Reject buttons under a profile-change request."""
    history = [dict(m) for m in history]
    for m in reversed(history):       # the buttons are used once
        if m.get("options"):
            m.pop("options")
            break
    if state is None or not state["session"].pending_change:
        return history, state, gr.update(), gr.update()
    sess = state["session"]
    if evt.value == "approve":
        sess.approve_pending()
        reply = _t(state, "approved")
    else:
        sess.reject_pending()
        reply = _t(state, "rejected")
    p = sess.profile
    history.append({"role": "assistant", "content": reply})
    return history, state, gr.update(value=p["allergens"]), gr.update(value=p["language"])


def scan_frame(frame, last):
    """Live scan: decode one webcam frame. Returns (barcode to ask about or update(), last-seen state)."""
    if frame is None:
        return gr.update(), last
    try:
        import zxingcpp
        found = [off.normalize_barcode(r.text) for r in zxingcpp.read_barcodes(frame)]
    except Exception:
        return gr.update(), last
    code = next((c for c in found if c), None)
    now = time.time()
    if not code or (last and last[0] == code and now - last[1] < RESCAN_AFTER_S):
        return gr.update(), last
    return code, (code, now)


def ask_scanned(code, history, state, allergens, language, variant):
    if not code:
        yield history, gr.update(), state
        return
    yield from chat({"text": f"{code} {_t(language, 'ask')}"}, history, state, allergens, language, variant)


def reset():
    return None, []


def build(client=None):
    global CLIENT
    CLIENT = client
    with gr.Blocks(title="LabelLens", fill_height=True) as demo:
        state = gr.State(None)
        with gr.Sidebar(label="Profile", open=False, width=300):
            gr.Markdown("### 我的档案 · My profile\n<sub>Private: only this conversation uses it.</sub>")
            allergens = gr.CheckboxGroup(CHOICES, value=["en:peanuts", "en:milk"], label="过敏原 Allergens")
            language = gr.Radio([("中文", "zh"), ("English", "en")], value="zh", label="回答语言 Answer language")
            new = gr.Button("＋ 新对话 New chat", variant="secondary")
            with gr.Accordion("Developer", open=False):
                variant = gr.Dropdown([("D: plan + verifier", "D"), ("B: ReAct + verifier", "B"),
                                       ("C: plan, no verifier", "C"), ("A: ReAct, no verifier", "A")],
                                      value="D", label="Agent variant")
            gr.Markdown("<sub>Changing the profile starts a new chat. Data: Open Food Facts (ODbL).</sub>")

        chatbot = gr.Chatbot(elem_id="chat", show_label=False, placeholder=WELCOME, examples=EXAMPLES,
                             scale=1, height="72vh", layout="bubble", feedback_options=None, buttons=["copy"])
        box = gr.MultimodalTextbox(elem_id="composer", show_label=False, file_types=["image"], file_count="multiple",
                                   sources=["upload"], autofocus=True,
                                   placeholder="问点什么，或点 📎 拍照 · Ask or snap")
        with gr.Accordion("📷 实时扫码 Live barcode scan", open=False):
            live = gr.Image(sources=["webcam"], streaming=True, type="numpy", show_label=False,
                            webcam_options=BACK_CAMERA, height=300)
            scanned = gr.Textbox(label="Last scanned barcode", interactive=False)
            last_seen = gr.State(None)

        profile = [allergens, language, variant]
        box.submit(chat, [box, chatbot, state, *profile], [chatbot, box, state], show_progress="hidden")
        chatbot.example_select(ask_example, [chatbot, state, *profile], [chatbot, box, state],
                               show_progress="hidden")
        chatbot.option_select(choose_option, [chatbot, state], [chatbot, state, allergens, language])
        live.stream(scan_frame, [live, last_seen], [scanned, last_seen], stream_every=0.5, time_limit=600,
                    show_progress="hidden")
        scanned.change(ask_scanned, [scanned, chatbot, state, *profile], [chatbot, box, state],
                       show_progress="hidden")
        for comp in profile:              # .input: user edits only, not the updates from approvals
            comp.input(reset, None, [state, chatbot])
        new.click(reset, None, [state, chatbot])
        chatbot.clear(reset, None, [state, chatbot])
    return demo


if __name__ == "__main__":
    # None lets Gradio use GRADIO_SERVER_NAME/PORT, which Hugging Face Spaces sets; locally 127.0.0.1:7860
    port = os.environ.get("PORT")
    build().launch(server_name=os.environ.get("HOST"), server_port=int(port) if port else None,
                   share=os.environ.get("LABELLENS_SHARE") == "1", theme=THEME, css=CSS)
