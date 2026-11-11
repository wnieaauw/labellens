"""LabelLens web app (Gradio): a chat where you send text and photos and the agent answers.

    OPENAI_API_KEY=... python app.py            # http://127.0.0.1:7860
    LABELLENS_OFF=snapshot python app.py        # use the frozen snapshot instead of the live OFF API
    LABELLENS_SHARE=1 python app.py             # public https link, to use the phone camera

Photos go through the attach button of the message box (on a phone it offers the camera).
Each answer carries a collapsible "how I checked" bubble with the tool trace, and profile
changes the agent asks for show Approve / Reject buttons in the chat. The sidebar holds the
private profile. The scan button left of the message box opens a full-screen camera that decodes
barcodes in the browser and sends the first hit as a question. Browsers only allow the camera on
https or localhost.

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
WELCOME = """<div class="ll-hello">
<div class="ll-hello-title">今天想查点什么？</div>
<div class="ll-hello-sub">扫条码、拍配料表，或直接输入条码提问<br>Scan a barcode, snap a label, or just ask</div>
</div>"""
THEME = gr.themes.Soft(primary_hue="emerald", neutral_hue="slate", radius_size="lg",
                       font=[gr.themes.GoogleFont("Inter"), "PingFang SC", "system-ui", "sans-serif"])

# Barcode scanner: a button next to the message box opens a full-screen camera. Decoding runs in the
# browser (native BarcodeDetector, else the ZXing WebAssembly ponyfill, which iOS Safari needs), so
# no frames are uploaded. On a hit the camera closes and the barcode is sent to the chat as a question.
SCAN_LIB = "https://cdn.jsdelivr.net/npm/barcode-detector@3.2.2/dist/es/ponyfill.js"
SCAN_BUTTON = """<button class="ll-scan-btn" type="button" title="扫码 Scan a barcode" aria-label="Scan a barcode">
<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2"
 stroke-linecap="round"><path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2"/>
<path d="M7 8v8M10 8v8M13 8v8M17 8v8"/></svg></button>"""
SCAN_JS = """
const LIB = "%s", FORMATS = ["ean_13", "ean_8", "upc_a", "upc_e"];
let detector = null;
async function getDetector() {
  if (!detector) detector = (async () => {
    if ("BarcodeDetector" in window) {
      try {
        const ok = await window.BarcodeDetector.getSupportedFormats();
        if (FORMATS.every(f => ok.includes(f))) return new window.BarcodeDetector({formats: FORMATS});
      } catch (e) {}
    }
    const m = await import(LIB);
    return new m.BarcodeDetector({formats: FORMATS});
  })();
  return detector;
}
async function openScanner() {
  getDetector().catch(() => {});
  const ov = document.createElement("div");
  ov.className = "ll-scan";
  ov.innerHTML = '<video playsinline muted autoplay></video><div class="ll-frame"><i></i></div>' +
    '<div class="ll-hint">把条码放进框里 · Fit the barcode in the frame</div>' +
    '<button class="ll-close" type="button" aria-label="Close">✕</button>';
  document.body.appendChild(ov);
  const video = ov.querySelector("video"), hint = ov.querySelector(".ll-hint");
  let stream = null, done = false;
  const close = () => {
    done = true;
    if (stream) stream.getTracks().forEach(t => t.stop());
    ov.remove();
    document.removeEventListener("keydown", onKey);
  };
  const onKey = e => { if (e.key === "Escape") close(); };
  document.addEventListener("keydown", onKey);
  ov.querySelector(".ll-close").onclick = close;
  try {
    stream = await navigator.mediaDevices.getUserMedia(
      {audio: false, video: {facingMode: "environment", width: {ideal: 1920}, height: {ideal: 1080}}});
  } catch (e) {
    hint.textContent = window.isSecureContext ? "打不开相机 · Camera unavailable (" + e.name + ")"
                                              : "相机需要 https 链接 · The camera needs an https link";
    return;
  }
  if (done) { stream.getTracks().forEach(t => t.stop()); return; }
  video.srcObject = stream;
  try { await video.play(); } catch (e) {}
  let det;
  try { det = await getDetector(); } catch (e) { hint.textContent = "扫码组件加载失败 · Scanner failed to load"; return; }
  const tick = async () => {
    if (done) return;
    try {
      if (video.readyState >= 2) {
        const hit = (await det.detect(video)).find(b => /^[0-9]{8,14}$/.test(b.rawValue));
        if (hit) {
          if (navigator.vibrate) navigator.vibrate(60);
          close();
          props.value = hit.rawValue;
          trigger("submit");
          return;
        }
      }
    } catch (e) {}
    setTimeout(tick, 120);
  };
  tick();
}
element.addEventListener("click", e => { if (e.target.closest(".ll-scan-btn")) openScanner(); });
""" % SCAN_LIB
CSS = """
/* Layout and look follow mobile chat apps: full-bleed page, slim top bar, plain assistant text,
   tinted user bubbles, one rounded composer card at the bottom. */
