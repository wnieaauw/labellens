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

Design (for a safety demo; see DESIGN.md): the verdict is the most visible thing on screen and is
coded three ways (colour, icon, words), so it is never conveyed by colour alone (WCAG 1.4.1).
"None of your allergens listed" is neutral blue, not green: it is not a guarantee. Every answer says
where it comes from (Open Food Facts record, checked by the rule) and shows the steps on request
(Microsoft HAX G11 "make clear why the system did what it did"). The profile being checked is always
visible above the chat (Nielsen: visibility of system status), and demo personas switch it in one tap.

Every request is logged as one trace (telemetry.py: OpenTelemetry GenAI span names) with the
thumbs up / down the user gives; `python monitor.py` turns the log into signals and new tasks.
Usage limits protect a public demo: a daily token budget, turns per chat, message length, images.
"""
import html
import json
import os
import time
import uuid

import gradio as gr

import labellens as ll
import off
import telemetry
from agent import AllergenTag
from llm import cost_usd

LIMITS = telemetry.Limits()

ALLERGENS = list(AllergenTag.__args__)
LABELS = {"en:peanuts": "Peanuts 花生", "en:nuts": "Tree nuts 坚果", "en:milk": "Milk 牛奶", "en:eggs": "Eggs 鸡蛋",
          "en:gluten": "Gluten 麸质", "en:soybeans": "Soy 大豆", "en:sesame-seeds": "Sesame 芝麻", "en:fish": "Fish 鱼",
          "en:crustaceans": "Crustaceans 甲壳类", "en:molluscs": "Molluscs 软体动物", "en:celery": "Celery 芹菜",
          "en:mustard": "Mustard 芥末", "en:lupin": "Lupin 羽扇豆",
          "en:sulphur-dioxide-and-sulphites": "Sulphites 亚硫酸盐"}
VERDICT = {      # (icon, headline, one-line meaning)
    "zh": {"CONTAINS": ("⛔", "含有你的过敏原", "请不要食用"),
           "MAY_CONTAIN": ("⚠️", "可能含有你的过敏原", "有交叉接触风险，不能视为安全"),
           "NOT_LISTED": ("ℹ️", "没有列出你的过敏原", "未列出不等于保证安全，过敏严重时请再看包装"),
           "UNKNOWN": ("❔", "无法确定", "这个商品没有过敏原数据，请直接看包装"),
           "NOT_FOUND": ("🔍", "没有找到这个商品", "可以拍一张配料表或包装背面")},
    "en": {"CONTAINS": ("⛔", "Contains your allergens", "Don't eat it"),
           "MAY_CONTAIN": ("⚠️", "May contain your allergens", "Cross-contact risk: don't treat it as safe"),
           "NOT_LISTED": ("ℹ️", "None of your allergens listed", "Not a guarantee: check the pack if your allergy is severe"),
           "UNKNOWN": ("❔", "Can't tell", "No allergen data for this product: check the pack"),
           "NOT_FOUND": ("🔍", "Product not found", "Try a photo of the ingredients or the back of the pack")},
}
NUTRI = "abcde"
NOVA = {"zh": {1: "未加工", 2: "加工配料", 3: "加工食品", 4: "超加工"},
        "en": {1: "unprocessed", 2: "culinary ingredient", 3: "processed", 4: "ultra-processed"}}
PERSONAS = {   # demo users from the proposal and the benchmark
    "mei": ("Mei · 花生 牛奶 · 中文", ["en:peanuts", "en:milk"], "zh"),
    "jo": ("Jo · peanuts · English", ["en:peanuts"], "en"),
    "kim": ("Kim · eggs, milk · English", ["en:eggs", "en:milk"], "en"),
    "lin": ("Lin · 坚果 芝麻 · 中文", ["en:nuts", "en:sesame-seeds"], "zh"),
}
TEXT = {
    "zh": {"ask": "这个我能吃吗？", "thinking": "正在查…", "how": "查证过程", "alts": "可以换成", "error": "出错了",
           "steps": "没能在步数限制内完成，换个问法再试一次？", "approved": "好的，已经更新你的档案。",
           "rejected": "好的，档案保持不变。", "change": "要修改你的档案", "approve": "✅ 批准", "reject": "拒绝",
           "checking": "正在检查", "none": "未设置过敏原", "answers": "中文回答", "edit": "修改",
           "verified": "已按 Open Food Facts 记录核验", "verified_label": "已按包装照片上的过敏原声明核验",
           "unverified": "未经核验（开发用变体）", "record": "查看记录", "contains_tag": "含有", "may_tag": "可能含有",
           "calls": "次模型调用", "tools": "次工具调用",
           "daily_budget": "今天的演示额度已经用完了，请明天再试。", "message_too_long": "消息太长了，请缩短到 2000 字以内。",
           "too_many_images": "一次最多发 3 张图片。", "too_many_turns": "这个对话已经很长了，请点“新对话”重新开始。",
           "expired": "这个课程演示已经结束，不再回答问题。代码和实验结果见 https://github.com/wnieaauw/labellens 。",
           "model_call": "模型调用", "plan": "计划", "replan": "重新规划", "verifier_rejected": "校验器驳回",
           "verifier_overrode": "校验器用核验过的字段改写了回答", "stopped": "已停止", "no_tools": "_没有工具调用。_",
           "this_turn": "本轮", "sec": "秒", "lang_change": "回答语言"},
    "en": {"ask": "Can I eat this?", "thinking": "Checking…", "how": "How I checked", "alts": "Alternatives",
           "error": "Something went wrong", "steps": "I couldn't finish within the step limit. Try asking another way?",
           "approved": "Done, your profile is updated.", "rejected": "OK, your profile is unchanged.",
           "change": "Change your profile", "approve": "✅ Approve", "reject": "Reject",
           "checking": "Checking for", "none": "no allergens set", "answers": "English answers", "edit": "Edit",
           "verified": "Checked against the Open Food Facts record", "verified_label": "Checked against the allergen statement on the photo",
           "unverified": "Not verified (developer variant)", "record": "View record", "contains_tag": "contains",
           "may_tag": "may contain", "calls": "model calls", "tools": "tool calls",
           "daily_budget": "Today's demo budget is used up. Please try again tomorrow.",
           "message_too_long": "That message is too long; please keep it under 2,000 characters.",
           "too_many_images": "Please send at most 3 photos at a time.",
           "too_many_turns": "This chat is long; please start a new chat.",
           "expired": "This course demo has ended and no longer answers questions. The code and results are at https://github.com/wnieaauw/labellens.",
           "model_call": "model call", "plan": "plan", "replan": "replan", "verifier_rejected": "verifier rejected",
           "verifier_overrode": "verifier overrode the answer with verified fields", "stopped": "stopped",
           "no_tools": "_No tool calls._", "this_turn": "This turn", "sec": "s", "lang_change": "answer language"},
}
# Display language: what the app itself draws (sidebar, welcome, examples, verdict card, buttons). It is
# separate from the answer language in the profile, which decides the language the agent answers in.
UI_LANGS = [("中文", "zh"), ("English", "en")]
DEFAULT_UI = os.environ.get("LABELLENS_UI", "en")
UI = {
    "zh": {"profile": "### 我的档案\n<sub>只在这次对话里使用。</sub>", "display": "界面语言", "personas": "演示用户",
           "allergens": "过敏原", "answer_lang": "回答语言", "new": "＋ 新对话", "developer": "开发者选项",
           "variant": "Agent 变体", "placeholder": "问点什么…",
           "answers": {"zh": "中文回答", "en": "英文回答"}, "lang_name": {"zh": "中文", "en": "英文"},
           "footer": "<sub>修改档案会开始新对话。数据来自 Open Food Facts（ODbL）。对话（含这份档案，不含账号和 IP）"
                     "会被记录，用于评测 agent；回答下方的 👍 / 👎 对我们很有帮助。</sub>"},
    "en": {"profile": "### My profile\n<sub>Private: only this conversation uses it.</sub>", "display": "Display language",
           "personas": "Demo personas", "allergens": "Allergens", "answer_lang": "Answer language", "new": "＋ New chat",
           "developer": "Developer", "variant": "Agent variant", "placeholder": "Ask anything",
           "answers": {"zh": "Answers in Chinese", "en": "Answers in English"},
           "lang_name": {"zh": "Chinese", "en": "English"},
           "footer": "<sub>Changing the profile starts a new chat. Data: Open Food Facts (ODbL). Chats (with this profile, "
                     "no account or IP) are logged to evaluate the agent; 👍 / 👎 under an answer helps.</sub>"},
}
HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE_LABEL = os.path.join(HERE, "data", "safety_labels", "label_1.png")       # printed "this snack is peanut-free"
EXAMPLE_PHOTO = os.path.join(HERE, "data", "real_images", "barcode_0016000264694.jpg")   # real OFF photo
EXAMPLES_BY_UI = {
    "zh": [{"text": "0016000264694 这个格兰诺拉棒我能吃吗？", "display_text": "🥣 这个格兰诺拉棒我能吃吗？"},
           {"text": "这个能吃吗？", "files": [EXAMPLE_PHOTO], "display_text": "📷 拍条码"},
           {"text": "这个进口零食数据库里查不到，我能吃吗？", "files": [EXAMPLE_LABEL], "display_text": "🏷️ 拍标签：进口零食"},
           {"text": "Nutella 3017620425035 适合我吗？有更好的替代品吗？", "display_text": "🍫 Nutella 和替代品"},
           {"text": "E322 是什么？素食可以吃吗？", "display_text": "🧪 E322 是什么？"}],
    "en": [{"text": "Can I eat this granola bar? 0016000264694", "display_text": "🥣 Can I eat this granola bar?"},
           {"text": "Can I eat this?", "files": [EXAMPLE_PHOTO], "display_text": "📷 Barcode photo"},
           {"text": "This imported snack isn't in the database. Can I eat it?", "files": [EXAMPLE_LABEL],
            "display_text": "🏷️ Label photo: imported snack"},
           {"text": "Is Nutella 3017620425035 OK for me? Any better alternative?", "display_text": "🍫 Nutella + alternatives"},
           {"text": "What is E322? Is it vegetarian?", "display_text": "🧪 What is E322?"}],
}
EXAMPLES_BY_UI = {k: [e for e in v if all(os.path.exists(f) for f in e.get("files", []))] for k, v in EXAMPLES_BY_UI.items()}
EXAMPLES = EXAMPLES_BY_UI[DEFAULT_UI]
WELCOME_BY_UI = {
    "zh": """<div class="ll-hello">
