import json
import time
from datetime import datetime
from typing import Optional

import tiktoken
from openai import OpenAI
from pydantic import BaseModel, Field
from tqdm import tqdm

import config

client = OpenAI(api_key=config.OPENAI_API_KEY)
encoder = tiktoken.encoding_for_model(config.MODEL)


# --- Pydantic Schemas ---

class Insight(BaseModel):
    name: str = Field(description="Short name for the insight or technique")
    description: str = Field(description="Detailed description of how this works")
    quote: str = Field(description="Direct quote from the transcript illustrating this insight")
    category: str = Field(description=f"One of: {', '.join(config.CATEGORIES)}")
    speaker: Optional[str] = Field(default=None, description="Name of the person who shared this")
    topic: Optional[str] = Field(default=None, description="Subject or business discussed")
    impact: Optional[str] = Field(default=None, description="Measurable impact or result mentioned")


class VideoAnalysis(BaseModel):
    insights: list[Insight] = Field(description="Key insights and techniques found in this video")
    summary: str = Field(description="Brief summary of the video's key takeaways")


# --- Token Utilities ---

def count_tokens(text):
    return len(encoder.encode(text))


def chunk_text(text, max_tokens=config.MAX_TOKENS_PER_CHUNK, overlap=config.CHUNK_OVERLAP_TOKENS):
    """Split text into overlapping chunks that fit within token limits."""
    tokens = encoder.encode(text)
    if len(tokens) <= max_tokens:
        return [text]

    chunks = []
    start = 0
    while start < len(tokens):
        end = start + max_tokens
        chunk_tokens = tokens[start:end]
        chunks.append(encoder.decode(chunk_tokens))
        start = end - overlap

    return chunks


SYSTEM_PROMPT = """You are an expert knowledge analyst. Analyze the following YouTube video transcript.

Extract ALL key insights, techniques, strategies, and actionable knowledge mentioned. For each insight:
1. Give it a clear, actionable name
2. Describe how it works in detail
3. Include a direct quote from the transcript
4. Categorize it into one of these categories: {categories}
5. Identify the speaker and topic if mentioned
6. Note any measurable impact or results mentioned

Be thorough — extract every actionable insight, even small ones. Focus on specific, replicable techniques rather than generic advice."""

USER_PROMPT = """Video Title: {title}

Transcript:
{transcript}

Extract all key insights, techniques, and strategies from this transcript."""


def analyze_video(video_id, title, transcript_text):
    """Analyze a single video transcript for key insights."""
    analysis_file = config.ANALYSES_DIR / f"{video_id}.json"
    if analysis_file.exists():
        return True

    chunks = chunk_text(transcript_text)
    all_insights = []
    summaries = []

    system_msg = SYSTEM_PROMPT.format(categories=", ".join(config.CATEGORIES))

    for i, chunk in enumerate(chunks):
        chunk_label = f" (part {i+1}/{len(chunks)})" if len(chunks) > 1 else ""
        user_msg = USER_PROMPT.format(title=f"{title}{chunk_label}", transcript=chunk)

        try:
            response = client.beta.chat.completions.parse(
                model=config.MODEL,
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": user_msg},
                ],
                response_format=VideoAnalysis,
                temperature=0.3,
            )
            result = response.choices[0].message.parsed
            all_insights.extend([t.model_dump() for t in result.insights])
            summaries.append(result.summary)

        except Exception as e:
            print(f"  [error] Analysis failed for {video_id} chunk {i}: {e}")
            return str(e)

        if len(chunks) > 1 and i < len(chunks) - 1:
            time.sleep(1)

    combined = {
        "video_id": video_id,
        "title": title,
        "insights": all_insights,
        "summary": " ".join(summaries),
        "chunk_count": len(chunks),
        "analyzed_at": datetime.now().isoformat(),
    }

    with open(analysis_file, "w") as f:
        json.dump(combined, f, indent=2)

    return True


def analyze_all_videos(videos, limit=None):
    """Analyze transcripts for all videos that have been transcribed."""
    if limit:
        videos = videos[:limit]

    success_count = 0
    skip_count = 0
    fail_count = 0
    no_transcript = 0

    print(f"[analyzer] Analyzing {len(videos)} videos...")
    for video in tqdm(videos, desc="Analyzing videos"):
        vid = video["video_id"]
        title = video.get("title", "Unknown")

        analysis_file = config.ANALYSES_DIR / f"{vid}.json"
        if analysis_file.exists():
            skip_count += 1
            continue

        transcript_file = config.TRANSCRIPTS_DIR / f"{vid}.json"
        if not transcript_file.exists():
            no_transcript += 1
            continue

        with open(transcript_file) as f:
            transcript_data = json.load(f)

        transcript_text = transcript_data.get("full_text", "")
        if not transcript_text.strip():
            no_transcript += 1
            continue

        result = analyze_video(vid, title, transcript_text)
        if result is True:
            success_count += 1
        else:
            fail_count += 1

        time.sleep(1)  # Rate limit for OpenAI

    print(f"[analyzer] Analysis — new: {success_count}, skipped: {skip_count}, failed: {fail_count}, no transcript: {no_transcript}")
    return success_count, skip_count, fail_count
