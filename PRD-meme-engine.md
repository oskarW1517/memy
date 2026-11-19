# PRD-meme-engine.md

# 1. Executive Summary

Meme Engine is a local-first, human-mimic meme intelligence and automation system built in Python. The system scrapes high-quality memes from selected platforms, extracts metadata and semantic meaning, stores the content in a hybrid searchable database, detects duplicates and variants, and prepares the foundation for future automated reposting workflows.

The system prioritizes:

* Human-like browser behavior over speed.
* Content quality over scraping volume.
* Long-lived browser identities over disposable sessions.
* Modular architecture over monolithic scripts.
* Local execution and local AI over cloud APIs.

V1 scope:

* Scraping from:

  * 9gag.com
  * jebzdzidy.pl
* Human-mimic Selenium browsing.
* Persistent browser profiles and cookies.
* OCR and language detection.
* Hybrid duplicate detection.
* NSFW tagging.
* Local metadata + vector storage.
* Manual execution.
* Simple HTML/Flask dashboard.
* Human intervention flows.

Future scope:

* Upload automation.
* Multi-account support.
* Behavioral automation.
* Social interaction simulation.
* Video understanding.
* AI-assisted ranking.
* Automated scheduling.

---
2. for cursor 
Before creating or modifying any file:
- verify the planned change matches the PRD,
- verify the folder structure matches the PRD,
- verify naming conventions match the PRD.

Do not invent new architecture patterns.
Do not merge modules unless the PRD explicitly allows it.
Do not replace filesystem-first storage.
Do not switch away from Selenium.
Do not introduce cloud APIs.
Do not replace local AI with hosted AI.