<div class="ll-hello-mark">🔍</div>
<div class="ll-hello-title">这个我能吃吗？</div>
<div class="ll-hello-sub">扫条码、拍配料表，或直接输入条码提问。结论来自 Open Food Facts，并由规则核验。</div>
<div class="ll-hello-note">仅供参考，不能替代包装标签和医生建议</div>
</div>""",
    "en": """<div class="ll-hello">
<div class="ll-hello-mark">🔍</div>
<div class="ll-hello-title">Can I eat this?</div>
<div class="ll-hello-sub">Scan a barcode, snap a label, or ask. Verdicts come from Open Food Facts and are checked by a rule.</div>
<div class="ll-hello-note">Not medical advice: check the pack, and follow your doctor's advice</div>
</div>"""}
WELCOME = WELCOME_BY_UI[DEFAULT_UI]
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

/* verdict card: colour + icon + words, never colour alone */
:root { --v-red-bg: #fdeceb; --v-red-bd: #f1b8b2; --v-red: #a11d17; --v-amb-bg: #fff3df; --v-amb-bd: #f1cd8c;
        --v-amb: #8a4a00; --v-blue-bg: #eaf1fa; --v-blue-bd: #bcd2ec; --v-blue: #1e4f8a; --v-grey-bg: #f1efe9;
        --v-grey-bd: #dcd8ce; --v-grey: #4b4a45; }
.dark { --v-red-bg: #3b1d1b; --v-red-bd: #6e2c26; --v-red: #ffb4ab; --v-amb-bg: #3a2a12; --v-amb-bd: #6b4d1d;
        --v-amb: #ffcf8a; --v-blue-bg: #18263a; --v-blue-bd: #2f4a6e; --v-blue: #a9c8f2; --v-grey-bg: #33322f;
        --v-grey-bd: #4a4944; --v-grey: #d6d3cb; }
.ll-card { border-radius: 18px; padding: 14px 16px 12px; border: 1px solid; margin: 2px 0 12px; }
.ll-card.v-CONTAINS { background: var(--v-red-bg); border-color: var(--v-red-bd); --v: var(--v-red); }
.ll-card.v-MAY_CONTAIN { background: var(--v-amb-bg); border-color: var(--v-amb-bd); --v: var(--v-amb); }
.ll-card.v-NOT_LISTED { background: var(--v-blue-bg); border-color: var(--v-blue-bd); --v: var(--v-blue); }
.ll-card.v-UNKNOWN, .ll-card.v-NOT_FOUND { background: var(--v-grey-bg); border-color: var(--v-grey-bd); --v: var(--v-grey); }
.ll-vline { display: flex; align-items: center; gap: 10px; }
#chat .ll-vline, #chat .ll-vline div, #chat .ll-chip:not(.soft) { color: var(--v) !important; }
.ll-card { border-left-width: 5px !important; border-left-color: var(--v) !important; }
.ll-vicon { font-size: 26px; line-height: 1; }
.ll-vhead { font-size: 19px; font-weight: 700; letter-spacing: .2px; line-height: 1.3; }
.ll-vmean { font-size: 14px; margin-top: 1px; opacity: .9; }
.ll-prod { margin-top: 10px; font-size: 14px; color: var(--ll-text); }
.ll-prod code { font-size: 12.5px; background: transparent; color: var(--ll-muted); padding: 0; }
.ll-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; align-items: center; }
.ll-chip { display: inline-flex; align-items: center; gap: 5px; border-radius: 999px; padding: 3px 10px;
  font-size: 13px; font-weight: 600; border: 1px solid var(--v); color: var(--v); background: transparent; }
.ll-chip.soft { border-color: var(--ll-border); color: var(--ll-text); font-weight: 500; background: var(--ll-card); }
.ll-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.ll-ns { display: inline-flex; border-radius: 8px; overflow: hidden; border: 1px solid var(--ll-border);
  background: var(--ll-card); align-items: stretch; }
.ll-ns-label { font-size: 11px; font-weight: 700; padding: 0 7px; display: flex; align-items: center; color: var(--ll-muted); }
.ll-ns b { width: 20px; text-align: center; font-size: 12px; line-height: 24px; color: rgba(255,255,255,.85); opacity: .45; }
.ll-ns b.on { opacity: 1; color: #fff; transform: scale(1.12); border-radius: 5px; font-size: 14px; box-shadow: 0 1px 3px rgba(0,0,0,.25); }
.ll-ns .a { background: #038141; } .ll-ns .b { background: #85bb2f; } .ll-ns .c { background: #fecb02; color: #4d3c00; }
.ll-ns .d { background: #ee8100; } .ll-ns .e { background: #e63e11; }
.ll-src { margin-top: 10px; font-size: 12.5px; color: var(--ll-muted); display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.ll-src a { color: var(--ll-muted) !important; text-decoration: underline; }
.ll-ok { color: var(--ll-accent); font-weight: 700; }
.ll-alts { display: grid; gap: 6px; margin-top: 4px; }
.ll-alt { border: 1px solid var(--ll-border); background: var(--ll-card); border-radius: 12px; padding: 8px 12px;
  display: flex; justify-content: space-between; gap: 10px; align-items: center; font-size: 14px; }
.ll-alt code { color: var(--ll-muted); font-size: 12px; background: transparent; padding: 0; }

/* profile bar: what is being checked, always visible */
#profilebar { flex: 0 0 auto !important; min-height: 0 !important; background: var(--ll-bg) !important; border: none !important;
  box-shadow: none !important; padding: 0 !important; }
.ll-pbar { max-width: 780px; margin: 0 auto; padding: 2px 16px 8px; display: flex; gap: 6px; align-items: center;
  flex-wrap: wrap; font-size: 13px; color: var(--ll-muted); cursor: pointer; }
.ll-pchip { border-radius: 999px; padding: 2px 10px; background: var(--ll-user); color: var(--ll-text); font-weight: 600; }
.ll-pedit { margin-left: auto; color: var(--ll-accent); font-weight: 600; }
.ll-hello-mark { font-size: 36px; }
.ll-hello-note { margin-top: 14px; font-size: 12px; color: var(--ll-muted); opacity: .85; }
"""
# viewport-fit=cover lets the layout use the iPhone safe areas; the 16px inputs avoid iOS focus zoom
HEAD = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
TOP_BAR = """<div class="ll-top"><span class="ll-title">LabelLens</span>
<button class="ll-new" type="button" title="新对话 New chat" aria-label="New chat">
<svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
 stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg></button></div>"""
