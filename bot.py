"""Bot Telegram stdlib: simpan foto/video/dokumen yang dikirim ke folder inbox.

Token dibaca dari environment variable TELEGRAM_BOT_TOKEN.
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    sys.exit("TELEGRAM_BOT_TOKEN belum diatur di environment.")

API_BASE = f"https://api.telegram.org/bot{TOKEN}"
FILE_BASE = f"https://api.telegram.org/file/bot{TOKEN}"
INBOX = Path("inbox")
INBOX.mkdir(parents=True, exist_ok=True)


def api(method, params=None):
    url = f"{API_BASE}/{method}"
    data = urllib.parse.urlencode(params or {}).encode()
    request = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.load(response)
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram API {method} gagal: {payload}")
    return payload["result"]


def unique_path(filename):
    path = INBOX / Path(filename).name
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    counter = 1
    while True:
        candidate = INBOX / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def download(file_id, filename):
    file_info = api("getFile", {"file_id": file_id})
    file_path = file_info["file_path"]
    if not filename:
        filename = Path(file_path).name
    destination = unique_path(filename)
    url = f"{FILE_BASE}/{urllib.parse.quote(file_path)}"
    with urllib.request.urlopen(url, timeout=120) as response:
        destination.write_bytes(response.read())
    return destination.name


def handle_message(message):
    chat_id = message["chat"]["id"]
    file_id = None
    filename = None
    if message.get("photo"):
        photo = message["photo"][-1]
        file_id = photo["file_id"]
        filename = f"{photo.get('file_unique_id', 'photo')}.jpg"
    elif message.get("video"):
        video = message["video"]
        file_id = video["file_id"]
        filename = video.get("file_name") or f"{video.get('file_unique_id', 'video')}.mp4"
    elif message.get("document"):
        document = message["document"]
        file_id = document["file_id"]
        filename = document.get("file_name")
    if not file_id:
        return
        saved_name = download(file_id, filename)
        api("sendMessage", {"chat_id": chat_id, "text": f"Tersimpan: {saved_name}"})


def main():
    offset = None
    print("Bot berjalan, menunggu foto/video/dokumen...", flush=True)
    while True:
        try:
            params = {"timeout": 30}
            if offset is not None:
                params["offset"] = offset
            for update in api("getUpdates", params):
                offset = update["update_id"] + 1
                message = update.get("message")
                if message:
                    try:
                        handle_message(message)
                    except Exception as error:
                        print(f"Gagal menangani pesan: {error}", file=sys.stderr, flush=True)
        except Exception as error:
            print(f"Polling gagal: {error}", file=sys.stderr, flush=True)
            time.sleep(5)


if __name__ == "__main__":
    main()