:root { --ll-bg: #faf9f5; --ll-text: #1f1e1d; --ll-muted: #73726c; --ll-user: #f0eee6; --ll-card: #ffffff;
        --ll-border: #e5e2d9; --ll-accent: #2f6f4f; --ll-accent-text: #ffffff; --ll-hover: #f0eee6; }
.dark { --ll-bg: #262624; --ll-text: #eceae4; --ll-muted: #a3a29c; --ll-user: #3a3935; --ll-card: #30302e;
        --ll-border: #45443f; --ll-accent: #5fae86; --ll-accent-text: #10241a; --ll-hover: #3a3935; }
body, gradio-app, .gradio-container { background: var(--ll-bg) !important; }
.gradio-container { width: 100% !important; max-width: 780px !important; margin: 0 auto !important; padding: 0 !important; }
.gradio-container > .main { padding: 0 !important; }
.gradio-container .contain, .gradio-container .contain > .column { gap: 0 !important; padding: 0 !important; }
.gradio-container .contain > .column { height: 100dvh; min-height: 0 !important; }
footer { display: none !important; }

/* top bar; Gradio's sidebar toggle is restyled as its menu button */
#top { flex: 0 0 52px !important; height: 52px; min-height: 0 !important; z-index: 20; background: var(--ll-bg) !important;
  border: none !important; box-shadow: none !important; }
#top > div, #top .prose { padding: 0 !important; margin: 0 !important; }
.ll-top { height: 52px; display: flex; align-items: center; justify-content: center; position: relative;
  color: var(--ll-text); }
.ll-title { font-weight: 600; font-size: 16px; letter-spacing: .1px; }
.ll-new { position: absolute; right: 8px; top: 6px; width: 40px; height: 40px; border: none !important;
  border-radius: 12px; background: transparent !important; box-shadow: none !important; color: var(--ll-text);
  display: grid; place-items: center; cursor: pointer; padding: 0 !important; }
.ll-new:hover, button[aria-label="Toggle Sidebar"]:hover { background: var(--ll-hover) !important; }
button[aria-label="Toggle Sidebar"] { position: absolute !important; top: 6px !important; left: auto !important;
  right: -48px !important;
  width: 40px !important; height: 40px !important; border: none !important; border-radius: 12px !important;
  background: transparent !important; box-shadow: none !important; z-index: 30 !important; }
.sidebar.open button[aria-label="Toggle Sidebar"] { right: 8px !important; }
.sidebar { background: var(--ll-bg) !important; color: var(--ll-text);
  --block-background-fill: transparent; --block-border-width: 0px; --block-shadow: none;
  --block-title-background-fill: transparent; --block-title-text-color: var(--ll-muted); --block-title-padding: 0;
  --block-label-background-fill: transparent; --block-label-text-color: var(--ll-muted);
  --checkbox-label-background-fill: var(--ll-card); --checkbox-label-background-fill-hover: var(--ll-hover);
  --checkbox-label-background-fill-selected: var(--ll-accent); --checkbox-label-text-color-selected: var(--ll-accent-text);
  --checkbox-label-border-color: var(--ll-border); --checkbox-label-border-width: 1px; --checkbox-label-shadow: none;
  --checkbox-background-color-selected: var(--ll-accent); --checkbox-border-color-selected: var(--ll-accent);
  --button-secondary-background-fill: var(--ll-card); --button-secondary-background-fill-hover: var(--ll-hover);
  --button-secondary-border-color: var(--ll-border); --button-secondary-text-color: var(--ll-text); --button-shadow: none; }
.sidebar .sidebar-content { padding-top: 56px !important; }
.sidebar .form, .sidebar .block { background: transparent !important; border: none !important; box-shadow: none !important; }
button[aria-label="Toggle Sidebar"] > * { display: none !important; }
button[aria-label="Toggle Sidebar"]::before { content: ""; width: 20px; height: 20px; margin: auto; display: block;
  background: var(--ll-text); -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round'%3E%3Cpath d='M4 7h16M4 12h16M4 17h10'/%3E%3C/svg%3E") center / contain no-repeat;
  mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round'%3E%3Cpath d='M4 7h16M4 12h16M4 17h10'/%3E%3C/svg%3E") center / contain no-repeat; }

/* conversation */
#chat { flex: 1 1 0 !important; height: auto !important; min-height: 0 !important; background: transparent !important;
  border: none !important; box-shadow: none !important; }
#chat .bubble-wrap { background: transparent !important; padding: 8px 16px 24px !important; }
#chat .top-panel { display: none !important; }
#chat .message-row { margin: 10px 0 !important; padding: 0 !important; }
#chat .message { font-size: 16px !important; line-height: 1.65 !important; color: var(--ll-text) !important; }
#chat .message.user { background: var(--ll-user) !important; border: none !important; border-radius: 20px !important;
  padding: 9px 15px !important; max-width: 82% !important; box-shadow: none !important; }
