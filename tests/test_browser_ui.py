"""Real Chromium UI verification with an isolated library and bounded server."""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HOME = ROOT / "tests" / "_browser_test_home"
MEDIA = ROOT / "tests" / "_browser_test_files"
SMALL = ROOT / "tests" / "_browser_small_folder"
ADDED = ROOT / "tests" / "_browser_added_folder"
ARTIFACTS = ROOT / "tests" / "_browser_artifacts"
for path in (HOME, MEDIA, SMALL, ADDED, ARTIFACTS):
    if path.exists():
        shutil.rmtree(path)
for path in (HOME, MEDIA, SMALL, ADDED, ARTIFACTS):
    path.mkdir(parents=True)
(MEDIA / "nested" / "deeper").mkdir(parents=True)
os.environ["SIM_HOME"] = str(HOME)

import imageio_ffmpeg
import uvicorn
from PIL import Image
from playwright.sync_api import expect, sync_playwright
from sim import api, db, scanner

Image.new("RGB", (320, 240), (30, 100, 210)).save(MEDIA / "nested" / "changing.png")
Image.new("RGB", (160, 120), (90, 180, 110)).save(SMALL / "solo.png")
Image.new("RGB", (160, 120), (220, 130, 30)).save(ADDED / "added.png")
ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
subprocess.run([
    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=12", "-t", "2",
    "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", str(MEDIA / "sample.webm"),
], check=True, timeout=60)
audio_paths = {
    ".wav": MEDIA / "tone.wav",
    ".mp3": MEDIA / "nested" / "tone.mp3",
    ".flac": MEDIA / "nested" / "deeper" / "tone.flac",
    ".opus": MEDIA / "nested" / "deeper" / "tone.opus",
}
audio_codecs = {
    ".wav": ["-c:a", "pcm_s16le"],
    ".mp3": ["-c:a", "libmp3lame", "-b:a", "128k"],
    ".flac": ["-c:a", "flac"],
    ".opus": ["-c:a", "libopus", "-b:a", "64k"],
}
for index, (ext, path) in enumerate(audio_paths.items()):
    subprocess.run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"sine=frequency={440 + index * 110}:duration=2",
        "-ar", "48000", "-ac", "1", *audio_codecs[ext], str(path),
    ], check=True, timeout=60)

db.init_db()
for root in (MEDIA, SMALL):
    thread, _ = scanner.add_folder(str(root), deep=True)
    thread.join(timeout=60)
    assert not thread.is_alive()
for _ in range(300):
    rows = db.get_db().execute("SELECT thumb_state FROM images").fetchall()
    if len(rows) == 7 and all(row[0] == 1 for row in rows):
        break
    time.sleep(0.1)
else:
    raise AssertionError("Thumbnails were not ready")

config = uvicorn.Config(api.app, host="127.0.0.1", port=8765, log_level="warning", access_log=False)
server = uvicorn.Server(config)
server_thread = threading.Thread(target=server.run, daemon=True)
server_thread.start()
for _ in range(200):
    if server.started:
        break
    time.sleep(0.05)
else:
    raise RuntimeError("Test server did not start")

