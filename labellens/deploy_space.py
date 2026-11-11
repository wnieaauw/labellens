"""Publish the web app to a Hugging Face Space (Gradio SDK).

    pip install huggingface_hub
    huggingface-cli login                       # once, with a write token
    python deploy_space.py <hf-username>/labellens

Then, in the Space's Settings -> Variables and secrets, add the secret OPENAI_API_KEY.
Only the files the app needs are uploaded (no results, tests or task files).
"""
import os
import sys

from huggingface_hub import HfApi

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["app.py", "agent.py", "labellens.py", "llm.py", "off.py", "additives.py", "vision.py",
         "data/off_snapshot.json", "data/additives_kb.json"]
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
"""
REQS = "openai>=1.40.0,<3\npydantic>=2.5,<3\nrequests>=2.31.0,<3\nPillow>=10\nzxing-cpp>=2.2\n"


def main(repo_id):
    import gradio
    api = HfApi()
    api.create_repo(repo_id, repo_type="space", space_sdk="gradio", private=True, exist_ok=True)
    for f in FILES:
        api.upload_file(path_or_fileobj=os.path.join(HERE, f), path_in_repo=f, repo_id=repo_id, repo_type="space")
    api.upload_file(path_or_fileobj=SPACE_README.format(gradio=gradio.__version__).encode(), path_in_repo="README.md",
                    repo_id=repo_id, repo_type="space")
    api.upload_file(path_or_fileobj=REQS.encode(), path_in_repo="requirements.txt", repo_id=repo_id, repo_type="space")
    print(f"Uploaded. Add the OPENAI_API_KEY secret at https://huggingface.co/spaces/{repo_id}/settings")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