#chat .message.bot { background: transparent !important; border: none !important; box-shadow: none !important;
  padding: 0 !important; max-width: 100% !important; width: 100% !important; }
#chat .message.bot .message-content, #chat .message.bot .prose { padding: 0 !important; }
#chat .message-buttons-right, #chat .wrapper > .icon-button-wrapper { display: none !important; }
#chat .icon-button-wrapper, #chat .icon-button-wrapper button, #chat [class*="message-buttons"] button {
  background: transparent !important; border: none !important; box-shadow: none !important; color: var(--ll-muted) !important; }
#chat .thought-group { background: transparent !important; border: none !important; padding: 0 !important;
  margin: 0 0 6px !important; box-shadow: none !important; }
#chat .thought-group .title { color: var(--ll-muted) !important; font-size: 13.5px !important; padding: 2px 0 !important; }
#chat .thought-group .content, #chat .thought-group .message-content { font-size: 13px !important;
  color: var(--ll-muted) !important; border-left: 2px solid var(--ll-border); padding-left: 10px !important; }
#chat .prose p { margin: 0 0 .6em !important; }
#chat .prose sub { color: var(--ll-muted); font-size: 13px; }

/* empty state */
.ll-hello { text-align: center; padding: 18vh 24px 12px; color: var(--ll-text); }
.ll-hello-title { font-family: "Songti SC", "Noto Serif SC", Georgia, serif; font-size: 28px; line-height: 1.3; }
.ll-hello-sub { margin-top: 10px; color: var(--ll-muted); font-size: 14px; line-height: 1.6; }
#chat .placeholder-content, #chat .placeholder { background: transparent !important; }
#chat .examples { gap: 8px !important; padding: 0 16px !important; justify-content: center; }
#chat .example { background: var(--ll-card) !important; border: 1px solid var(--ll-border) !important;
  border-radius: 14px !important; box-shadow: none !important; padding: 10px 14px !important; }
#chat .example:hover { background: var(--ll-hover) !important; }
#chat .example-display-text, #chat .example * { color: var(--ll-text) !important; font-size: 14px !important; }

/* composer: one card holding scan, attach, text and send */
#composer-row { flex: 0 0 auto !important; width: auto !important; box-sizing: border-box;
  margin: 4px 12px calc(env(safe-area-inset-bottom) + 12px) !important; padding: 4px 6px 4px 6px !important;
  background: var(--ll-card) !important; border: 1px solid var(--ll-border) !important; border-radius: 26px !important;
  box-shadow: 0 2px 12px rgba(0, 0, 0, .05) !important; align-items: center; gap: 2px !important; flex-wrap: nowrap !important; }
#scan { flex: 0 0 40px !important; width: 40px !important; min-width: 0 !important; margin: 0 !important; }
#scan, #scan > div { padding: 0 !important; background: transparent !important; border: none !important; }
.ll-scan-btn { width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; cursor: pointer;
  border: none !important; background: transparent !important; box-shadow: none !important; padding: 0 !important;
  color: var(--ll-text); }
.ll-scan-btn:hover { background: var(--ll-hover); }
#composer-row > .form, #composer-row .form { border: none !important; background: transparent !important;
  box-shadow: none !important; min-width: 0 !important; }
#composer, #composer * { background: transparent; }
#composer { border: none !important; box-shadow: none !important; padding: 0 !important; min-height: 0 !important; }
#composer .full-container, #composer .input-container, #composer .input-wrapper, #composer .input-row {
  padding: 0 !important; margin: 0 !important; min-height: 0 !important; gap: 2px !important; }
