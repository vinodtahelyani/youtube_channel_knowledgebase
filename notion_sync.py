"""Sync extracted knowledge to Notion — one page per category under the parent page."""

import json
import time
from collections import defaultdict

from notion_client import Client
from tqdm import tqdm

import config

notion = Client(auth=config.NOTION_TOKEN)
PARENT_ID = config.NOTION_PARENT_PAGE_ID


# ── Notion block helpers ─────────────────────────────────────────────

def _rich(text, bold=False, italic=False, color="default", link=None):
    """Build a single Notion rich-text element."""
    rt = {
        "type": "text",
        "text": {"content": text},
        "annotations": {
            "bold": bold,
            "italic": italic,
            "strikethrough": False,
            "underline": False,
            "code": False,
            "color": color,
        },
    }
    if link:
        rt["text"]["link"] = {"url": link}
    return rt


def _heading(level, text):
    key = f"heading_{level}"
    return {"object": "block", "type": key, key: {"rich_text": [_rich(text)]}}


def _paragraph(rich_texts):
    return {"object": "block", "type": "paragraph", "paragraph": {"rich_text": rich_texts}}


def _quote_block(text):
    return {"object": "block", "type": "quote", "quote": {"rich_text": [_rich(text, italic=True)]}}


def _divider():
    return {"object": "block", "type": "divider", "divider": {}}


def _bulleted(rich_texts):
    return {"object": "block", "type": "bulleted_list_item", "bulleted_list_item": {"rich_text": rich_texts}}


# ── Core helpers ─────────────────────────────────────────────────────

def _append_blocks(page_id, blocks):
    """Append blocks to a page, batching in groups of 100 (API limit)."""
    for i in range(0, len(blocks), 100):
        notion.blocks.children.append(block_id=page_id, children=blocks[i : i + 100])
        if i + 100 < len(blocks):
            time.sleep(0.4)


def _create_page(title, icon_emoji="📌"):
    """Create a child page under the parent page."""
    page = notion.pages.create(
        parent={"page_id": PARENT_ID},
        icon={"type": "emoji", "emoji": icon_emoji},
        properties={"title": {"title": [{"text": {"content": title}}]}},
    )
    return page["id"]


# ── Build blocks for one technique ───────────────────────────────────

def _insight_blocks(idx, insight):
    """Return a list of Notion blocks representing one insight."""
    blocks = []

    # Insight heading
    blocks.append(_heading(2, f"{idx}. {insight['name']}"))

    # Description
    if insight.get("description"):
        blocks.append(_paragraph([_rich(insight["description"])]))

    # Quote
    if insight.get("quote"):
        blocks.append(_quote_block(f"\"{insight['quote']}\""))

    # Metadata bullets
    meta_fields = [
        ("Speaker", insight.get("speaker")),
        ("Topic", insight.get("topic")),
        ("Impact", insight.get("impact")),
    ]
    for label, value in meta_fields:
        if value:
            blocks.append(_bulleted([_rich(f"{label}: ", bold=True), _rich(value)]))

    # Source video link
    vid_title = insight.get("source_video_title", "")
    vid_url = insight.get("source_url", "")
    if vid_url:
        blocks.append(
            _bulleted([
                _rich("Source: ", bold=True),
                _rich(vid_title or vid_url, link=vid_url),
            ])
        )

    blocks.append(_divider())
    return blocks


# ── Public API ───────────────────────────────────────────────────────

def load_all_analyses():
    analyses = []
    for f in sorted(config.ANALYSES_DIR.glob("*.json")):
        with open(f) as fh:
            analyses.append(json.load(fh))
    return analyses


CATEGORY_ICONS = {
    "Strategy & Planning": "🎯",
    "Growth & Scaling": "📈",
    "Tools & Technology": "🔧",
    "Content & Communication": "✍️",
    "Community & Networking": "🤝",
    "Monetization & Revenue": "💰",
    "Operations & Processes": "⚙️",
    "Leadership & Management": "👔",
    "Product & Development": "🚀",
    "Customer & Audience": "👥",
    "Analytics & Data": "📊",
    "Branding & Positioning": "🏷️",
    "Partnerships & Collaborations": "🤝",
    "Lessons Learned": "💡",
    "Other": "📌",
}