Build the project block-by-block exactly as described in the Build Plan section.
After each block:
- summarize what was built,
- list changed files,
- list unresolved problems,
- suggest a git commit message,
- stop and wait for confirmation.
```

---

# 3. Goals and Non-Goals

## Goals

### Human-Mimic Scraping

The system must behave similarly to a normal human user:

* headed browser only,
* persistent profiles,
* cookies preserved,
* viewport persistence,
* random mouse movement,
* random delays,
* natural scrolling,
* natural timing simulation.

### High-Quality Meme Intelligence

The system must:

* detect meme language,
* OCR meme text,
* store metadata,
* detect duplicates,
* detect variants,
* classify NSFW content,
* build future-ready semantic search.

### Local-First Architecture

The entire system must run locally:

* local filesystem,
* local database,
* local vector storage,
* local embeddings,
* optional local Ollama integration.

### Modular Architecture

The system must be split into modules:

* scraper,
* browser manager,
* analyzer,
* duplicate engine,
* uploader,
* ranking engine,
* dashboard,
* scheduler.

### Human Intervention Flows

When blocked by:

* captcha,
* login wall,
* cookie wall,
* suspicious browser checks,
* duplicate ambiguity,

the system must pause and wait for a human.

---

## Non-Goals

### Performance Optimization

V1 does NOT optimize for:

* speed,
* concurrency,
* distributed scraping,
* massive scale.

### Full Automation

V1 does NOT include:

* autonomous commenting,
* autonomous liking,
* proxy rotation,
* fingerprint spoofing,
* advanced anti-bot evasion.

### Cloud Infrastructure

V1 does NOT include:

* Kubernetes,
* Docker orchestration,
* cloud storage,
* hosted databases,
* hosted AI APIs.

---

# 4. Architecture Overview

## Core Philosophy

The project behaves like a careful human curator, not a high-speed scraper.

Every account behaves as a persistent individual user:

* same browser profile,
* same cookies,
* same browsing history,
* same local storage,
* same timing patterns.

The system is filesystem-first.
Databases store metadata and vectors.
Media files live on disk.

---

## Technology Stack

### Core

| Component          | Technology                           |
| ------------------ | ------------------------------------ |
| Language           | Python 3.12+                         |
| Environment        | venv                                 |
| Version Control    | git                                  |
| Browser Automation | Selenium                             |
| Browser            | Chrome                               |
| OCR                | EasyOCR primary + Tesseract fallback |
| Vector Embeddings  | CLIP                                 |
| Database           | SQLite + sqlite-vec / sqlite-vss     |
| Vector Search      | SQLite-native vector search          |
| Embeddings         | CLIP                                 |
| Dashboard          | Flask + HTML                         |
| AI                 | Optional Ollama                      |

---

## System Modules

### browser_manager/

Responsible for:

* profile handling,
* session persistence,
* cookies,
* browser startup,
* human mimic timing,
* browser state recovery.

### scraper/

Responsible for:

* site navigation,
* meme extraction,
* metadata scraping,
* media downloading.

### analyzer/

Responsible for:

* OCR,
* language detection,
* NSFW tagging,
* metadata cleaning,
* embedding generation.

### duplicate_engine/

Responsible for:

* exact duplicate detection,
* variant detection,
* similarity search,
* collection grouping.

### uploader/

Future module.
Responsible for:

* upload scheduling,
* account actions,
* repost prevention,
* ranking selection.

### dashboard/

Responsible for:

* statistics,
* human intervention alerts,
* duplicate review queue,
* upload queue.

### scheduler/

Responsible for:

* future automation,
* timed runs,
* random execution windows.

---

# 5. The Data Layer

## Root Folder Structure

Windows-first local setup:

```text
C:\meme-engine\
│
├── PRD-meme-engine.md
├── README.md
├── requirements.txt
├── .env
├── .gitignore
├── launcher.py
│
├── venv/
│
├── browser_profiles/
│   ├── shared-profile/
│   ├── 9gag-main/
│   └── jebzdzidy-main/
│
├── credentials/
│   ├── accounts.json
│   └── cookies/
│
├── inputs/
│   ├── scrape_targets.json
│   ├── ranking_rules.json
│   ├── upload_rules.json
│   └── language_preferences.json
│
├── data/
│   ├── media/
│   │   ├── images/
│   │   ├── videos/
│   │   ├── thumbnails/
│   │   └── sanitized/
│   │
│   ├── metadata/
│   │   ├── sqlite/
│   │   ├── chromadb/
│   │   └── exports/
│   │
│   ├── embeddings/
│   ├── ocr/
│   ├── logs/
│   ├── alerts/
│   └── temp/
│
├── outputs/
│   ├── reports/
│   ├── collections/
│   ├── upload_queue/
│   └── dashboards/
│
├── dashboard/
│   ├── templates/
│   ├── static/
│   └── app.py
│
├── modules/
│   ├── browser_manager/
│   ├── scraper/
│   ├── analyzer/
│   ├── duplicate_engine/
│   ├── uploader/
│   ├── scheduler/
│   ├── ranking/
│   └── utils/
│
└── tests/
```

---

## Storage Philosophy

### Filesystem-first

Media files MUST live on disk.
Databases MUST only store:

* metadata,
* paths,
* embeddings,
* analysis results.

The system MUST NOT store media blobs directly inside SQLite.

---

## Browser Personas

Each browser persona represents a long-lived human-like browser identity.

One persona represents one persistent human user across multiple meme platforms.

A single persona MUST contain:

* one Chrome browser profile,
* one long-lived browsing history,
* one cache,
* one fingerprint identity,
* one consistent browsing behavior,
* multiple logged-in meme platform accounts.

Example:

* persona-1 = 9gag-account-1 + jebzdzidy-account-1 + reddit-account-1
* persona-2 = 9gag-account-2 + jebzdzidy-account-2 + reddit-account-2

This architecture intentionally maximizes realistic human browsing behavior by allowing multiple websites to share one persistent browser identity.

A persona contains:

* one persistent Chrome profile,
* one browser history,
* one cache,
* one local storage state,
* multiple logged-in meme platform accounts.

Example:

```text
browser_profiles/
├── persona-1/
│   ├── chrome-data/
│   ├── accounts.json
│   └── notes.json
│
└── persona-2/
```

Example persona mapping:

```text
persona-1
 ├── 9gag-account-1
 ├── jebzdzidy-account-1
 └── reddit-account-1
