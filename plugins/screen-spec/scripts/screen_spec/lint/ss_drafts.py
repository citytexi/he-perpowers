"""SS-21: `raw/`에 저장된 버전의 초안이 `drafts/`에 남아 있다 (storage-rules §4)."""
from ..compat import WARNING
from . import screens
from .core import Issue

MESSAGE = "raw/에 같은 파일명이 있다. 저장된 버전의 초안은 지운다"


def check(ctx):
    apps = set(screens.config_apps(ctx))
    if not apps:
        return
    saved = {}
    for rel in ctx.files:
        parts = rel.split("/")
        if len(parts) == 4 and parts[0] == "raw" and ctx.nfc(parts[1]) in apps:
            key = (ctx.nfc(parts[1]), ctx.nfc(parts[2]))
            saved.setdefault(key, set()).add(ctx.nfc(parts[3]))
    for rel in ctx.files:
        parts = rel.split("/")
        if len(parts) != 4 or parts[0] != "drafts":
            continue
        key = (ctx.nfc(parts[1]), ctx.nfc(parts[2]))
        if key[0] in apps and ctx.nfc(parts[3]) in saved.get(key, ()):
            yield Issue("SS-21", WARNING, rel, MESSAGE)