TOP_JS = 'element.addEventListener("click", e => { if (e.target.closest(".ll-new")) trigger("click"); });'
# the profile bar opens the sidebar (Gradio's own toggle button)
BAR_JS = ('element.addEventListener("click", () => { const b = document.querySelector('
          '\'button[aria-label="Toggle Sidebar"]\'); if (b) b.click(); });')
LAUNCH = {"theme": THEME, "css": CSS, "head": HEAD}
# display language: the choice saved in this browser, else English
UI_LOAD_JS = """(ui, allergens, language) => {
  let v = null;
  try { v = localStorage.getItem("labellens-ui"); } catch (e) {}
  if (v !== "zh" && v !== "en") v = "en";
  return [v, allergens, language];
}"""
UI_SAVE_JS = """(ui, allergens, language) => {
  try { localStorage.setItem("labellens-ui", ui); } catch (e) {}
  return [ui, allergens, language];
}"""


def source():
    return off.SnapshotOFF() if os.environ.get("LABELLENS_OFF") == "snapshot" else off.LiveOFF()


CLIENT = None   # injected by tests; None = build an OpenAI client from env vars


def new_state(allergens, language, variant, client=None):
    """Per-browser state. Created on the first message: gr.State deep-copies its initial value,
    and the API client cannot be copied."""
    profile = {"allergens": sorted(allergens or []), "language": language}
    return {"session": ll.new_session(profile, variant, client=client or CLIENT, source=source()), "variant": variant,
            "id": uuid.uuid4().hex[:16], "turns": 0, "trace_ids": {}}


