import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv(Path(__file__).parent / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY not found in .env file")

# Notion
NOTION_TOKEN = os.getenv("NOTION_TOKEN")
NOTION_PARENT_PAGE_ID = os.getenv("NOTION_PARENT_PAGE_ID")

# YouTube channel
CHANNEL_URL = os.getenv("CHANNEL_URL", "https://www.youtube.com/@yourchannel")
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "yourchannel")

# Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
TRANSCRIPTS_DIR = DATA_DIR / "transcripts"
ANALYSES_DIR = DATA_DIR / "analyses"
OUTPUT_DIR = BASE_DIR / "output"

VIDEOS_FILE = DATA_DIR / "videos.json"
FAILED_TRANSCRIPTS_FILE = DATA_DIR / "failed_transcripts.json"
GUIDE_OUTPUT_FILE = OUTPUT_DIR / "marketing_hacks_guide.md"

# API settings
MODEL = "gpt-4o-mini"
MAX_TOKENS_PER_CHUNK = 12000
CHUNK_OVERLAP_TOKENS = 500
REQUEST_DELAY = 5  # seconds between YouTube API requests
MAX_RETRIES = 5
BACKOFF_BASE = 10  # seconds for exponential backoff

# Marketing categories
MARKETING_CATEGORIES = [
    "Content Marketing",
    "Social Media Marketing",
    "SEO & Organic Growth",
    "Email Marketing",
    "Paid Advertising",
    "Community Building",
    "Partnerships & Collaborations",
    "Product-Led Growth",
    "Influencer Marketing",
    "Referral & Word of Mouth",
    "PR & Media Coverage",
    "Branding & Positioning",
    "Conversion Optimization",
    "Pricing Strategy",
    "Launch Strategy",
    "Customer Retention",
    "Guerrilla Marketing",
    "Marketplace & Platform Growth",
    "Sales & Outbound",
    "Other",
]

# Auto-create directories
for d in [DATA_DIR, TRANSCRIPTS_DIR, ANALYSES_DIR, OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)
