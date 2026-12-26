"""Build the standalone Pages file from the models.dev JSON feed on stdin."""

import json
import re
import shutil
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

# Prefer first-party entries. OpenRouter retains releases that some providers
# replace with newer snapshots or stop listing once they retire a model.
families = {
    "openai": ("openai", r"gpt-(?!5\.6$)\d.*"),
    "anthropic": ("claude-color", r"claude-.*"),
    "google": ("gemini-color", r"gemini-.*"),
    "moonshotai": ("kimi-color", r"kimi-k.*"),
    "zai": ("zai", r"glm-.*"),
    "xai": ("grok", r"grok-\d.*"),
    "mistral": ("mistral-color", r"mistral-.*"),
    "alibaba": ("qwen-color", r"qwen\d.*"),
    "minimax": ("minimax-color", r"minimax-m.*"),
    "meta": ("meta-color", r"muse-.*"),
    "stepfun": ("stepfun-color", r"step-\d.*"),
    "xiaomi": ("xiaomimimo", r"mimo-.*"),
    "deepseek": ("deepseek-color", r"deepseek-v[\d.]+-(?:pro|flash)"),
}
excluded = re.compile(
    r"abliterat|uncensor|highspeed|ultraspeed|healthcare|legal|flashx|latest|character|"
    r"research|image|audio|live|embedding|customtools|multi-agent|non-reasoning|"
    r"vision-exp|instruct-preview|\b(?:free|tee|experimental)\b", re.I
)


def releases(feed, today):
    models = {}

    def include(model, icon):
        date = model.get("release_date", "")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or not "2026-01-01" <= date <= today:
            return
        if "text" not in model["modalities"]["output"] or excluded.search(model["id"] + " " + model["name"]):
            return
        name = model["name"].removesuffix(" (Reasoning)")
        name = re.sub(r"^Qwen(?=\d)", "Qwen ", name)
        name = re.sub(r"^(MiniMax|MiMo|GLM)-", r"\1 ", name)
        name = name.replace("-Flash", " Flash").replace("-Pro", " Pro").replace("-Turbo", " Turbo")
        if name.startswith("Muse "):
            name = "Meta " + name
        if name not in models or date < models[name][0]:
            models[name] = date, icon

    for provider, (icon, pattern) in families.items():
        for key, model in feed[provider]["models"].items():
            if provider == "google" and key.startswith("gemma-"):
                include(model, "gemma-color")
            elif re.fullmatch(pattern, key, re.I):
                if provider == "stepfun" and re.search(r"-(preview|\d{4})$", key):
                    continue
                include(model, icon)

    deepseek_icon, deepseek_pattern = families["deepseek"]
    for key, model in feed["openrouter"]["models"].items():
        if re.fullmatch("deepseek/" + deepseek_pattern, key):
            include(model, deepseek_icon)
        elif re.fullmatch(r"moonshotai/kimi-k[\d.]+(-flash|-pro|-code)?", key):
            include(model, "kimi-color")
        elif re.fullmatch(r"qwen/qwen[\d.]+-(coder-next|\d+b)", key):
            include(model, "qwen-color")

    months = defaultdict(list)
    for name, (date, icon) in sorted(models.items(), key=lambda entry: entry[1][0], reverse=True):
        months[date[:7]].append([name, icon])
    if len(models) < 100:
        raise ValueError("Incomplete models.dev catalog. Inspect provider coverage before publishing.")
    return months


if __name__ == "__main__":
    catalog = releases(json.load(sys.stdin), datetime.now(timezone.utc).date().isoformat())
    page = Path("index.html").read_text()
    encoded = json.dumps(catalog, sort_keys=True).replace("<", r"\u003c")
    output = Path(sys.argv[1])
    output.mkdir(exist_ok=True)
    (output / "index.html").write_text(page.replace("CATALOG_JSON", encoded))
    shutil.copy("og-image.png", output)
    print(f"Built {sum(map(len, catalog.values()))} models across {len(catalog)} months")