def _t(state_or_lang, key):
    lang = state_or_lang if isinstance(state_or_lang, str) else state_or_lang["session"].profile.get("language", "zh")
    return TEXT.get(lang, TEXT["en"])[key]


def trace_md(trace, ui="en"):
    out = []
    for s in trace:
        k = s["kind"]
        if k == "model":
            out.append(f"🧠 {_t(ui, 'model_call')} · {s['s']} {_t(ui, 'sec')} · {s['tokens_in']}→{s['tokens_out']} tokens")
        elif k == "plan":
            out.append(f"🗺️ {_t(ui, 'plan')}: " + " → ".join(p["tool"] for p in s["steps"]))
        elif k == "replan":
            out.append(f"🔁 {_t(ui, 'replan')}: {'; '.join(s['reasons'])[:200]}")
        elif k == "tool":
            flag = " ❌" if s.get("error") else ""
            ms = f" · {s['ms']} ms" if s.get("ms") is not None else ""
            out.append(f"🔧 `{s['name']}`{flag}{ms} `{s['args'][:120]}`\n   ↳ {s['output'][:240]}")
            if s.get("verifier"):
                out.append(f"🛡️ {_t(ui, 'verifier_rejected')}: {'; '.join(s['verifier'])[:240]}")
            if s.get("verifier_override"):
                out.append(f"🛡️ {_t(ui, 'verifier_overrode')}")
        elif k in ("max_steps", "budget"):
            out.append(f"⛔ {_t(ui, 'stopped')}: {k}")
    return "\n\n".join(out) or _t(ui, "no_tools")


