"""Publish the web app to a Hugging Face Space (Gradio SDK).

    pip install huggingface_hub
    huggingface-cli login                       # once, with a write token
    python deploy_space.py <hf-username>/labellens                  # public Space (the Nov 24 requirement)
    python deploy_space.py <hf-username>/labellens --private        # only you can open it
    python deploy_space.py <hf-username>/labellens --secret         # also upload OPENAI_API_KEY from your env

The presentation needs "a public URL anyone in the room can open", so the Space is public by
default. A public Space spends your OpenAI key, so the app caps usage (telemetry.Limits): set the
Space variable LABELLENS_DAILY_TOKENS (default 2,000,000 tokens per day, about $0.30).

Traces: the Space disk is wiped on restart. To keep the logs, create a private dataset repo, add an
HF_TOKEN secret with write access and the variable LABELLENS_TRACE_DATASET=<user>/labellens-traces;
the app then uploads ./traces there every 10 minutes (huggingface_hub CommitScheduler).

Only the files the app needs are uploaded (no results, tests or task files).
"""
import argparse
import os

from huggingface_hub import HfApi

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["app.py", "agent.py", "labellens.py", "llm.py", "off.py", "additives.py", "vision.py", "telemetry.py",
         "data/safety_labels/label_1.png", "data/real_images/barcode_0016000264694.jpg",   # example chips
         "data/off_snapshot.json", "data/additives_kb.json", "data/attack_records.json"]
SPACE_README = """---
title: LabelLens
emoji: 🥜
colorFrom: green
colorTo: yellow
sdk: gradio
sdk_version: "{gradio}"
app_file: app.py
pinned: false
---

LabelLens: a verifier-grounded bilingual agent for food labels (EE P 500D course project).
Verdicts come from Open Food Facts (ODbL) and are checked by a rule-based verifier.
Chats are logged without account or IP to evaluate the agent.
"""
REQS = ("openai>=1.40.0,<3\npydantic>=2.5,<3\nrequests>=2.31.0,<3\nPillow>=10\nzxing-cpp>=2.2\n"
        "huggingface_hub>=0.23\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo_id", help="<hf-username>/<space-name>")
    ap.add_argument("--private", action="store_true", help="make the Space private (default: public)")
    ap.add_argument("--secret", action="store_true", help="upload OPENAI_API_KEY from the environment as a Space secret")
    ap.add_argument("--daily-tokens", type=int, default=None, help="set LABELLENS_DAILY_TOKENS on the Space")
    args = ap.parse_args()
    import gradio
    api = HfApi()
    api.create_repo(args.repo_id, repo_type="space", space_sdk="gradio", private=args.private, exist_ok=True)
    api.update_repo_settings(args.repo_id, repo_type="space", private=args.private)
    for f in FILES:
        api.upload_file(path_or_fileobj=os.path.join(HERE, f), path_in_repo=f, repo_id=args.repo_id, repo_type="space")
    api.upload_file(path_or_fileobj=SPACE_README.format(gradio=gradio.__version__).encode(), path_in_repo="README.md",
                    repo_id=args.repo_id, repo_type="space")
    api.upload_file(path_or_fileobj=REQS.encode(), path_in_repo="requirements.txt", repo_id=args.repo_id,
                    repo_type="space")
    if args.secret:
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise SystemExit("--secret: OPENAI_API_KEY is not set in this shell")
        api.add_space_secret(args.repo_id, "OPENAI_API_KEY", key)
    if args.daily_tokens is not None:
        api.add_space_variable(args.repo_id, "LABELLENS_DAILY_TOKENS", str(args.daily_tokens))
    url = f"https://huggingface.co/spaces/{args.repo_id}"
    print(f"Uploaded {'private' if args.private else 'public'} Space: {url}")
    if not args.secret:
        print(f"Add the OPENAI_API_KEY secret at {url}/settings")


if __name__ == "__main__":
    main()
