import json
import time
import re
from datetime import datetime

import scrapetube
from playwright.sync_api import sync_playwright
from tqdm import tqdm

import config

NOTEGPT_URL = "https://notegpt.io/youtube-transcript-generator"


def scrape_video_list(limit=None):
    """Scrape all video metadata from the configured YouTube channel."""
    if config.VIDEOS_FILE.exists():
        print(f"[scraper] {config.VIDEOS_FILE} already exists, loading cached data.")
        with open(config.VIDEOS_FILE) as f:
            videos = json.load(f)
        print(f"[scraper] Loaded {len(videos)} videos from cache.")
        if limit:
            return videos[:limit]
        return videos

    print(f"[scraper] Scraping video list from @{config.CHANNEL_USERNAME}...")
    raw_videos = scrapetube.get_channel(
        channel_username=config.CHANNEL_USERNAME, sort_by="newest"
    )

    videos = []
    for v in tqdm(raw_videos, desc="Fetching video list"):
        video_data = {
            "video_id": v["videoId"],
            "title": v.get("title", {}).get("runs", [{}])[0].get("text", "Unknown"),
            "url": f"https://www.youtube.com/watch?v={v['videoId']}",
            "published": v.get("publishedTimeText", {}).get("simpleText", ""),
            "views": v.get("viewCountText", {}).get("simpleText", ""),
            "length": v.get("lengthText", {}).get("simpleText", ""),
            "thumbnail": v.get("thumbnail", {}).get("thumbnails", [{}])[-1].get("url", ""),
        }
        videos.append(video_data)

    with open(config.VIDEOS_FILE, "w") as f:
        json.dump(videos, f, indent=2)

    print(f"[scraper] Saved {len(videos)} videos to {config.VIDEOS_FILE}")
    if limit:
        return videos[:limit]
    return videos


def _load_failed_transcripts():
    if config.FAILED_TRANSCRIPTS_FILE.exists():
        with open(config.FAILED_TRANSCRIPTS_FILE) as f:
            return json.load(f)
    return {}


def _save_failed_transcripts(failed):
    with open(config.FAILED_TRANSCRIPTS_FILE, "w") as f:
        json.dump(failed, f, indent=2)


def _extract_transcript_playwright(page, video_id):
    """Use an existing Playwright page to extract transcript from notegpt.io."""
    url = f"https://www.youtube.com/watch?v={video_id}"

    # Navigate to notegpt
    page.goto(NOTEGPT_URL, timeout=30000)
    page.wait_for_load_state("networkidle")

    # Fill URL
    inp = page.query_selector('input[placeholder*="Paste the YouTube"]')
    if not inp:
        return None, "Could not find input field on notegpt.io"
    inp.fill(url)

    # Click Generate Transcript
    btn = page.query_selector('button:has-text("Generate Transcript")')
    if not btn:
        return None, "Could not find Generate button"
    btn.click()

    # Wait for transcript segments to appear (poll up to 90s for longer videos)
    max_wait = 90
    poll_interval = 3
    waited = 0
    segments = []
    while waited < max_wait:
        page.wait_for_timeout(poll_interval * 1000)
        waited += poll_interval
        segments = page.query_selector_all('div.group.rounded-2xl')
        if segments:
            break
        # Check if still extracting (progress bar visible)
        body_text = page.inner_text('body')
        if 'Extracting content' not in body_text and waited > 15:
            break  # Not loading anymore, no point waiting

    if not segments:
        return None, "No transcript segments found"

    parsed = []
    for seg in segments:
        text = seg.inner_text().strip()
        if not text:
            continue
        # First line is usually the timestamp like "00:00"
        lines = text.split("\n", 1)
        timestamp = ""
        content = text
        if len(lines) == 2 and re.match(r"^\d{1,2}:\d{2}", lines[0].strip()):
            timestamp = lines[0].strip()
            content = lines[1].strip()
        parsed.append({"timestamp": timestamp, "text": content})

    if not parsed:
        return None, "Parsed 0 segments"

    full_text = " ".join(s["text"] for s in parsed)
    return {
        "video_id": video_id,
        "segments": parsed,
        "full_text": full_text,
        "fetched_at": datetime.now().isoformat(),
    }, None


def extract_all_transcripts(videos, limit=None):
    """Extract transcripts for all videos using Playwright + notegpt.io."""
    if limit:
        videos = videos[:limit]

    failed = _load_failed_transcripts()
    success_count = 0
    skip_count = 0
    fail_count = 0

    # Filter to only videos that need transcripts
    to_fetch = []
    for video in videos:
        vid = video["video_id"]
        if (config.TRANSCRIPTS_DIR / f"{vid}.json").exists():
            skip_count += 1
        else:
            to_fetch.append(video)

    if not to_fetch:
        print(f"[scraper] All {skip_count} transcripts already cached. Nothing to do.")
        return success_count, skip_count, fail_count

    print(f"[scraper] Extracting transcripts: {len(to_fetch)} to fetch, {skip_count} cached.")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        fetched_this_batch = 0
        for video in tqdm(to_fetch, desc="Extracting transcripts"):
            vid = video["video_id"]
            title = video.get("title", "")

            data, error = _extract_transcript_playwright(page, vid)
            if data:
                with open(config.TRANSCRIPTS_DIR / f"{vid}.json", "w") as f:
                    json.dump(data, f, indent=2)
                success_count += 1
            else:
                fail_count += 1
                failed[vid] = {
                    "title": title,
                    "error": error,
                    "timestamp": datetime.now().isoformat(),
                }
                print(f"  [fail] {title}: {error}")

            fetched_this_batch += 1
            if fetched_this_batch % 10 == 0:
                print(f"\n  [pause] Completed {fetched_this_batch}/{len(to_fetch)} — cooling down 60s...")
                _save_failed_transcripts(failed)  # save progress
                time.sleep(60)
            else:
                time.sleep(config.REQUEST_DELAY)

        browser.close()

    _save_failed_transcripts(failed)
    print(f"[scraper] Transcripts — new: {success_count}, skipped: {skip_count}, failed: {fail_count}")
    return success_count, skip_count, fail_count
