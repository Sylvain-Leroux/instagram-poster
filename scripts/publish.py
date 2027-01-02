#!/usr/bin/env python3
"""Veroeffentlicht faellige Posts aus queue/ auf Instagram.

Jeder Post ist ein Ordner in queue/ mit:
  post.json   {"publish_at": "2026-11-24T18:30:00+01:00", "caption": "..."}
  01.jpg, 02.jpg, ...   (1 bis 10 Bilder, JPEG, max. 8 MB, am besten 1080x1350)
  story/01.jpg, ...     (optional, 1080x1920) werden nach dem Post als Story
                        veroeffentlicht. Scheitert die Story, bleibt der Post gueltig.

Reel statt Bilder: liegt reel.mp4 im Ordner (9:16, H.264/AAC, 3 bis 90 s), wird es
als Reel gepostet und danach als Video-Story. Optional in post.json:
  "thumb_offset": 2600   Titelbild, Zeitpunkt in Millisekunden
  "story": false         keine Video-Story

Erfolgreich gepostete Ordner wandern nach posted/, fehlgeschlagene nach failed/.
Nur Python-Standardbibliothek, keine Installation noetig.
"""
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_VERSION = os.environ.get("IG_API_VERSION", "v27.0")
# EAA...-Token (Unified Login / Systemnutzer) -> graph.facebook.com
# IGAA...-Token (Instagram-Login) -> graph.instagram.com
API_HOST = os.environ.get("IG_API_HOST") or (
    "graph.instagram.com" if os.environ.get("IG_ACCESS_TOKEN", "").startswith("IG")
    else "graph.facebook.com")
BASE = f"https://{API_HOST}/{API_VERSION}"
ROOT = Path(__file__).resolve().parent.parent
QUEUE, POSTED, FAILED = ROOT / "queue", ROOT / "posted", ROOT / "failed"
MAX_PER_RUN = 3
MAX_IMAGE_BYTES = 8 * 1024 * 1024
REEL = "reel.mp4"
MAX_REEL_BYTES = 95 * 1024 * 1024  # GitHub erlaubt hoechstens 100 MB pro Datei


class IGError(Exception):
    pass


def api(method, path, params, token):
    params = dict(params, access_token=token)
    data = urllib.parse.urlencode(params).encode()
    url = f"{BASE}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise IGError(f"{method} {path} -> HTTP {e.code}: {body}") from None


def wait_finished(container_id, token, tries=30, pause=5):
    for _ in range(tries):
        status = api("GET", container_id, {"fields": "status_code,status"}, token)
        code = status.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise IGError(f"Container {container_id}: {status}")
        time.sleep(pause)
    raise IGError(f"Container {container_id} wurde nicht fertig")


def image_url(repo, branch, folder, name):
    path = urllib.parse.quote(f"queue/{folder}/{name}")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"


def parse_time(meta):
    publish_at = datetime.fromisoformat(meta["publish_at"])
    if publish_at.tzinfo is None:
        raise IGError("publish_at braucht eine Zeitzone, z. B. +01:00")
    return publish_at


def validate(folder):
    meta_file = folder / "post.json"
    if not meta_file.exists():
        raise IGError("post.json fehlt")
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    caption = meta.get("caption", "")
    if len(caption) > 2200:
        raise IGError(f"Caption zu lang ({len(caption)} > 2200 Zeichen)")
    if caption.count("#") > 30:
        raise IGError("Mehr als 30 Hashtags")
    if (folder / REEL).exists():
        if (folder / REEL).stat().st_size > MAX_REEL_BYTES:
            raise IGError("reel.mp4 zu gross (> 95 MB)")
        return meta, caption, [REEL], parse_time(meta)
    images = meta.get("images") or sorted(
        p.name for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg")
    )
    if not 1 <= len(images) <= 10:
        raise IGError(f"{len(images)} Bilder, erlaubt sind 1 bis 10")
    for name in images:
        p = folder / name
        if not p.exists():
            raise IGError(f"Bild fehlt: {name}")
        if p.stat().st_size > MAX_IMAGE_BYTES:
            raise IGError(f"Bild zu gross (> 8 MB): {name}")
    return meta, caption, images, parse_time(meta)


def publish(folder, caption, images, token, user_id, repo, branch):
    urls = [image_url(repo, branch, folder.name, n) for n in images]
    if len(urls) == 1:
        container = api("POST", f"{user_id}/media",
                        {"image_url": urls[0], "caption": caption}, token)["id"]
    else:
        children = []
        for u in urls:
            cid = api("POST", f"{user_id}/media",
                      {"image_url": u, "is_carousel_item": "true"}, token)["id"]
            children.append(cid)
        for cid in children:
            wait_finished(cid, token)
        container = api("POST", f"{user_id}/media", {
            "media_type": "CAROUSEL",
            "children": ",".join(children),
            "caption": caption,
        }, token)["id"]
    wait_finished(container, token)
    return api("POST", f"{user_id}/media_publish",
               {"creation_id": container}, token)["id"]