console_errors = []
page_errors = []
http_errors = []
metrics = None
try:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=["--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("response", lambda response: http_errors.append(f"{response.status} {response.url}") if response.status >= 400 else None)

        def folder_row(name):
            label = page.locator(".folder-label", has_text=re.compile(rf"^{re.escape(name)}$"))
            return page.locator("#folders .folder-row").filter(has=label)

        def media_cell(filename):
            caption = page.locator(".cap", has_text=re.compile(rf"^{re.escape(filename)}$"))
            return page.locator(".cell").filter(has=caption)

        def hk_advance_to(filename):
            for _ in range(10):
                current = page.locator("#hk-name").inner_text()
                if filename in current:
                    return
                page.locator("#hk-keep").click()
                page.wait_for_function(
                    "previous => document.querySelector('#hk-name').innerText !== previous", arg=current)
            raise AssertionError(f"Housekeeping did not reach {filename}: {page.locator('#hk-name').inner_text()}")

        page.goto("http://127.0.0.1:8765", wait_until="networkidle")
        expect(page.locator(".cell")).to_have_count(7)
        expect(page.locator(".cell.is-video")).to_have_count(1)
        expect(page.locator(".cell.is-audio")).to_have_count(4)
        page.evaluate("window.__qaMarker = 'no-reload'")
        page.screenshot(path=str(ARTIFACTS / "01-grid-audio.png"), full_page=True)

        # Roots begin collapsed, sort by recursive size, and expose nested levels on demand.
        expect(page.locator("#folders > .folder-row")).to_have_count(2)
        expect(page.locator("#folders .folder-row")).to_have_count(2)
        assert page.locator("#folders > .folder-row .folder-label").all_inner_texts() == [MEDIA.name, SMALL.name]
        expect(folder_row(MEDIA.name).locator(".n")).to_have_text("6")
        expect(folder_row(SMALL.name).locator(".n")).to_have_text("1")
        expect(folder_row("nested")).to_have_count(0)
        folder_row(MEDIA.name).locator(".folder-toggle").click()
        expect(folder_row("nested")).to_be_visible()
        expect(folder_row("nested").locator(".n")).to_have_text("4")
        expect(folder_row("deeper")).to_have_count(0)
        folder_row("nested").locator(".folder-toggle").click()
        expect(folder_row("deeper")).to_be_visible()
        expect(folder_row("deeper").locator(".n")).to_have_text("2")
        folder_row("nested").locator(".folder-toggle").click()
        expect(folder_row("deeper")).to_have_count(0)
        folder_row("nested").locator(".folder-toggle").click()
        expect(folder_row("deeper")).to_be_visible()
        folder_row(MEDIA.name).locator(".folder-toggle").click()
        expect(folder_row("nested")).to_have_count(0)
        folder_row(MEDIA.name).locator(".folder-toggle").click()
        expect(folder_row("nested")).to_be_visible()
        folder_row("nested").locator(".folder-toggle").click()
        expect(folder_row("deeper")).to_be_visible()

        # Right-click rename changes the real folder, its descendants, and the visible tree.
        folder_row("nested").click(button="right")
        expect(page.locator("#folder-menu")).to_be_visible()
        expect(page.locator(".cell")).to_have_count(4)
        page.screenshot(path=str(ARTIFACTS / "02-folder-context-menu.png"), full_page=True)
        page.locator("#folder-menu-rename").click()
        expect(page.locator("#dlg")).to_be_visible()
        page.locator("#d-folder-name").fill("renamed")
        with page.expect_response(lambda response: response.url.endswith("/rename") and response.status == 200):
            page.locator("#dlg-ok").click()
        expect(page.locator("#dlg")).not_to_be_visible()
        expect(folder_row("renamed")).to_be_visible()
        assert not (MEDIA / "nested").exists() and (MEDIA / "renamed" / "deeper").is_dir()
        assert page.evaluate("window.__qaMarker") == "no-reload"

        # The topbar button performs the same real rename in the opposite direction of navigation.
        page.locator("#btn-rename-folder").click()
        page.locator("#d-folder-name").fill("organized")
        with page.expect_response(lambda response: response.url.endswith("/rename") and response.status == 200):
            page.locator("#dlg-ok").click()
        expect(page.locator("#dlg")).not_to_be_visible()
        expect(folder_row("organized")).to_be_visible()
        assert (MEDIA / "organized" / "deeper" / "tone.opus").exists()
        assert page.evaluate("window.__qaMarker") == "no-reload"
        page.screenshot(path=str(ARTIFACTS / "03-expanded-renamed-tree.png"), full_page=True)
        topbar_metrics = page.locator("#topbar").evaluate("el => ({scroll: el.scrollWidth, client: el.clientWidth})")
        assert topbar_metrics["scroll"] <= topbar_metrics["client"], topbar_metrics

        # Every main view remains reachable and visibly active.
        for view in ("uncaptioned", "duplicates", "large", "no_meta", "trashed", "all"):
            target = page.locator(f'#views .vitem[data-view="{view}"]')
            with page.expect_response(lambda response: "/api/images?" in response.url and response.status == 200):
                target.click()
            expect(target).to_have_class(re.compile(r"\bactive\b"))
        expect(page.locator(".cell")).to_have_count(7)

        # Settings: availability, selection, persistence, and visual layout.
        page.locator("#btn-settings").click()
        expect(page.locator("#settings-page")).to_be_visible()
        sage_available = page.evaluate("fetch('/api/settings').then(r => r.json()).then(s => s.sage_available)")
        attention = "sage" if sage_available else "sdpa"
        sage_disabled = page.locator('#set-attention option[value="sage"]').evaluate("option => option.disabled")
        assert sage_disabled == (not sage_available), (sage_available, sage_disabled)
        page.locator("#set-attention").select_option(attention)
        page.screenshot(path=str(ARTIFACTS / "04-settings.png"), full_page=True)
        page.locator("#settings-save").click()
        expect(page.locator("#settings-page")).to_be_hidden()
        page.locator("#btn-settings").click()
        expect(page.locator("#set-attention")).to_have_value(attention)
        page.locator("#settings-close").click()
        expect(page.locator("#settings-page")).to_be_hidden()

        # Open the parent folder to exercise all six media files together.
        folder_row(MEDIA.name).locator(".folder-label").click()
        expect(page.locator(".cell")).to_have_count(6)

        # Open, play, and close a real WebM; closing must stop and clear it.
        page.locator(".cell.is-video").click()
        expect(page.locator("#lightbox")).to_be_visible()
        expect(page.locator("#lb-video")).to_be_visible()
        page.locator("#lb-video").evaluate("video => video.play()")
        page.wait_for_function("document.querySelector('#lb-video').currentTime > 0.1")
        assert page.locator("#lb-video").evaluate("video => video.readyState") >= 2
        expect(page.locator("#lb-video-error")).to_be_hidden()
        page.screenshot(path=str(ARTIFACTS / "05-video-playing.png"), full_page=True)
        page.locator("#lb-close").click()
        expect(page.locator("#lightbox")).to_be_hidden()
        assert page.locator("#lb-video").evaluate("video => video.paused && !video.getAttribute('src')")

        # All four audio formats really decode and advance in Chromium.
        for ext in (".wav", ".mp3", ".flac", ".opus"):
            media_cell(f"tone{ext}").click()
            expect(page.locator("#lightbox")).to_be_visible()
            expect(page.locator("#lb-audio")).to_be_visible()
            expect(page.locator("#lb-audio-player")).to_be_visible()
            page.wait_for_function("document.querySelector('#lb-audio-icon').naturalWidth === 256")
            page.locator("#lb-audio-player").evaluate("audio => audio.play()")
            page.wait_for_function("document.querySelector('#lb-audio-player').currentTime > 0.1")
            assert page.locator("#lb-audio-player").evaluate("audio => audio.readyState") >= 2
            expect(page.locator("#lb-video-error")).to_be_hidden()
            expect(page.locator("#lb-meta")).to_contain_text(ext[1:].upper())
            if ext == ".wav":
                page.screenshot(path=str(ARTIFACTS / "06-audio-playing.png"), full_page=True)
            page.locator("#lb-close").click()
            expect(page.locator("#lightbox")).to_be_hidden()
            assert page.locator("#lb-audio-player").evaluate("audio => audio.paused && !audio.getAttribute('src')")

        # Housekeeping supports audio and video and cleans both players up on exit.
        page.locator("#btn-housekeeping").click()
        expect(page.locator("#hk")).to_be_visible()
        hk_advance_to("sample.webm")
        expect(page.locator("#hk-video")).to_be_visible()
        page.locator("#hk-video").evaluate("video => video.play()")
        page.wait_for_function("document.querySelector('#hk-video').currentTime > 0.1")
        hk_advance_to("tone.wav")
        expect(page.locator("#hk-audio")).to_be_visible()
        page.locator("#hk-audio-player").evaluate("audio => audio.play()")
        page.wait_for_function("document.querySelector('#hk-audio-player').currentTime > 0.1")
        assert page.locator("#hk-audio-player").evaluate("audio => audio.readyState") >= 2
        page.screenshot(path=str(ARTIFACTS / "07-housekeeping-audio.png"), full_page=True)
        page.locator("#hk-exit").click()
        expect(page.locator("#hk")).to_be_hidden()
        assert page.locator("#hk-video").evaluate("video => video.paused && !video.getAttribute('src')")
        assert page.locator("#hk-audio-player").evaluate("audio => audio.paused && !audio.getAttribute('src')")

        # Add a folder through the visible dialog; no page reload is allowed.
        page.locator("#btn-add-folder").click()
        page.locator("#d-path").fill(str(ADDED))
        page.locator("#dlg-ok").click()
        expect(page.locator("#dlg")).not_to_be_visible()
        expect(folder_row(ADDED.name)).to_be_visible(timeout=15000)
        expect(page.locator(".cell")).to_have_count(1, timeout=15000)
        expect(page.locator("#count")).to_contain_text("1 shown / 1 total", timeout=15000)
        assert page.evaluate("window.__qaMarker") == "no-reload"

        # Default removal is library-only and leaves the imported file intact.
        page.locator("#btn-remove-folder").click()
        expect(page.locator("#dlg")).to_be_visible()
        expect(page.locator('input[name="remove-mode"][value="library"]')).to_be_checked()
        page.screenshot(path=str(ARTIFACTS / "08-remove-library.png"), full_page=True)
        page.locator("#dlg-ok").click()
        expect(page.locator("#dlg")).not_to_be_visible()
        expect(folder_row(ADDED.name)).to_have_count(0)
        assert (ADDED / "added.png").exists()
        assert page.evaluate("window.__qaMarker") == "no-reload"

        # Permanent removal requires the exact path and a second confirmation.
        folder_row(MEDIA.name).locator(".folder-label").click()
        page.locator("#btn-remove-folder").click()
        page.locator('input[name="remove-mode"][value="disk"]').check()
        expect(page.locator("#remove-disk-confirm")).to_be_visible()
        page.locator("#d-remove-path").fill(str(MEDIA))
        page.screenshot(path=str(ARTIFACTS / "09-remove-disk.png"), full_page=True)
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("#dlg-ok").click()
        expect(page.locator("#dlg")).not_to_be_visible()
        expect(folder_row(MEDIA.name)).to_have_count(0)
        assert not MEDIA.exists()
        assert page.evaluate("window.__qaMarker") == "no-reload"

        metrics = page.evaluate("""() => ({
          resources: performance.getEntriesByType('resource').length,
          transferBytes: performance.getEntriesByType('resource').reduce((n, r) => n + (r.transferSize || 0), 0),
          domContentLoadedMs: performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd,
          horizontalOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth
        })""")
        assert not metrics["horizontalOverflow"], metrics
        browser.close()
finally:
    server.should_exit = True
    server_thread.join(timeout=15)
    assert not server_thread.is_alive(), "Temporary server did not stop"

assert not page_errors, page_errors
assert not console_errors, console_errors
assert not http_errors, http_errors
print("BROWSER TREE + RENAME + AUDIO + VIDEO + FOLDER UI TESTS OK")
print("Performance:", metrics)
print("Console errors: 0; page errors: 0; HTTP errors/404s: 0")
print("Screenshots:", ARTIFACTS)
