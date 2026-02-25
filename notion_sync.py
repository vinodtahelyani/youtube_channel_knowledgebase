"""Sync marketing hacks to Notion — one page per category under the parent page."""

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

def _technique_blocks(idx, tech):
    """Return a list of Notion blocks representing one marketing technique."""
    blocks = []

    # Technique heading
    blocks.append(_heading(2, f"{idx}. {tech['name']}"))

    # Description
    if tech.get("description"):
        blocks.append(_paragraph([_rich(tech["description"])]))

    # Quote
    if tech.get("quote"):
        blocks.append(_quote_block(f"\"{tech['quote']}\""))

    # Metadata bullets
    meta_fields = [
        ("Founder", tech.get("founder")),
        ("Business", tech.get("business")),
        ("Impact", tech.get("impact")),
    ]
    for label, value in meta_fields:
        if value:
            blocks.append(_bulleted([_rich(f"{label}: ", bold=True), _rich(value)]))

    # Source video link
    vid_title = tech.get("source_video_title", "")
    vid_url = tech.get("source_url", "")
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
    "Content Marketing": "✍️",
    "Social Media Marketing": "📱",
    "SEO & Organic Growth": "🔍",
    "Email Marketing": "📧",
    "Paid Advertising": "💰",
    "Community Building": "🤝",
    "Partnerships & Collaborations": "🤝",
    "Product-Led Growth": "🚀",
    "Influencer Marketing": "⭐",
    "Referral & Word of Mouth": "🗣️",
    "PR & Media Coverage": "📰",
    "Branding & Positioning": "🎯",
    "Conversion Optimization": "📈",
    "Pricing Strategy": "💲",
    "Launch Strategy": "🎬",
    "Customer Retention": "🔄",
    "Guerrilla Marketing": "🥷",
    "Marketplace & Platform Growth": "🏪",
    "Sales & Outbound": "📞",
    "Other": "📌",
}


def sync_to_notion():
    """Create a category page for each marketing category and populate with techniques."""
    if not config.NOTION_TOKEN or not config.NOTION_PARENT_PAGE_ID:
        print("[notion] NOTION_TOKEN or NOTION_PARENT_PAGE_ID not set in .env — skipping.")
        return

    analyses = load_all_analyses()
    if not analyses:
        print("[notion] No analyses found. Run the analyze step first.")
        return

    # Gather techniques with source info
    all_techniques = []
    for analysis in analyses:
        vid = analysis["video_id"]
        title = analysis.get("title", "Unknown")
        for tech in analysis.get("techniques", []):
            tech["source_video_id"] = vid
            tech["source_video_title"] = title
            tech["source_url"] = f"https://www.youtube.com/watch?v={vid}"
            all_techniques.append(tech)

    # Group by category
    by_category = defaultdict(list)
    for tech in all_techniques:
        cat = tech.get("category", "Other")
        if cat not in config.MARKETING_CATEGORIES:
            cat = "Other"
        by_category[cat].append(tech)

    sorted_categories = sorted(by_category.keys(), key=lambda c: len(by_category[c]), reverse=True)

    print(f"[notion] Syncing {len(all_techniques)} techniques across {len(sorted_categories)} categories...")

    # ── Overview page ────────────────────────────────────────────────
    print("[notion] Creating Overview page...")
    overview_id = _create_page("📊 Overview — Marketing Hacks Guide", "📊")
    overview_blocks = [
        _heading(1, "Marketing Hacks Guide"),
        _paragraph([_rich(f"Compiled from {len(analyses)} founder interviews on the Starter Story YouTube channel.", italic=True)]),
        _divider(),
        _heading(2, "Stats"),
        _bulleted([_rich(f"Videos analyzed: {len(analyses)}", bold=True)]),
        _bulleted([_rich(f"Total techniques: {len(all_techniques)}", bold=True)]),
        _bulleted([_rich(f"Categories: {len(sorted_categories)}", bold=True)]),
        _divider(),
        _heading(2, "Techniques by Category"),
    ]
    for cat in sorted_categories:
        overview_blocks.append(_bulleted([_rich(f"{cat}: ", bold=True), _rich(f"{len(by_category[cat])} techniques")]))
    _append_blocks(overview_id, overview_blocks)
    time.sleep(0.4)

    # ── One page per category ────────────────────────────────────────
    for cat in tqdm(sorted_categories, desc="Creating Notion pages"):
        techniques = by_category[cat]
        icon = CATEGORY_ICONS.get(cat, "📌")
        page_id = _create_page(f"{cat} ({len(techniques)})", icon)

        blocks = [
            _heading(1, cat),
            _paragraph([_rich(f"{len(techniques)} marketing techniques in this category.", italic=True)]),
            _divider(),
        ]

        # Techniques
        for idx, tech in enumerate(techniques, 1):
            blocks.extend(_technique_blocks(idx, tech))

        # References & Links section at the end
        blocks.append(_heading(1, "References & Links"))
        blocks.append(_paragraph([_rich("Source videos for techniques in this category:", italic=True)]))

        seen_urls = set()
        for tech in techniques:
            url = tech.get("source_url", "")
            title = tech.get("source_video_title", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                blocks.append(_bulleted([_rich(title or url, link=url)]))

        _append_blocks(page_id, blocks)
        time.sleep(0.4)

    # ── Founder Index page ───────────────────────────────────────────
    print("[notion] Creating Founder Index page...")
    founder_index = defaultdict(list)
    for tech in all_techniques:
        if tech.get("founder"):
            founder_index[tech["founder"]].append(tech["name"])

    fi_id = _create_page("👤 Founder Index", "👤")
    fi_blocks = [
        _heading(1, "Founder Index"),
        _paragraph([_rich(f"{len(founder_index)} founders featured.", italic=True)]),
        _divider(),
    ]
    for founder in sorted(founder_index.keys()):
        techs = list(set(founder_index[founder]))
        label = ", ".join(techs[:5])
        if len(techs) > 5:
            label += f" … and {len(techs) - 5} more"
        fi_blocks.append(_bulleted([_rich(founder, bold=True), _rich(f" — {label}")]))

    _append_blocks(fi_id, fi_blocks)

    print(f"[notion] Done! Created {len(sorted_categories) + 2} pages under your Notion parent page.")
