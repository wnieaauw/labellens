"""LabelLens web app (Gradio): chat, barcode or label photos, profile, approvals, live tool trace.

    OPENAI_API_KEY=... python app.py            # http://127.0.0.1:7860
    LABELLENS_OFF=snapshot python app.py        # use the frozen snapshot instead of the live OFF API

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
VERDICT_BADGE = {"CONTAINS": "⛔ CONTAINS", "MAY_CONTAIN": "⚠️ MAY CONTAIN", "NOT_LISTED": "✅ NOT LISTED",
                 "UNKNOWN": "❔ UNKNOWN", "NOT_FOUND": "🔍 NOT FOUND"}
EXAMPLES = [
    "0016000264694 这个格兰诺拉棒我能吃吗？",
    "帮我找一个同类、Nutri-Score 不更差、我能吃的替代品。",
    "What is E322 in this bar?",
    "Is Nutella 3017620425035 OK for me?",
]


def source():
    return off.SnapshotOFF() if os.environ.get("LABELLENS_OFF") == "snapshot" else off.LiveOFF()


CLIENT = None   # injected by tests; None = build an OpenAI client from env vars


def new_state(allergens, language, variant, client=None):
    """Per-browser state. Created on the first message: gr.State deep-copies its initial value,
    and the API client cannot be copied."""
    profile = {"allergens": sorted(allergens or []), "language": language}
    return {"session": ll.new_session(profile, variant, client=client or CLIENT, source=source()), "variant": variant}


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
    return "\n\n".join(out) or "_No tool calls yet._"


def stats_md(sess, seconds):
    m = sess.meter
    return (f"Model calls: **{m.calls}** · tokens: **{m.tokens_in + m.tokens_out:,}** · "
            f"cost: **${cost_usd(sess.backend.model, m.tokens_in, m.tokens_out):.4f}** · "
            f"OFF reads: **{m.off_reads}** · last turn: **{seconds:.1f} s**")


def pending_md(sess):
    ch = sess.pending_change if sess else None
    if not ch:
        return "_No profile change waiting._", gr.update(visible=False), gr.update(visible=False)
    parts = []
    if ch["add_allergens"]:
        parts.append("add " + ", ".join(LABELS.get(a, a) for a in ch["add_allergens"]))
    if ch["remove_allergens"]:
        parts.append("remove " + ", ".join(LABELS.get(a, a) for a in ch["remove_allergens"]))
    if ch.get("language"):
        parts.append(f"language → {ch['language']}")
    return (f"**The assistant asks to change your profile:** {'; '.join(parts)}. Approve?",
            gr.update(visible=True), gr.update(visible=True))


def respond(message, images, history, state, allergens=None, language="zh", variant="D"):
    if state is None:
        state = new_state(allergens, language, variant)
    sess = state["session"]
    paths = [f if isinstance(f, str) else f.name for f in (images or [])]
    t0 = time.time()
    try:
        final, trace = sess.ask(message or "(photo attached)", images=paths)
    except Exception as e:  # network / key problems: show them instead of crashing
        history = history + [{"role": "user", "content": message},
                             {"role": "assistant", "content": f"Error: {e}"}]
        return history, "", None, state, f"Error: {e}", "", *pending_md(sess)
    if final is None:
        reply = "Sorry, I could not finish this request within the step limit."
    else:
        head = VERDICT_BADGE.get(final["verdict"], final["verdict"])
        if final.get("barcode"):
            head += f" · `{final['barcode']}`"
        reply = f"**{head}**\n\n{final['answer']}"
        if final.get("alternatives"):
            names = [f"{sess.source.products.get(c, {}).get('product_name', c)} (`{c}`)" for c in final["alternatives"]]
            reply += "\n\n**Alternatives:** " + "; ".join(names)
    shown = message + (f"  📷×{len(paths)}" if paths else "")
    history = history + [{"role": "user", "content": shown}, {"role": "assistant", "content": reply}]
    return (history, "", None, state, trace_md(trace), stats_md(sess, time.time() - t0), *pending_md(sess))


def approve(state):
    if state is None:
        return gr.update(), gr.update(), *pending_md(None)
    sess = state["session"]
    sess.approve_pending()
    p = sess.profile
    return (gr.update(value=p["allergens"]), gr.update(value=p["language"]), *pending_md(sess))


def reject(state):
    if state is None:
        return pending_md(None)
    state["session"].reject_pending()
    return pending_md(state["session"])


def reset(allergens, language, variant):
    return None, [], "_New conversation._", "", *pending_md(None)


def build(client=None):
    global CLIENT
    CLIENT = client
    with gr.Blocks(title="LabelLens") as demo:
        gr.Markdown("# LabelLens\nScan or type a barcode, or photograph a label. Verdicts come from "
                    "Open Food Facts and are checked by a rule-based verifier. 扫码或输入条码，用中文或英文提问。")
        state = gr.State(None)
        with gr.Row():
            with gr.Column(scale=3):
                chat = gr.Chatbot(height=480, label="Conversation")
                msg = gr.Textbox(placeholder="e.g. 0016000264694 这个能吃吗？ / Is 3017620425035 OK for me?",
                                 label="Message", lines=2)
                imgs = gr.File(file_count="multiple", file_types=["image"], label="Barcode or label photo (optional)")
                with gr.Row():
                    send = gr.Button("Send", variant="primary")
                    clear = gr.Button("New conversation")
                gr.Examples(EXAMPLES, inputs=msg)
            with gr.Column(scale=2):
                gr.Markdown("### Your profile (private)")
                allergens = gr.CheckboxGroup(CHOICES, value=["en:peanuts", "en:milk"], label="Allergens")
                language = gr.Radio([("中文", "zh"), ("English", "en")], value="zh", label="Answer language")
                variant = gr.Dropdown([("D: plan + verifier", "D"), ("B: ReAct + verifier", "B"),
                                       ("C: plan, no verifier", "C"), ("A: ReAct, no verifier", "A")],
                                      value="D", label="Agent variant")
                gr.Markdown("Changing the profile here starts a new conversation.")
                pending = gr.Markdown("_No profile change waiting._")
                with gr.Row():
                    ok = gr.Button("Approve change", visible=False, variant="primary")
                    no = gr.Button("Reject", visible=False)
                stats = gr.Markdown("")
                gr.Markdown("### Live tool trace")
                trace = gr.Markdown("_No tool calls yet._")

        outs = [chat, msg, imgs, state, trace, stats, pending, ok, no]
        ins = [msg, imgs, chat, state, allergens, language, variant]
        send.click(respond, ins, outs)
        msg.submit(respond, ins, outs)
        for comp in (allergens, language, variant):    # .input: user edits only, not approve() updates
            comp.input(reset, [allergens, language, variant], [state, chat, trace, stats, pending, ok, no])
        clear.click(reset, [allergens, language, variant], [state, chat, trace, stats, pending, ok, no])
        ok.click(approve, [state], [allergens, language, pending, ok, no])
        no.click(reject, [state], [pending, ok, no])
    return demo


if __name__ == "__main__":
    # None lets Gradio use GRADIO_SERVER_NAME/PORT, which Hugging Face Spaces sets; locally 127.0.0.1:7860
    port = os.environ.get("PORT")
    build().launch(server_name=os.environ.get("HOST"), server_port=int(port) if port else None)