def upload_video(container_id, file, token):
    """Laedt eine lokale Videodatei in einen Container (Resumable Upload)."""
    data = file.read_bytes()
    req = urllib.request.Request(
        f"https://rupload.facebook.com/ig-api-upload/{API_VERSION}/{container_id}",
        data=data, method="POST",
        headers={"Authorization": f"OAuth {token}", "offset": "0",
                 "file_size": str(len(data)),
                 "Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            answer = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise IGError(f"Video-Upload -> HTTP {e.code}: {body}") from None
    if not answer.get("success"):
        raise IGError(f"Video-Upload fehlgeschlagen: {answer}")


def video_container(folder, params, token, user_id, repo, branch):
    """Fertigen Video-Container erzeugen. Erst direkter Upload, sonst per URL.

    Hier wird noch nichts veroeffentlicht, ein zweiter Versuch postet also nicht doppelt.
    """
    try:
        cid = api("POST", f"{user_id}/media",
                  dict(params, upload_type="resumable"), token)["id"]
        upload_video(cid, folder / REEL, token)
        wait_finished(cid, token, tries=120)
        return cid
    except (IGError, OSError) as e:
        print(f"[HINWEIS] Direkter Upload ging nicht, versuche URL: {e}")
    cid = api("POST", f"{user_id}/media",
              dict(params, video_url=image_url(repo, branch, folder.name, REEL)),
              token)["id"]
    wait_finished(cid, token, tries=120)
    return cid


def publish_reel(folder, meta, caption, token, user_id, repo, branch):
    params = {"media_type": "REELS", "caption": caption, "share_to_feed": "true"}
    if "thumb_offset" in meta:
        params["thumb_offset"] = str(int(meta["thumb_offset"]))
    cid = video_container(folder, params, token, user_id, repo, branch)
    return api("POST", f"{user_id}/media_publish", {"creation_id": cid}, token)["id"]


def publish_video_story(folder, token, user_id, repo, branch):
    cid = video_container(folder, {"media_type": "STORIES"}, token, user_id, repo, branch)
    return [api("POST", f"{user_id}/media_publish", {"creation_id": cid}, token)["id"]]


def story_images(folder):
    d = folder / "story"
    if not d.is_dir():
        return []
    return sorted(f"story/{p.name}" for p in d.iterdir()
                  if p.suffix.lower() in (".jpg", ".jpeg"))


def publish_story(folder, images, token, user_id, repo, branch):
    ids = []
    for name in images:
        url = image_url(repo, branch, folder.name, name)
        container = api("POST", f"{user_id}/media",
                        {"image_url": url, "media_type": "STORIES"}, token)["id"]
        wait_finished(container, token)
        ids.append(api("POST", f"{user_id}/media_publish",
                       {"creation_id": container}, token)["id"])
    return ids


def move(folder, target_root, info):
    target_root.mkdir(exist_ok=True)
    (folder / "result.json").write_text(json.dumps(info, indent=2, ensure_ascii=False),
                                        encoding="utf-8")
    shutil.move(str(folder), str(target_root / folder.name))


def main():
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    user_id = os.environ.get("IG_USER_ID", "me")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    if not dry_run and not token:
        sys.exit("IG_ACCESS_TOKEN fehlt (GitHub Secret anlegen)")

    now = datetime.now(timezone.utc)
    folders = sorted(p for p in QUEUE.glob("*") if p.is_dir()) if QUEUE.exists() else []
    done, failed = 0, 0
    for folder in folders:
        if done >= MAX_PER_RUN:
            break
        try:
            meta, caption, images, publish_at = validate(folder)
        except Exception as e:  # noqa: BLE001
            print(f"[FEHLER] {folder.name}: {e}")
            if not dry_run:
                move(folder, FAILED, {"error": str(e), "at": now.isoformat()})
            failed += 1
            continue
        if publish_at > now:
            print(f"[WARTET] {folder.name} bis {publish_at.isoformat()}")
            continue
        if dry_run:
            print(f"[TEST] {folder.name}: {'Reel' if images == [REEL] else f'{len(images)} Bilder'}, waere jetzt faellig")
            for n in images:
                print("   ", image_url(repo, branch, folder.name, n))
            for n in story_images(folder):
                print("    Story:", image_url(repo, branch, folder.name, n))
            continue
        try:
            is_reel = images == [REEL]
            if is_reel:
                media_id = publish_reel(folder, meta, caption, token, user_id, repo, branch)
            else:
                media_id = publish(folder, caption, images, token, user_id, repo, branch)
            print(f"[GEPOSTET] {folder.name} -> Media-ID {media_id}")
            info = {"media_id": media_id,
                    "posted_at": datetime.now(timezone.utc).isoformat()}
            stories = [] if is_reel else story_images(folder)
            if stories or (is_reel and meta.get("story", True)):
                try:
                    if is_reel:
                        info["story_ids"] = publish_video_story(folder, token, user_id,
                                                                repo, branch)
                    else:
                        info["story_ids"] = publish_story(folder, stories, token,
                                                          user_id, repo, branch)
                    print(f"[STORY] {folder.name} -> {info['story_ids']}")
                except Exception as e:  # noqa: BLE001
                    info["story_error"] = str(e)
                    print(f"[STORY-FEHLER] {folder.name}: {e}")
            move(folder, POSTED, info)
            done += 1
        except Exception as e:  # noqa: BLE001
            print(f"[FEHLER] {folder.name}: {e}")
            move(folder, FAILED, {"error": str(e), "at": now.isoformat()})
            failed += 1
    print(f"Fertig: {done} gepostet, {failed} fehlgeschlagen")
    if failed:
        sys.exit(1)  # GitHub schickt dann eine Fehler-Mail


if __name__ == "__main__":
    main()