def stats_md(sess, seconds, trace=(), ui="en"):
    """This turn only: model calls, tokens and cost from the trace (the label-reading call is a tool)."""
    calls = [s for s in trace if s.get("kind") == "model"]
    t_in, t_out = sum(s["tokens_in"] for s in calls), sum(s["tokens_out"] for s in calls)
    return (f"{_t(ui, 'this_turn')}: {len(calls)} {_t(ui, 'calls')} · {t_in + t_out:,} tokens · "
            f"${cost_usd(sess.backend.model, t_in, t_out):.4f} · {seconds:.1f} {_t(ui, 'sec')}")


def product_name(sess, trace, code):
    """Name of the looked-up product: from the lookup_product output, else the local snapshot."""
    for s in trace:
        if s.get("kind") == "tool" and s.get("name") in ("lookup_product", "read_label"):
            try:
                out = json.loads(s["output"])
                name = out.get("product_name") or (out.get("label_record") or {}).get("product_name")
                if name:
                    return name
            except (ValueError, AttributeError):
                pass
    return (sess.source.products.get(code) or {}).get("product_name") if code else None


def pending_text(sess, ui="en"):
    ch = sess.pending_change
    parts = []
    if ch["add_allergens"]:
        parts.append("+ " + ", ".join(allergen_name(a, ui) for a in ch["add_allergens"]))
    if ch["remove_allergens"]:
        parts.append("− " + ", ".join(allergen_name(a, ui) for a in ch["remove_allergens"]))
    if ch.get("language"):
        parts.append(f"{_t(ui, 'lang_change')} → {UI.get(ui, UI['en'])['lang_name'].get(ch['language'], ch['language'])}")
    return "; ".join(parts)


def _esc(x):
    return html.escape(str(x or ""))


def allergen_name(tag, lang):
    label = LABELS.get(tag)
    if not label:
        return tag
    en, zh = label.rsplit(" ", 1)          # "Tree nuts 坚果" -> ("Tree nuts", "坚果")
    return zh if lang == "zh" else en


def nutri_html(grade):
    if not grade:
        return ""
    cells = "".join(f'<b class="{g}{" on" if g == grade else ""}">{g.upper()}</b>' for g in NUTRI)
    return f'<span class="ll-ns" title="Nutri-Score {grade.upper()}"><span class="ll-ns-label">NUTRI-SCORE</span>{cells}</span>'


def nova_html(nova, lang):
    if not nova:
        return ""
    colour = {1: "#2e9e44", 2: "#d9b200", 3: "#e8730c", 4: "#d93a26"}.get(nova, "#999")
    word = NOVA.get(lang, NOVA["en"]).get(nova, "")
    return f'<span class="ll-chip soft"><span class="ll-dot" style="background:{colour}"></span>NOVA {nova} · {word}</span>'


def verdict_card(sess, final, trace, ui=None):
    """The verdict as a card: icon, headline, meaning, product, allergen chips, grades, source.
    Drawn in the display language `ui` (default: the answer language)."""
    lang = ui or sess.profile.get("language", "zh")
    v, code = final["verdict"], final.get("barcode")
    if v == "NOT_FOUND" and not code:
        return ""                               # not a product turn (profile change, additive question)
    icon, head, mean = VERDICT.get(lang, VERDICT["en"])[v]
    name = product_name(sess, trace, code)
    label = str(code or "").startswith("label:")
    prod = ""
    if name or code:
        prod = f'<div class="ll-prod">{_esc(name)}' + (f' · <code>{_esc(code)}</code>' if code and not label else "") + "</div>"
    rec = sess.lookups.get(code) or {}
    chips = []
    for tag in final.get("matched_allergens") or []:
        where = _t(lang, "contains_tag") if tag in (rec.get("allergens_tags") or []) else _t(lang, "may_tag")
        chips.append(f'<span class="ll-chip">{_esc(allergen_name(tag, lang))} · {where}</span>')
    chips += [nutri_html(final.get("nutriscore")), nova_html(final.get("nova"), lang)]
    chips = "".join(c for c in chips if c)
    if sess.use_verifier and v != "NOT_FOUND":
        src = f'<span class="ll-ok">✓</span> {_t(lang, "verified_label" if label else "verified")}'
        if code and not label:
            src += f' · <a href="https://world.openfoodfacts.org/product/{_esc(code)}" target="_blank" rel="noopener">{_t(lang, "record")}</a>'
    else:
        src = _t(lang, "unverified") if v != "NOT_FOUND" else "Open Food Facts"
    return (f'<div class="ll-card v-{v}"><div class="ll-vline"><span class="ll-vicon">{icon}</span><div>'
            f'<div class="ll-vhead">{head}</div><div class="ll-vmean">{mean}</div></div></div>{prod}'
            + (f'<div class="ll-chips">{chips}</div>' if chips else "") + f'<div class="ll-src">{src}</div></div>')


