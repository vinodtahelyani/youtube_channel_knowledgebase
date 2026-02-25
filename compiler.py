import json
from collections import defaultdict
from difflib import SequenceMatcher

from tqdm import tqdm

import config


def _similarity(a, b):
    """Compute string similarity ratio between two strings."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _deduplicate_insights(insights, threshold=0.75):
    """Remove near-duplicate insights based on name + description similarity."""
    unique = []
    for tech in techniques:
        is_dup = False
        for existing in unique:
            name_sim = _similarity(tech["name"], existing["name"])
            desc_sim = _similarity(
                tech.get("description", "")[:200],
                existing.get("description", "")[:200],
            )
            if name_sim > threshold or (name_sim > 0.5 and desc_sim > threshold):
                # Keep the one with more detail
                if len(tech.get("description", "")) > len(existing.get("description", "")):
                    unique.remove(existing)
                    unique.append(tech)
                is_dup = True
                break
        if not is_dup:
            unique.append(tech)
    return unique


def load_all_analyses():
    """Load all analysis JSON files."""
    analyses = []
    for f in sorted(config.ANALYSES_DIR.glob("*.json")):
        with open(f) as fh:
            analyses.append(json.load(fh))
    return analyses


def compile_guide():
    """Compile all analyses into a structured markdown guide."""
    analyses = load_all_analyses()
    if not analyses:
        print("[compiler] No analyses found. Run the analyze step first.")
        return

    print(f"[compiler] Compiling guide from {len(analyses)} video analyses...")

    # Gather all insights with source info
    all_insights = []
    video_lookup = {}
    speaker_index = defaultdict(list)

    for analysis in analyses:
        vid = analysis["video_id"]
        title = analysis.get("title", "Unknown")
        video_lookup[vid] = title

        for insight in analysis.get("insights", []):
            insight["source_video_id"] = vid
            insight["source_video_title"] = title
            insight["source_url"] = f"https://www.youtube.com/watch?v={vid}"
            all_insights.append(insight)

            speaker = insight.get("speaker")
            if speaker:
                speaker_index[speaker].append(insight["name"])

    print(f"[compiler] Total insights before dedup: {len(all_insights)}")
    all_insights = _deduplicate_insights(all_insights)
    print(f"[compiler] Total insights after dedup: {len(all_insights)}")

    # Group by category
    by_category = defaultdict(list)
    for insight in all_insights:
        cat = insight.get("category", "Other")
        if cat not in config.CATEGORIES:
            cat = "Other"
        by_category[cat].append(insight)

    # Sort categories by number of techniques (descending)
    sorted_categories = sorted(by_category.keys(), key=lambda c: len(by_category[c]), reverse=True)

    # --- Generate Markdown ---
    lines = []

    # Header
    lines.append("# Knowledgebase Guide\n")
    lines.append(f"*Compiled from {len(analyses)} videos.*\n")
    lines.append(f"**{len(all_insights)} unique insights** across **{len(sorted_categories)} categories**\n")
    lines.append("---\n")

    # Overview Stats
    lines.append("## Overview\n")
    lines.append(f"- **Videos analyzed:** {len(analyses)}")
    lines.append(f"- **Unique insights extracted:** {len(all_insights)}")
    lines.append(f"- **Categories covered:** {len(sorted_categories)}")
    lines.append(f"- **Speakers featured:** {len(speaker_index)}\n")

    # Top categories
    lines.append("### Top Categories by Insight Count\n")
    lines.append("| Category | Insights |")
    lines.append("|----------|---------|")
    for cat in sorted_categories:
        lines.append(f"| {cat} | {len(by_category[cat])} |")
    lines.append("")

    # Table of Contents
    lines.append("## Table of Contents\n")
    for i, cat in enumerate(sorted_categories, 1):
        anchor = cat.lower().replace(" ", "-").replace("&", "").replace("/", "")
        lines.append(f"{i}. [{cat}](#{anchor}) ({len(by_category[cat])} insights)")
    lines.append(f"{len(sorted_categories) + 1}. [Speaker Index](#speaker-index)")
    lines.append("")
    lines.append("---\n")

    # Insights by Category
    for cat in sorted_categories:
        insights = by_category[cat]
        lines.append(f"## {cat}\n")
        lines.append(f"*{len(insights)} insights in this category.*\n")

        for j, insight in enumerate(insights, 1):
            lines.append(f"### {j}. {insight['name']}\n")

            if insight.get("description"):
                lines.append(f"{insight['description']}\n")

            if insight.get("quote"):
                lines.append(f"> \"{insight['quote']}\"\n")

            details = []
            if insight.get("speaker"):
                details.append(f"**Speaker:** {insight['speaker']}")
            if insight.get("topic"):
                details.append(f"**Topic:** {insight['topic']}")
            if insight.get("impact"):
                details.append(f"**Impact:** {insight['impact']}")
            if insight.get("source_video_title"):
                details.append(f"**Source:** [{insight['source_video_title']}]({insight.get('source_url', '')})")

            if details:
                lines.append(" | ".join(details) + "\n")

            lines.append("---\n")

    # Speaker Index
    lines.append("## Speaker Index\n")
    for speaker in sorted(speaker_index.keys()):
        insights = speaker_index[speaker]
        unique_insights = list(set(insights))
        lines.append(f"- **{speaker}**: {', '.join(unique_insights[:5])}")
        if len(unique_insights) > 5:
            lines.append(f"  ...and {len(unique_insights) - 5} more")
    lines.append("")

    # Footer
    lines.append("---\n")
    lines.append("*This guide was automatically generated by analyzing YouTube channel transcripts using AI.*\n")

    guide_text = "\n".join(lines)

    with open(config.GUIDE_OUTPUT_FILE, "w") as f:
        f.write(guide_text)

    print(f"[compiler] Guide saved to {config.GUIDE_OUTPUT_FILE} ({len(guide_text):,} characters)")
    return config.GUIDE_OUTPUT_FILE