```

This architecture intentionally mimics a real human user.

The system MUST preserve:

* cookies,
* localStorage,
* IndexedDB,
* browser cache,
* browsing history,
* sessions,
* service workers.

The system MUST use:

```python
--user-data-dir=<persona chrome profile>
```

instead of manually exporting/importing cookies.

The system MUST NOT use isolated browser profiles per website.

---

## Account Schema

File:

```text
credentials/accounts.json
```

Schema:

```json
{
  "personas": [
    {
      "persona_id": "persona-1",
      "enabled": true,
      "notes": "Primary meme browsing persona",
      "accounts": {
        "9gag": {
          "username": "example_9gag",
          "password": "LOCAL_ONLY_PASSWORD",
          "enabled": true
        },
        "jebzdzidy": {
          "username": "example_jebzdzidy",
          "password": "LOCAL_ONLY_PASSWORD",
          "enabled": true
        },
        "reddit": {
          "username": "example_reddit",
          "password": "LOCAL_ONLY_PASSWORD",
          "enabled": false
        }
      }
    }
  ]
}
```

---

## Meme Metadata Schema

SQLite table:

```sql
memes
```

Fields:

```text
meme_id                TEXT PRIMARY KEY
source_platform        TEXT
source_url             TEXT
original_post_id       TEXT
download_timestamp     TEXT
post_timestamp         TEXT
local_file_path        TEXT
sanitized_file_path    TEXT
thumbnail_path         TEXT
media_type             TEXT
mime_type              TEXT
detected_language      TEXT
ocr_text               TEXT
caption_text           TEXT
author_username        TEXT
likes_count            INTEGER
comments_count         INTEGER
nsfw_flag              INTEGER
duplicate_status       TEXT
collection_id          TEXT
embedding_id           TEXT
upload_status          TEXT
human_review_required  INTEGER
```

---

## Duplicate Status Values

Allowed values:

```text
unique
exact_duplicate
variant
needs_review
```

---

## Collection Schema

```sql
collections
```

Fields:

```text
collection_id          TEXT PRIMARY KEY
collection_name        TEXT
created_at             TEXT
theme                  TEXT
language               TEXT
notes                  TEXT
```

---

## Similarity Threshold Rules

| Similarity | Action               |
| ---------- | -------------------- |
| >0.97      | Mark exact duplicate |
| 0.85–0.97  | Mark variant         |
| 0.70–0.85  | Human review         |
| <0.70      | Unique               |

Thresholds MUST be configurable.

---

## OCR Output Schema

File:

```text
data/ocr/{meme_id}.json
```

Example:

```json
{
  "meme_id": "abc123",
  "detected_language": "pl",
  "ocr_text": "Przykładowy tekst mema",
  "confidence": 0.91,
  "engine": "easyocr",
  "processed_at": "2026-05-24T12:00:00"
}
```

---

## NSFW Schema

Example:

```json
{
  "meme_id": "abc123",
  "nsfw": true,
  "confidence": 0.78,
  "source": "classifier"
}
```

---

# 6. Component Specifications

## Component A — Browser Manager

### Purpose

Create stable long-lived human-like browser sessions.

### Responsibilities

* Launch Chrome with persistent profiles.
* Preserve cookies.
* Preserve local storage.
* Restore sessions.
* Human timing simulation.
* Random delays.
* Random scrolling.
* Random mouse movement.
* Human intervention pause handling.

### Human Mimic Rules

The system MUST:

* never click instantly,
* avoid perfect timing,
* scroll naturally,
* occasionally pause,
* occasionally idle.

The system MUST NOT:

* rotate fingerprints,
* spoof hardware IDs,
* use anti-detect browsers,
* bypass captchas automatically.

---

## Component B — Scraper Engine

### Sources

V1:

* 9gag.com
* jebzdzidy.pl

### Responsibilities

* Navigate target pages.
* Scrape top weekly memes.
* Extract metadata.
* Download media.
* Save source metadata.

### Weekly Logic

Example:

```text
Scrape top 10 weekly memes from 9gag.
Skip already-downloaded posts.
Download only unique or review-worthy memes.
```

### Supported Media Types

* jpg
* png
* gif
* webp
* mp4
* webm

---

## Component C — Media Sanitizer

### Responsibilities

* Validate media files.
* Remove EXIF metadata.
* Normalize filenames.
* Verify MIME types.
* Detect corrupted files.
* Move sanitized copies.

### Security Rules

The system MUST:

* validate file extensions,
* validate MIME type,
* validate magic bytes,
* reject suspicious files.

---

## Component D — OCR & Language Detection

### Default Behavior

OCR runs on EVERY meme.

### OCR Pipeline

1. EasyOCR primary.
2. Tesseract fallback.
3. Save OCR results.
4. Detect language.
5. Store confidence.

### Language Detection

Supported initially:

* Polish
* English

Architecture must support expansion.

---

## SQLite Vector Architecture

The system uses SQLite as the primary local database.

Vector search MUST use:

* sqlite-vec
  or
* sqlite-vss

depending on compatibility and stability.

The architecture intentionally avoids separate vector databases like ChromaDB in V1 to:

* simplify local deployment,
* simplify backups,
* reduce infrastructure complexity,
* keep the project portable,
* improve Cursor maintainability.

Embeddings, metadata, duplicate tracking, and similarity search should remain inside one SQLite-centered architecture whenever possible.

---

## Component E — Duplicate Engine

### Embeddings

Use CLIP embeddings stored inside SQLite using sqlite-vec or sqlite-vss.

The system MUST keep:

* metadata,
* vector search,
* duplicate tracking,
* collections,
* similarity matches

inside one local SQLite database whenever possible.

### Responsibilities

* Generate embeddings.
* Compare similarity.
* Detect exact duplicates.
* Detect variants.
* Build collections.

### Human Review Flow

If similarity falls into review range:

```text
Potential meme variant detected.

