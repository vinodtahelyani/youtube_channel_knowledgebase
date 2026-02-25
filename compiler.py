import json
from collections import defaultdict
from difflib import SequenceMatcher

from tqdm import tqdm

import config


def _similarity(a, b):
    """Compute string similarity ratio between two strings."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _deduplicate_techniques(techniques, threshold=0.75):
    """Remove near-duplicate techniques based on name + description similarity."""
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

    # Gather all techniques with source info
    all_techniques = []
    video_lookup = {}
    founder_index = defaultdict(list)

    for analysis in analyses:
        vid = analysis["video_id"]
        title = analysis.get("title", "Unknown")
        video_lookup[vid] = title

        for tech in analysis.get("techniques", []):
            tech["source_video_id"] = vid
            tech["source_video_title"] = title
            tech["source_url"] = f"https://www.youtube.com/watch?v={vid}"
            all_techniques.append(tech)

            founder = tech.get("founder")
            if founder:
                founder_index[founder].append(tech["name"])

    print(f"[compiler] Total techniques before dedup: {len(all_techniques)}")
    all_techniques = _deduplicate_techniques(all_techniques)
    print(f"[compiler] Total techniques after dedup: {len(all_techniques)}")

    # Group by category
    by_category = defaultdict(list)
    for tech in all_techniques:
        cat = tech.get("category", "Other")
        if cat not in config.MARKETING_CATEGORIES:
            cat = "Other"
        by_category[cat].append(tech)

    # Sort categories by number of techniques (descending)
    sorted_categories = sorted(by_category.keys(), key=lambda c: len(by_category[c]), reverse=True)

    # --- Generate Markdown ---
    lines = []

    # Header
    lines.append("# Marketing Hacks Guide: Lessons from Starter Story Founders\n")
    lines.append(f"*Compiled from {len(analyses)} founder interviews on the Starter Story YouTube channel.*\n")
    lines.append(f"**{len(all_techniques)} unique marketing techniques** across **{len(sorted_categories)} categories**\n")
    lines.append("---\n")

    # Overview Stats
    lines.append("## Overview\n")
    lines.append(f"- **Videos analyzed:** {len(analyses)}")
    lines.append(f"- **Unique techniques extracted:** {len(all_techniques)}")
    lines.append(f"- **Categories covered:** {len(sorted_categories)}")
    lines.append(f"- **Founders featured:** {len(founder_index)}\n")

    # Top categories
    lines.append("### Top Categories by Technique Count\n")
    lines.append("| Category | Techniques |")
    lines.append("|----------|-----------|")
    for cat in sorted_categories:
        lines.append(f"| {cat} | {len(by_category[cat])} |")
    lines.append("")

    # Table of Contents
    lines.append("## Table of Contents\n")
    for i, cat in enumerate(sorted_categories, 1):
        anchor = cat.lower().replace(" ", "-").replace("&", "").replace("/", "")
        lines.append(f"{i}. [{cat}](#{anchor}) ({len(by_category[cat])} techniques)")
    lines.append(f"{len(sorted_categories) + 1}. [Founder Index](#founder-index)")
    lines.append("")
    lines.append("---\n")

    # Techniques by Category
    for cat in sorted_categories:
        techniques = by_category[cat]
        lines.append(f"## {cat}\n")
        lines.append(f"*{len(techniques)} techniques in this category.*\n")

        for j, tech in enumerate(techniques, 1):
            lines.append(f"### {j}. {tech['name']}\n")

            if tech.get("description"):
                lines.append(f"{tech['description']}\n")

            if tech.get("quote"):
                lines.append(f"> \"{tech['quote']}\"\n")

            details = []
            if tech.get("founder"):
                details.append(f"**Founder:** {tech['founder']}")
            if tech.get("business"):
                details.append(f"**Business:** {tech['business']}")
            if tech.get("impact"):
                details.append(f"**Impact:** {tech['impact']}")
            if tech.get("source_video_title"):
                details.append(f"**Source:** [{tech['source_video_title']}]({tech.get('source_url', '')})")

            if details:
                lines.append(" | ".join(details) + "\n")

            lines.append("---\n")

    # Founder Index
    lines.append("## Founder Index\n")
    for founder in sorted(founder_index.keys()):
        techniques = founder_index[founder]
        unique_techniques = list(set(techniques))
        lines.append(f"- **{founder}**: {', '.join(unique_techniques[:5])}")
        if len(unique_techniques) > 5:
            lines.append(f"  ...and {len(unique_techniques) - 5} more")
    lines.append("")

    # Footer
    lines.append("---\n")
    lines.append("*This guide was automatically generated by analyzing Starter Story YouTube channel transcripts using AI.*\n")

    guide_text = "\n".join(lines)

    with open(config.GUIDE_OUTPUT_FILE, "w") as f:
        f.write(guide_text)

    print(f"[compiler] Guide saved to {config.GUIDE_OUTPUT_FILE} ({len(guide_text):,} characters)")
    return config.GUIDE_OUTPUT_FILE
