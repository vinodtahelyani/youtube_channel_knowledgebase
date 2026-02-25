#!/usr/bin/env python3
"""CLI orchestrator for YouTube Channel Knowledge Extractor."""

import argparse
import sys

import config
from scraper import scrape_video_list, extract_all_transcripts
from analyzer import analyze_all_videos
from compiler import compile_guide
from notion_sync import sync_to_notion


def main():
    parser = argparse.ArgumentParser(
        description="Extract knowledge and insights from a YouTube channel"
    )
    parser.add_argument(
        "--step",
        choices=["scrape", "transcripts", "analyze", "compile", "notion", "all"],
        default="all",
        help="Which step to run (default: all)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of videos to process (for testing)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without executing",
    )
    args = parser.parse_args()

    steps = {
        "scrape": ["scrape"],
        "transcripts": ["transcripts"],
        "analyze": ["analyze"],
        "compile": ["compile"],
        "notion": ["notion"],
        "all": ["scrape", "transcripts", "analyze", "compile", "notion"],
    }
    run_steps = steps[args.step]

    if args.dry_run:
        print(f"[dry-run] Would run steps: {', '.join(run_steps)}")
        if args.limit:
            print(f"[dry-run] Limited to {args.limit} videos")
        print(f"[dry-run] Data directory: {config.DATA_DIR}")
        print(f"[dry-run] Output: {config.GUIDE_OUTPUT_FILE}")
        return

    videos = None

    if "scrape" in run_steps:
        print("\n=== Step 1: Scraping Video List ===\n")
        videos = scrape_video_list(limit=args.limit)

    if "transcripts" in run_steps:
        print("\n=== Step 2: Extracting Transcripts ===\n")
        if videos is None:
            videos = scrape_video_list(limit=args.limit)
        extract_all_transcripts(videos, limit=args.limit)

    if "analyze" in run_steps:
        print("\n=== Step 3: Analyzing with AI ===\n")
        if videos is None:
            videos = scrape_video_list(limit=args.limit)
        analyze_all_videos(videos, limit=args.limit)

    if "compile" in run_steps:
        print("\n=== Step 4: Compiling Guide ===\n")
        compile_guide()

    if "notion" in run_steps:
        print("\n=== Step 5: Syncing to Notion ===\n")
        sync_to_notion()

    print("\n=== Done! ===")


if __name__ == "__main__":
    main()
