# YouTube Channel Knowledgebase

Extract key insights and knowledge from any YouTube channel, analyze them with AI, compile into a structured guide, and sync to Notion.

Point it at any YouTube channel — it will scrape videos, pull transcripts, extract actionable insights using AI, and organize everything into a searchable knowledgebase.

## Pipeline

1. **Scrape** — Fetch video metadata from the YouTube channel using `scrapetube`
2. **Transcripts** — Extract transcripts via Playwright + notegpt.io
3. **Analyze** — Send transcripts to OpenAI (GPT-4o-mini) to extract key insights with structured output
4. **Compile** — Deduplicate and compile all techniques into a categorized Markdown guide
5. **Notion Sync** — Push the guide to Notion as organized pages (one per category)

## Setup

```bash
# Clone the repo
git clone https://github.com/vinodtahelyani/youtube_channel_knowledgebase.git
cd youtube_channel_knowledgebase

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

## Configuration

Copy `.env.example` to `.env` and fill in:

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key for transcript analysis |
| `NOTION_TOKEN` | Notion integration token (optional, for sync) |
| `NOTION_PARENT_PAGE_ID` | Notion page ID to create sub-pages under (optional) |
| `CHANNEL_URL` | YouTube channel URL to process |
| `CHANNEL_USERNAME` | YouTube channel username (without @) |

## Usage

```bash
# Run the full pipeline
python main.py

# Run a specific step
python main.py --step scrape
python main.py --step transcripts
python main.py --step analyze
python main.py --step compile
python main.py --step notion

# Limit videos (useful for testing)
python main.py --step analyze --limit 5

# Dry run
python main.py --dry-run
```

## Output

- `data/videos.json` — Video metadata
- `data/transcripts/*.json` — Individual video transcripts
- `data/analyses/*.json` — AI-extracted insights per video
- `output/knowledgebase_guide.md` — Final compiled guide

## Categories

Insights are classified into 15 categories including Strategy & Planning, Growth & Scaling, Tools & Technology, Content & Communication, Community & Networking, Monetization & Revenue, and more. Categories can be customized in `config.py`.
