# Hunter AI (Pakistan)

Product-hunting system tuned for **Pakistan**, using sites that work locally and APIs that are easy to connect.

## Bots

1. **Marketplace bot** — Daraz.pk + PriceOye.pk (no API accounts)  
2. **Social bot** — Google News (no key) + YouTube (free Google API key)  
3. **Analyzer bot** — ranks sell opportunities + Excel export  

## Easiest sources (recommended)

| Source | Key needed? | Difficulty |
|--------|-------------|------------|
| **Daraz.pk** | No | Works now |
| **PriceOye.pk** | No | Works now |
| **Google News** | No | Works now |
| **YouTube** | Free Google API key | Easy (~5 min) |

Skipped on purpose (hard accounts): Reddit, AliExpress, Amazon, eBay, X, Meta.

## Setup

```bash
copy .env.example .env
.\.venv\Scripts\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --app-dir backend
```

```bash
cd web
npm run dev
```

Open http://localhost:3000

## Optional key

### YouTube
1. https://console.cloud.google.com/  
2. Enable **YouTube Data API v3**  
3. Create **API key** → `YOUTUBE_API_KEY=...`

Zero-key hunt works with **Daraz + PriceOye + Google News**.