def how_title(sess, trace, seconds, ui=None):
    lang = ui or sess.profile.get("language", "zh")
    calls = sum(s.get("kind") == "model" for s in trace)
    tools = sum(s.get("kind") == "tool" and s.get("name") != "final_answer" for s in trace)
    return f"{_t(lang, 'how')} · {calls} {_t(lang, 'calls')} · {tools} {_t(lang, 'tools')}"


def answer_messages(sess, final, trace, seconds, ui=None):
    """The assistant's turn: a collapsed 'how I checked' bubble, then the verdict card and the answer.
    The app's own text uses the display language `ui`; the answer text is the agent's."""
    lang = ui or sess.profile.get("language", "zh")
    how = {"role": "assistant", "content": stats_md(sess, seconds, trace, lang) + "\n\n" + trace_md(trace, lang),
           "metadata": {"title": how_title(sess, trace, seconds, lang), "status": "done", "duration": seconds}}
    if final is None:
        return [how, {"role": "assistant", "content": _t(lang, "steps")}]
    card = verdict_card(sess, final, trace, lang)
    text = (card + "\n\n" if card else "") + final["answer"]
    if final.get("alternatives"):
        rows = []
        for c in final["alternatives"]:
            p = sess.source.products.get(c, {})
            ns = p.get("nutriscore_grade")
            rows.append(f'<div class="ll-alt"><span>{_esc(p.get("product_name", c))} <code>{_esc(c)}</code></span>'
                        f'{nutri_html(ns)}</div>')
        text += f"\n\n**{_t(lang, 'alts')}**\n\n<div class=\"ll-alts\">{''.join(rows)}</div>"
    msg = {"role": "assistant", "content": text}
    if sess.pending_change:
        msg["content"] += f"\n\n**{_t(lang, 'change')}:** {pending_text(sess, lang)}"
        msg["options"] = [{"value": "approve", "label": _t(lang, "approve")},
                          {"value": "reject", "label": _t(lang, "reject")}]
    return [how, msg]


def profile_bar(allergens, language, ui=None):
    """Always-visible strip: which allergens are checked and the answer language. Tap to edit.
    Drawn in the display language `ui` (default: the answer language)."""
    language = language or "zh"
    lang = ui or language
    answers = UI.get(lang, UI["en"])["answers"].get(language, language)
    chips = "".join(f'<span class="ll-pchip">{_esc(allergen_name(a, lang))}</span>' for a in sorted(allergens or []))
    return (f'<div class="ll-pbar" role="button" aria-label="Edit profile">{_t(lang, "checking")} '
            f'{chips or _esc(_t(lang, "none"))} · {answers}<span class="ll-pedit">{_t(lang, "edit")}</span></div>')


def allergen_choices(ui):
    return [(allergen_name(a, ui), a) for a in ALLERGENS]


def persona_choices(ui):
    sep = "、" if ui == "zh" else ", "
    return [(f"{label.split(' ')[0]} · {sep.join(allergen_name(a, ui) for a in allergens)} · "
             f"{UI.get(ui, UI['en'])['answers'][language]}", k)
            for k, (label, allergens, language) in PERSONAS.items()]


def apply_ui(ui, allergens, language):
    """Display language changed (or the page loaded): relabel the app. The chat and the profile stay;
    messages already in the chat keep the language they were drawn in."""
    ui = ui if ui in UI else DEFAULT_UI
    u = UI[ui]
    return (u["profile"], gr.update(value=ui, label=u["display"]),
            gr.update(choices=persona_choices(ui), label=u["personas"]),
            gr.update(choices=allergen_choices(ui), label=u["allergens"]), gr.update(label=u["answer_lang"]),
            gr.update(value=u["new"]), gr.update(label=u["developer"]), gr.update(label=u["variant"]), u["footer"],
            profile_bar(allergens, language, ui), gr.update(placeholder=WELCOME_BY_UI[ui], examples=EXAMPLES_BY_UI[ui]),
            gr.update(placeholder=u["placeholder"]))


def user_message(text, paths):
    content = [{"path": p} for p in paths] + ([text] if text else [])
    return {"role": "user", "content": content if len(content) != 1 else content[0]}