Meme A:
[path]

Meme B:
[path]

Choose:
1. Exact duplicate
2. Variant
3. Unique
4. Create collection
```

---

## Component F — Dashboard

### V1 Dashboard

Simple Flask dashboard.

### Features

* scrape statistics,
* alerts,
* pending reviews,
* duplicate queue,
* NSFW overview,
* upload candidates,
* recent downloads.

---

## Component G — Human Intervention System

### Purpose

Pause automation safely.

### Trigger Examples

* Captcha detected.
* Login expired.
* Cookie wall.
* Browser verification.
* Similarity ambiguity.

### Required Behavior

The system MUST:

* pause execution,
* log the current URL,
* explain what is needed,
* wait for resume.

Example:

```text
ACTION REQUIRED

Platform: 9gag
Current URL: https://9gag.com/login
Issue: Captcha detected

Please solve the captcha manually.
Type 'resume' to continue.
```

---

## Component H — Ranking Engine (Future-Oriented)

### Ranking Inputs

* likes,
* comments,
* meme age,
* source platform,
* language,
* uniqueness,
* OCR richness,
* duplicate rarity.

### Upload Selection Example

```text
Select top 3 non-duplicate memes
that:
- were not uploaded before,
- are not from target platform,
- match account language profile,
- match quality threshold.
```

---

# 7. Build Plan

| Block | What Gets Built                            | Who Runs It | Output                         | Done When                                    |
| ----- | ------------------------------------------ | ----------- | ------------------------------ | -------------------------------------------- |
| 0     | Project setup, venv, git, folder structure | Cursor      | Working project skeleton       | venv, git repo and folders exist             |
| 1     | SQLite + sqlite-vec/sqlite-vss integration | Cursor      | Working hybrid DB              | Meme metadata and embeddings can be inserted |
| 2     | Browser manager + persistent profiles      | Cursor      | Stable Selenium browser system | Sessions persist between launches            |
| 3     | 9gag scraper                               | Cursor      | Working 9gag scraper           | Top weekly memes can be downloaded           |
| 4     | jebzdzidy scraper                          | Cursor      | Working second scraper         | Both platforms supported                     |
| 5     | Media sanitizer + validation               | Cursor      | Safe cleaned files             | EXIF removed and files validated             |
| 6     | OCR + language detection                   | Cursor      | OCR pipeline                   | OCR data saved to DB                         |
| 7     | CLIP embeddings + duplicate detection      | Cursor      | Similarity engine              | Variants and duplicates detected             |
| 8     | Human review system                        | Cursor      | Interactive pause flows        | Human intervention works                     |
| 9     | Flask dashboard                            | Cursor      | Simple dashboard               | Dashboard displays scrape data               |
| 10    | Ranking engine foundation                  | Cursor      | Upload candidate logic         | Candidate scoring works                      |

---

# 8. Coding Rules

## General Rules

Cursor MUST:

* use modular architecture,
* avoid giant files,
* separate responsibilities,
* use typed Python where possible,
* add docstrings,
* avoid hardcoded paths.

---

## File Rules

### inputs/

Human-maintained.

CRITICAL:

The system MUST NEVER overwrite files in:

```text
inputs/
```

---

### data/

Machine-managed.

The system MAY overwrite:

* caches,
* logs,
* embeddings,
* temp files.

---

## Git Rules

Cursor MUST:

* suggest commits,
* NOT auto-commit.

Commit suggestions should be block-based.

Example:

```text
feat(scraper): add persistent selenium profile manager
```

---

## venv Rules

The system MUST:

* use local venv,
* use requirements.txt,
* avoid global installs.

---

# 9. Future Roadmap

## V2

### Upload Automation

* automatic uploads,
* randomized posting windows,
* account scheduling,
* repost prevention.

### Behavioral Actions

* random likes,
* random scrolling,
* random comments,
* idle browsing.

### Notifications

* Discord alerts,
* Telegram alerts,
* desktop notifications.

### Scheduler

* cron support,
* autonomous timed runs.

---

## V3

### Multi-Account Infrastructure

* multiple accounts per platform,
* isolated browser profiles,
* upload balancing.

### Advanced AI

Optional Ollama-powered:

* humor understanding,
* meme explanation,
* semantic tagging,
* content categorization,
* auto-caption generation.

### Video Understanding

* frame extraction,
* OCR on frames,
* speech-to-text,
* scene detection.

---

# 10. Decision Log

| Decision                       | Reasoning                                        | Trade-off                            |
| ------------------------------ | ------------------------------------------------ | ------------------------------------ |
| Selenium instead of requests   | Human-like browsing                              | Slower                               |
| Chrome profiles                | Stable Selenium support                          | Less browser diversity               |
| Filesystem-first architecture  | Better for media scaling                         | More path management                 |
| SQLite + sqlite-vec/sqlite-vss | Lightweight single-file local-first architecture | Less scalable than PostgreSQL        |
| CLIP embeddings                | Better for meme similarity                       | Heavier compute                      |
| OCR on every meme              | Better metadata quality                          | Slower processing                    |
| EasyOCR primary                | Better meme handling                             | Higher RAM usage                     |
| Ollama optional                | Avoid mandatory AI overhead                      | Less AI functionality by default     |
| Human intervention flow        | Safer account behavior                           | Lower automation                     |
| Persistent browser profiles    | Better human mimicry                             | More storage usage                   |
| Modular architecture           | Easier V2/V3 expansion                           | More files/modules                   |
| Manual execution in V1         | Simpler debugging                                | Less automation                      |
| NSFW tagging                   | Better upload filtering                          | Additional classification complexity |
| No proxy rotation              | Lower risk architecture                          | Less anti-detection capability       |

---

# 11. Cursor Operating Protocol

Before modifying architecture:

Cursor MUST:

1. Re-read PRD-meme-engine.md.
2. Verify the change matches the architecture.
3. Explain why the change is necessary.
4. Wait for confirmation before major restructuring.

Major restructuring includes:

* changing database technology,
* replacing Selenium,
* changing filesystem-first storage,
* merging modules,
* changing profile architecture,
* replacing local AI assumptions.

---

# 12. Recommended Initial Commands

## Create venv

```bash
python -m venv venv
```

## Activate venv

Linux/macOS:

```bash
source venv/bin/activate
```

Windows (primary supported platform):

```bash
venv\Scripts\activate
```

## Install dependencies

```bash
pip install selenium flask easyocr pillow opencv-python sentence-transformers transformers torch langdetect python-magic sqlite-vec
```

## Initialize git

```bash
git init
```

---

# 13. Recommended First Cursor Prompt

```text
Read PRD-meme-engine.md completely.

Act as a senior Python systems architect.

Start with Block 0 only.

Tasks:
- initialize git,
- create venv structure,
- generate folder tree exactly as defined in the PRD,
- generate requirements.txt,
- generate .gitignore,
- generate starter README.md,
- create placeholder module structure.

Do NOT proceed to Block 1.

After finishing:
- summarize created files,
- explain architectural decisions,
- suggest a git commit message,
- stop and wait for confirmation.
```

---

# 14. Final Notes

This project is intentionally designed as:

* local-first,
* human-like,
* modular,
* future-expandable.

The architecture prioritizes:

* account safety,
* realistic behavior,
* metadata quality,
* long-term scalability.

Performance optimization is intentionally deferred until the behavioral and intelligence foundations are stable.