def sync_to_notion():
    """Create a category page for each category and populate with insights."""
    if not config.NOTION_TOKEN or not config.NOTION_PARENT_PAGE_ID:
        print("[notion] NOTION_TOKEN or NOTION_PARENT_PAGE_ID not set in .env — skipping.")
        return

    analyses = load_all_analyses()
    if not analyses:
        print("[notion] No analyses found. Run the analyze step first.")
        return

    # Gather insights with source info
    all_insights = []
    for analysis in analyses:
        vid = analysis["video_id"]
        title = analysis.get("title", "Unknown")
        for insight in analysis.get("insights", []):
            insight["source_video_id"] = vid
            insight["source_video_title"] = title
            insight["source_url"] = f"https://www.youtube.com/watch?v={vid}"
            all_insights.append(insight)

    # Group by category
    by_category = defaultdict(list)
    for insight in all_insights:
        cat = insight.get("category", "Other")
        if cat not in config.CATEGORIES:
            cat = "Other"
        by_category[cat].append(insight)

    sorted_categories = sorted(by_category.keys(), key=lambda c: len(by_category[c]), reverse=True)

    print(f"[notion] Syncing {len(all_insights)} insights across {len(sorted_categories)} categories...")

    # ── Overview page ────────────────────────────────────────────────
    print("[notion] Creating Overview page...")
    overview_id = _create_page("📊 Overview — Knowledgebase", "📊")
    overview_blocks = [
        _heading(1, "Knowledgebase Guide"),
        _paragraph([_rich(f"Compiled from {len(analyses)} videos.", italic=True)]),
        _divider(),
        _heading(2, "Stats"),
        _bulleted([_rich(f"Videos analyzed: {len(analyses)}", bold=True)]),
        _bulleted([_rich(f"Total insights: {len(all_insights)}", bold=True)]),
        _bulleted([_rich(f"Categories: {len(sorted_categories)}", bold=True)]),
        _divider(),
        _heading(2, "Insights by Category"),
    ]
    for cat in sorted_categories:
        overview_blocks.append(_bulleted([_rich(f"{cat}: ", bold=True), _rich(f"{len(by_category[cat])} insights")]))
    _append_blocks(overview_id, overview_blocks)
    time.sleep(0.4)

    # ── One page per category ────────────────────────────────────────
    for cat in tqdm(sorted_categories, desc="Creating Notion pages"):
        insights = by_category[cat]
        icon = CATEGORY_ICONS.get(cat, "📌")
        page_id = _create_page(f"{cat} ({len(insights)})", icon)

        blocks = [
            _heading(1, cat),
            _paragraph([_rich(f"{len(insights)} insights in this category.", italic=True)]),
            _divider(),
        ]

        # Insights
        for idx, insight in enumerate(insights, 1):
            blocks.extend(_insight_blocks(idx, insight))

        # References & Links section at the end
        blocks.append(_heading(1, "References & Links"))
        blocks.append(_paragraph([_rich("Source videos for insights in this category:", italic=True)]))

        seen_urls = set()
        for insight in insights:
            url = insight.get("source_url", "")
            title = insight.get("source_video_title", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                blocks.append(_bulleted([_rich(title or url, link=url)]))

        _append_blocks(page_id, blocks)
        time.sleep(0.4)

    # ── Speaker Index page ───────────────────────────────────────────
    print("[notion] Creating Speaker Index page...")
    speaker_index = defaultdict(list)
    for insight in all_insights:
        if insight.get("speaker"):
            speaker_index[insight["speaker"]].append(insight["name"])

    si_id = _create_page("👤 Speaker Index", "👤")
    si_blocks = [
        _heading(1, "Speaker Index"),
        _paragraph([_rich(f"{len(speaker_index)} speakers featured.", italic=True)]),
        _divider(),
    ]
    for speaker in sorted(speaker_index.keys()):
        items = list(set(speaker_index[speaker]))
        label = ", ".join(items[:5])
        if len(items) > 5:
            label += f" … and {len(items) - 5} more"
        si_blocks.append(_bulleted([_rich(speaker, bold=True), _rich(f" — {label}")]))

    _append_blocks(si_id, si_blocks)

    print(f"[notion] Done! Created {len(sorted_categories) + 2} pages under your Notion parent page.")