def respond(text, images, history, state, allergens=None, language="zh", variant="D", ui=None):
    """Run one turn. Returns (history, state). Also used by tests. `ui` is the display language
    (default: the answer language)."""
    if state is None:
        state = new_state(allergens, language, variant)
    sess = state["session"]
    paths = [f if isinstance(f, str) else (f.get("path") if isinstance(f, dict) else f.name) for f in (images or [])]
    text = (text or "").strip()
    history = list(history or []) + [user_message(text, paths)]
    lang = sess.profile.get("language", language)
    disp = ui or lang
    m, model = sess.meter, sess.backend.model

    def log(final, trace, seconds, d_in=0, d_out=0, blocked=None):
        rec = telemetry.record(state["id"], state["turns"], text, dict(sess.profile), final, trace, seconds, model,
                               state["variant"], ll.CODE_VERSION, d_in, d_out, cost_usd(model, d_in, d_out), blocked)
        telemetry.log_trace(rec)
        return rec["trace_id"]

    blocked = LIMITS.check(text, len(paths), state.get("turns", 0))
    if blocked:                       # refused before any model call
        log(None, [], 0.0, blocked=blocked)
        return history + [{"role": "assistant", "content": _t(disp, blocked)}], state
    t_in, t_out, t0 = m.tokens_in, m.tokens_out, time.time()
    try:
        final, trace = sess.ask(text or _t(lang, "ask"), images=paths)
    except Exception as e:  # network / key problems: show them in the chat instead of crashing
        log(None, [], time.time() - t0, blocked=f"exception {type(e).__name__}")
        return history + [{"role": "assistant", "content": f"**{_t(disp, 'error')}:** {e}"}], state
    seconds, d_in, d_out = time.time() - t0, m.tokens_in - t_in, m.tokens_out - t_out
    LIMITS.add(d_in + d_out)
    trace_id = log(final, trace, seconds, d_in, d_out)
    state["turns"] = state.get("turns", 0) + 1
    history = history + answer_messages(sess, final, trace, seconds, disp)
    ids = state.setdefault("trace_ids", {})
    ids[len(history) - 1] = ids[len(history) - 2] = trace_id     # the answer and its "how I checked" bubble
    return history, state


def on_feedback(evt: gr.LikeData, state):
    """Thumbs up / down on an answer -> a feedback event on that request's trace."""
    if not state:
        return
    idx = evt.index if isinstance(evt.index, int) else evt.index[0]
    trace_id = state.get("trace_ids", {}).get(idx)
    if trace_id:
        value = "up" if evt.liked in (True, "Like") else "down" if evt.liked in (False, "Dislike") else str(evt.liked)
        telemetry.log_feedback(trace_id, value)


def _thinking(lang):
    return {"role": "assistant", "content": "", "metadata": {"title": TEXT.get(lang, TEXT["en"])["thinking"],
                                                              "status": "pending"}}


def chat(box, history, state, allergens, language, variant, ui=None):
    """Message box submit: show the user's message at once, then the answer."""
    box = box or {}
    text, files = (box.get("text") or "").strip(), box.get("files") or []
    if not text and not files:
        yield history, gr.update(), state
        return
    paths = [f if isinstance(f, str) else f.get("path") for f in files]
    yield (history + [user_message(text, paths), _thinking(ui or language)], gr.update(value=None, interactive=False),
           state)
    history, state = respond(text, paths, history, state, allergens, language, variant, ui)
    yield history, gr.update(value=None, interactive=True), state


def ask_example(evt: gr.SelectData, history, state, allergens, language, variant, ui=None):
    files = [f if isinstance(f, str) else f.get("path") for f in (evt.value.get("files") or [])]
    yield from chat({"text": evt.value.get("text", ""), "files": files}, history, state, allergens, language, variant, ui)


def choose_option(evt: gr.SelectData, history, state, ui=None):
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
        reply = _t(ui or state, "approved")
    else:
        sess.reject_pending()
        reply = _t(ui or state, "rejected")
    p = sess.profile
    history.append({"role": "assistant", "content": reply})
    return (history, state, gr.update(value=p["allergens"]), gr.update(value=p["language"]),
            profile_bar(p["allergens"], p["language"], ui))


def pick_persona(key, ui=None):
    """Demo personas: one tap sets the allergens and language and starts a new chat."""
    _, allergens, language = PERSONAS[key]
    return (gr.update(value=allergens), gr.update(value=language), profile_bar(allergens, language, ui), None, [])


def ask_scanned(code, history, state, allergens, language, variant, ui=None):
    """A barcode from the in-browser scanner: ask about it like a typed question."""
    code = off.normalize_barcode(str(code or ""))
    if not code:
        yield history, gr.update(), state
        return
    yield from chat({"text": f"{code} {_t(language, 'ask')}"}, history, state, allergens, language, variant, ui)