#composer textarea { font-size: 16px !important; color: var(--ll-text) !important; padding: 9px 4px !important;
  line-height: 1.4 !important; }
#composer textarea::placeholder { color: var(--ll-muted) !important; }
#composer .upload-button { color: var(--ll-text) !important; border: none !important; }
#composer .submit-button { background: var(--ll-accent) !important; color: var(--ll-accent-text) !important;
  border-radius: 50% !important; width: 36px !important; height: 36px !important; border: none !important; }
#composer .submit-button:disabled { opacity: .35; }

/* full-screen scanner */
.ll-scan { position: fixed; inset: 0; z-index: 10000; background: #000; display: flex;
  align-items: center; justify-content: center; }
.ll-scan video { width: 100%; height: 100%; object-fit: cover; }
.ll-frame { position: absolute; width: min(80vw, 440px); height: min(42vw, 220px); border-radius: 18px;
  border: 3px solid rgba(255,255,255,.95); box-shadow: 0 0 0 100vmax rgba(0,0,0,.5); overflow: hidden; }
.ll-frame i { position: absolute; left: 6%; right: 6%; height: 2px; background: #6ee7b7;
  box-shadow: 0 0 12px #6ee7b7; animation: ll-sweep 1.8s ease-in-out infinite alternate; }
@keyframes ll-sweep { from { top: 10%; } to { top: 88%; } }
.ll-hint { position: absolute; bottom: calc(env(safe-area-inset-bottom) + 72px); left: 24px; right: 24px;
  color: #fff; font-size: 15px; text-align: center; }
.ll-close { position: absolute; top: calc(env(safe-area-inset-top) + 16px); right: 16px; width: 44px; height: 44px;
  border-radius: 50%; border: none; background: rgba(255,255,255,.18); color: #fff; font-size: 20px; cursor: pointer; }
"""
# viewport-fit=cover lets the layout use the iPhone safe areas; the 16px inputs avoid iOS focus zoom
HEAD = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
TOP_BAR = """<div class="ll-top"><span class="ll-title">LabelLens</span>
<button class="ll-new" type="button" title="新对话 New chat" aria-label="New chat">
<svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
 stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg></button></div>"""
TOP_JS = 'element.addEventListener("click", e => { if (e.target.closest(".ll-new")) trigger("click"); });'
LAUNCH = {"theme": THEME, "css": CSS, "head": HEAD}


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


def ask_scanned(code, history, state, allergens, language, variant):
    """A barcode from the in-browser scanner: ask about it like a typed question."""
    code = off.normalize_barcode(str(code or ""))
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

        top = gr.HTML("", html_template=TOP_BAR, js_on_load=TOP_JS, elem_id="top", container=False, padding=False)
        chatbot = gr.Chatbot(elem_id="chat", show_label=False, placeholder=WELCOME, examples=EXAMPLES,
                             scale=1, layout="bubble", feedback_options=None, buttons=["copy"], container=False)
        with gr.Row(elem_id="composer-row", equal_height=False):
            scan = gr.HTML("", html_template=SCAN_BUTTON, js_on_load=SCAN_JS, elem_id="scan",
                           container=False, padding=False, min_width=40, scale=0)
            box = gr.MultimodalTextbox(elem_id="composer", show_label=False, file_types=["image"],
                                       file_count="multiple", sources=["upload"], scale=1, container=False,
                                       placeholder="问点什么… Ask anything")

        profile = [allergens, language, variant]
        box.submit(chat, [box, chatbot, state, *profile], [chatbot, box, state], show_progress="hidden")
        chatbot.example_select(ask_example, [chatbot, state, *profile], [chatbot, box, state],
                               show_progress="hidden")
        chatbot.option_select(choose_option, [chatbot, state], [chatbot, state, allergens, language])
        scan.submit(ask_scanned, [scan, chatbot, state, *profile], [chatbot, box, state], show_progress="hidden")
        for comp in profile:              # .input: user edits only, not the updates from approvals
            comp.input(reset, None, [state, chatbot])
        new.click(reset, None, [state, chatbot])
        top.click(reset, None, [state, chatbot])
        chatbot.clear(reset, None, [state, chatbot])
    return demo


if __name__ == "__main__":
    # None lets Gradio use GRADIO_SERVER_NAME/PORT, which Hugging Face Spaces sets; locally 127.0.0.1:7860
    port = os.environ.get("PORT")
    build().launch(server_name=os.environ.get("HOST"), server_port=int(port) if port else None,
                   share=os.environ.get("LABELLENS_SHARE") == "1", **LAUNCH)