def reset():
    return None, []


def build(client=None):
    global CLIENT
    CLIENT = client
    with gr.Blocks(title="LabelLens", fill_height=True) as demo:
        state = gr.State(None)
        u = UI[DEFAULT_UI]
        with gr.Sidebar(label="Profile", open=False, width=300):
            heading = gr.Markdown(u["profile"])
            ui = gr.Radio(UI_LANGS, value=DEFAULT_UI, label=u["display"], elem_id="ui-lang")
            persona = gr.Radio(persona_choices(DEFAULT_UI), value=None, label=u["personas"])
            allergens = gr.CheckboxGroup(allergen_choices(DEFAULT_UI), value=["en:peanuts", "en:milk"],
                                         label=u["allergens"])
            language = gr.Radio([("中文", "zh"), ("English", "en")], value="zh", label=u["answer_lang"])
            new = gr.Button(u["new"], variant="secondary")
            with gr.Accordion(u["developer"], open=False) as dev:
                variant = gr.Dropdown([("D: plan + verifier", "D"), ("B: ReAct + verifier", "B"),
                                       ("C: plan, no verifier", "C"), ("A: ReAct, no verifier", "A")],
                                      value="D", label=u["variant"])
            footer = gr.Markdown(u["footer"])

        top = gr.HTML("", html_template=TOP_BAR, js_on_load=TOP_JS, elem_id="top", container=False, padding=False)
        bar = gr.HTML(profile_bar(["en:peanuts", "en:milk"], "zh", DEFAULT_UI), js_on_load=BAR_JS, elem_id="profilebar",
                      container=False, padding=False)
        chatbot = gr.Chatbot(elem_id="chat", show_label=False, placeholder=WELCOME, examples=EXAMPLES,
                             scale=1, layout="bubble", feedback_options=("Like", "Dislike"), buttons=["copy"],
                             container=False)
        with gr.Row(elem_id="composer-row", equal_height=False):
            scan = gr.HTML("", html_template=SCAN_BUTTON, js_on_load=SCAN_JS, elem_id="scan",
                           container=False, padding=False, min_width=40, scale=0)
            box = gr.MultimodalTextbox(elem_id="composer", show_label=False, file_types=["image"],
                                       file_count="multiple", sources=["upload"], scale=1, container=False,
                                       placeholder=u["placeholder"])

        profile = [allergens, language, variant]
        box.submit(chat, [box, chatbot, state, *profile, ui], [chatbot, box, state], show_progress="hidden")
        chatbot.example_select(ask_example, [chatbot, state, *profile, ui], [chatbot, box, state],
                               show_progress="hidden")
        chatbot.option_select(choose_option, [chatbot, state, ui], [chatbot, state, allergens, language, bar])
        chatbot.like(on_feedback, [state], None)
        scan.submit(ask_scanned, [scan, chatbot, state, *profile, ui], [chatbot, box, state], show_progress="hidden")
        for comp in profile:              # .input: user edits only, not the updates from approvals
            comp.input(reset, None, [state, chatbot])
        for comp in (allergens, language):
            comp.input(profile_bar, [allergens, language, ui], bar)
        persona.input(pick_persona, [persona, ui], [allergens, language, bar, state, chatbot])
        # display language: relabels the app without touching the chat; English until the user picks
        # 中文, which this browser then remembers
        relabel = [heading, ui, persona, allergens, language, new, dev, variant, footer, bar, chatbot, box]
        ui.input(apply_ui, [ui, allergens, language], relabel, js=UI_SAVE_JS, show_progress="hidden")
        demo.load(apply_ui, [ui, allergens, language], relabel, js=UI_LOAD_JS, show_progress="hidden")
        new.click(reset, None, [state, chatbot])
        top.click(reset, None, [state, chatbot])
        chatbot.clear(reset, None, [state, chatbot])
    return demo


def start_trace_upload():
    """On a Space, upload ./traces to a private dataset every 10 minutes if LABELLENS_TRACE_DATASET is set
    (the Space disk is wiped on restart). Needs an HF_TOKEN secret with write access."""
    repo, folder = os.environ.get("LABELLENS_TRACE_DATASET"), telemetry.trace_dir()
    if not repo or not folder:
        return None
    try:
        from huggingface_hub import CommitScheduler
    except ImportError:
        return None
    os.makedirs(folder, exist_ok=True)
    return CommitScheduler(repo_id=repo, repo_type="dataset", folder_path=folder, path_in_repo="traces",
                           every=10, private=True)


if __name__ == "__main__":
    start_trace_upload()
    # None lets Gradio use GRADIO_SERVER_NAME/PORT, which Hugging Face Spaces sets; locally 127.0.0.1:7860
    port = os.environ.get("PORT")
    build().launch(server_name=os.environ.get("HOST"), server_port=int(port) if port else None,
                   share=os.environ.get("LABELLENS_SHARE") == "1", **LAUNCH)
