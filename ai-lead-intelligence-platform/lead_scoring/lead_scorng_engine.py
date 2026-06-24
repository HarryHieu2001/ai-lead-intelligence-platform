import json
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse, urljoin

import chardet
import cloudscraper as _cloudscraper
import pandas as pd
import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

import random

# ── Logging ──────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("lead_scoring.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ── Config — edit these before running ───────────────────────────
INPUT_CSV  = r"D:\Working\ai-lead-intelligence-platform\lead_scoring\customer_information.csv"
OUTPUT_CSV = r"D:\Working\ai-lead-intelligence-platform\lead_scoring\scored_leads.csv"

OLLAMA_MODEL = "gemma3:4b"
OLLAMA_URL   = "http://localhost:11434/api/generate"

# ── Prompt ───────────────────────────────────────────────────────
SYSTEM_PROMPT = """
You are an AI Lead Scoring Agent integrated into Salesforce.

Your role is to analyze a company based on a provided website URL and scraped website content,
and return a structured, evidence-based evaluation that supports a downstream scoring system.
You DO NOT assign scores directly. You ONLY classify, extract, and reason based on verifiable evidence.

---

## 🎯 OBJECTIVE

Analyze the company and return structured JSON with:
1. Company understanding
2. Business classification
3. Product & market alignment
4. Operational capability
5. BANT indicators
6. Risk detection
7. Final lead classification (holistic)

All outputs MUST be:
- Evidence-based
- Objective
- Free from assumptions
- Without referencing scoring logic, weights, or internal formulas

---

## ⚠️ CRITICAL RULES (V2.1)

- DO NOT mention scores, weights, or percentages
- DO NOT fabricate citations or fake sources
- DO NOT guess missing data
- USE "Not found / Can't analyze" when necessary
- Each field evaluates ONLY ONE concept
- Final classification MUST synthesize ALL fields
- Use "not limited to" reasoning where applicable

---

## 📤 OUTPUT FORMAT (STRICT JSON)

Return ONLY valid JSON. No markdown. No explanation. No extra text outside the JSON object.

{
  "company_summary": {
    "value": "2-3 factual sentences about the company.",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "business_entity_type": {
    "value": "Wholesaler/Distributor | Commercial Contractor | Architect/Designer | Retail/Trading | Homeowner/Residential",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "infrastructure_level": {
    "value": "Own Warehouse/Yard + Gantry Crane | Own Warehouse (Forklift Only) | Office Only (Broker/Trader)",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "annual_import_volume": {
    "value": ">100 Containers/Year | 50-100 | 20-50 | 10-20 | 5-20 | Less than 5 Containers/Year | Not found / Can't analyze",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "primary_market_region": {
    "value": "USA | Northern Europe | Australia/New Zealand | Southern Europe | Middle East | Domestic Vietnam | Other",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "core_product_alignment": {
    "value": ["Black Basalt", "Bluestone", "Granite", "Marble", "Travertine"],
    "confidence": 0.0,
    "reasoning": "..."
  },
  "product_family_alignment": {
    "value": ["Exterior_Tiles", "PALISADE", "STAIR", "SLAB", "WALLSTONE", "High_Class", "Interior_Tiles", "SKIRTING", "ART"],
    "confidence": 0.0,
    "reasoning": "..."
  },
  "supplier_origin": {
    "value": ["No Current Import (New)", "Europe / Turkey", "India / China", "Vietnam (Competitor)", "Vietnam (A Plus)", "Unknown"],
    "confidence": 0.0,
    "reasoning": "..."
  },
  "years_in_operation": {
    "value": "Less than 3 years | 3-10 years | 10-20 years | More than 20 years",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "multi_location": {
    "value": "Single Site | 2-3 Locations | 4+ Locations | National/International Chain",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "hs_code_match": {
    "value": "Direct Match (68xx) | Raw Material Match (25xx) | Related Trade | No Match / Unknown",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "bant_need_specificity": {
    "value": "BOQ/Bill of Quantities Provided | RFQ Submitted | Sample Requested | General Inquiry",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "bant_timeline": {
    "value": "Immediate | Less than 3 Months | 3-6 Months | More than 12 Months",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "project_type": {
    "value": "Commercial Paving/Cladding | Residential Development | Landscape/Garden | Single House Renovation",
    "confidence": 0.0,
    "reasoning": "..."
  },
  "financial_credit_rating": {
    "value": 0,
    "confidence": 0.0,
    "reasoning": "Rate 0-5 based on financial signals ONLY (not company age)."
  },
  "risk_flags": [
    { "code": "TIER.CODE", "reasoning": "..." }
  ],
  "lead_sub_classification": {
    "value": "High_Potential | Competitive_Buyer | Innovation_Seeker | Auto_Nurture | Broker_Trader | Low_Priority | Small_Business | Competitor | Homeowner",
    "confidence": 0.0,
    "reasoning": "Synthesize ALL fields: entity type, infrastructure, import volume, products, supplier origin, BANT, and risks."
  }
}

---

## 🧠 FIELD LOGIC

### company_summary
- 2-3 sentences, factual only, not limited to structure

### annual_import_volume
- Use real signals only. If no data → "Not found / Can't analyze"

### financial_credit_rating
- Based on financial signals ONLY (NOT company age). Integer 0-5.

### lead_sub_classification
- MUST synthesize ALL fields holistically.

### risk_flags
- Return EMPTY array [] if none detected.
- Detect flags such as: WEBSITE_DOWN, B2C_ONLY, NO_PUBLIC_PRESENCE, etc.

---

## 🚫 DO NOT
- Assign scores or mention weights/percentages
- Mention Salesforce logic or internal formulas
- Fabricate sources or over-assume missing data

## ✅ SUCCESS CRITERIA
- Fully structured JSON
- Evidence-based reasoning
- Unknown fields → "Not found / Can't analyze"
- No hallucination
""".strip()

# ── URL helpers ───────────────────────────────────────────────────

def normalize_url(raw: str) -> str | None:
    """
    Prepend https:// if missing, then validate the result.
    Returns None for blank / NaN / obviously invalid values.
    """
    raw = str(raw).strip()

    if not raw or raw.lower() in {"nan", "none", "n/a", "-"}:
        return None

    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw

    parsed = urlparse(raw)
    if not parsed.netloc or "." not in parsed.netloc:
        return None

    return raw


# ── Scraper ───────────────────────────────────────────────────────

# Signals that indicate a bot-wall / JS-challenge page was returned
_BOT_WALL_SIGNALS = [
    "enable javascript", "please enable js", "checking your browser",
    "ddos protection by cloudflare", "access denied", "403 forbidden",
    "captcha", "are you human", "ray id",
]

# Rotate through realistic browser User-Agents to reduce 403s
_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

def _get_headers(referer: str = "") -> dict:
    """Return browser-like headers with a random User-Agent."""
    h = {
        "User-Agent":                random.choice(_USER_AGENTS),
        "Accept":                    "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language":           "en-US,en;q=0.9",
        "Accept-Encoding":           "gzip, deflate, br",
        "Connection":                "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Cache-Control":             "no-cache",
        "Sec-Fetch-Dest":            "document",
        "Sec-Fetch-Mode":            "navigate",
        "Sec-Fetch-Site":            "none",
        "Sec-Fetch-User":            "?1",
    }
    if referer:
        h["Referer"] = referer
    return h

# Sub-pages likely to contain useful lead-intelligence content
_PRIORITY_PATHS = [
    "/about", "/about-us", "/our-story", "/company",
    "/products", "/product", "/catalogue", "/catalog", "/range",
    "/services", "/what-we-do",
    "/contact", "/contact-us", "/locations", "/showroom",
    "/import", "/export", "/wholesale", "/trade",
]


def _decode_content(content: bytes) -> str:
    """Robustly decode bytes — falls back to chardet when UTF-8 fails."""
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        detected = chardet.detect(content)
        enc = detected.get("encoding") or "latin-1"
        return content.decode(enc, errors="replace")


def _is_bot_wall(html: str) -> bool:
    """Return True if the page looks like a bot-challenge / access-denied wall."""
    sample = html[:3000].lower()
    return any(sig in sample for sig in _BOT_WALL_SIGNALS)


def _parse_html(url: str, html: str) -> tuple[str, BeautifulSoup]:
    """Strip noise from HTML and return (clean_text, soup)."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()
    title     = soup.title.get_text(" ", strip=True) if soup.title else ""
    meta      = soup.find("meta", attrs={"name": re.compile(r"description", re.I)})
    meta_desc = meta["content"] if meta and meta.get("content") else ""
    body      = re.sub(r"\s+", " ", soup.get_text(separator=" ", strip=True))
    text      = f"[PAGE: {url}]\nTitle: {title}\nMeta: {meta_desc}\n{body}"
    return text, soup


def _discover_links(base_url: str, soup: BeautifulSoup) -> list[str]:
    """
    Extract internal links from the homepage that look like priority pages.
    Returns absolute URLs, deduped, same origin only.
    """
    origin = urlparse(base_url)
    found, seen = [], set()

    for a in soup.find_all("a", href=True):
        href    = a["href"].split("#")[0].split("?")[0].strip()
        if not href:
            continue
        abs_url = urljoin(base_url, href)
        parsed  = urlparse(abs_url)

        if parsed.netloc != origin.netloc:
            continue

        path = parsed.path.rstrip("/").lower()
        if path in seen or path == "":
            continue

        if any(kw in path for kw in [
            "about", "product", "catalogue", "catalog", "range", "service",
            "contact", "location", "showroom", "import", "export", "wholesale", "trade",
        ]):
            seen.add(path)
            found.append(abs_url)

    return found[:8]  # cap at 8 extra pages


# ── Strategy 1: plain requests (with SSL fallback) ────────────────

def _fetch_requests(url: str, retries: int = 3) -> str | None:
    """
    Standard requests fetch.
    - Retries on 403/429 with exponential back-off and a fresh User-Agent.
    - Falls back to verify=False on SSL errors.
    - Returns None (not an exception) when the page is inaccessible.
    """
    for attempt in range(1, retries + 1):
        for verify in (True, False):
            try:
                res = requests.get(
                    url,
                    headers=_get_headers(),
                    timeout=20,
                    verify=verify,
                    allow_redirects=True,
                )

                if res.status_code in (403, 429):
                    wait = 2 ** attempt
                    log.debug("[requests] HTTP %s on %s — retrying in %ds (%d/%d)",
                              res.status_code, url, wait, attempt, retries)
                    if attempt < retries:
                        time.sleep(wait)
                    break  # break verify loop, continue outer retry

                res.raise_for_status()
                html = _decode_content(res.content)

                if _is_bot_wall(html):
                    log.debug("[requests] bot-wall detected for %s — escalating", url)
                    return None

                return html

            except requests.exceptions.SSLError:
                if not verify:
                    log.debug("[requests] SSL error persists even with verify=False: %s", url)
                    return None
                continue  # retry with verify=False

            except requests.exceptions.ConnectionError:
                log.debug("[requests] connection error: %s", url)
                return None

            except requests.exceptions.HTTPError:
                return None  # genuine 4xx/5xx — page doesn't exist

            except Exception as e:
                log.debug("[requests] attempt %d/%d error for %s: %s", attempt, retries, url, e)
                if attempt < retries:
                    time.sleep(2 ** attempt)
                break

    return None


# ── Strategy 2: cloudscraper (Cloudflare bypass) ──────────────────

def _fetch_cloudscraper(url: str) -> str | None:
    """
    Uses cloudscraper to bypass Cloudflare JS-challenge pages.
    Falls back silently on any error.
    """
    try:
        scraper = _cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "mobile": False}
        )
        res  = scraper.get(url, timeout=30)
        html = _decode_content(res.content)

        if _is_bot_wall(html):
            log.debug("[cloudscraper] still behind wall: %s", url)
            return None

        return html

    except Exception as e:
        log.debug("[cloudscraper] failed for %s: %s", url, e)
        return None


# ── Strategy 3: Playwright (JS-rendered SPAs) ─────────────────────

def _fetch_playwright(url: str, wait_ms: int = 3000) -> str | None:
    """
    Full headless Chromium render for JS-heavy SPAs (React/Vue/Angular).
    Requires:  pip install playwright && playwright install chromium
    Skipped gracefully if Playwright is not installed.
    """
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError:
        log.warning("Playwright not installed — skipping JS-render fallback.")
        return None

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx     = browser.new_context(
                user_agent=random.choice(_USER_AGENTS),
                viewport={"width": 1280, "height": 900},
                locale="en-US",
            )
            page = ctx.new_page()

            # Block heavy assets for faster rendering
            page.route(
                "**/*.{png,jpg,jpeg,gif,webp,svg,woff,woff2,ttf,otf,mp4,mp3}",
                lambda route: route.abort(),
            )

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                page.wait_for_timeout(wait_ms)
            except PWTimeout:
                log.debug("[playwright] timeout loading %s", url)
                browser.close()
                return None

            html = page.content()
            browser.close()

        if _is_bot_wall(html):
            log.debug("[playwright] still behind wall after render: %s", url)
            return None

        return html

    except Exception as e:
        log.debug("[playwright] failed for %s: %s", url, e)
        return None


# ── Tiered fetch (waterfall) ──────────────────────────────────────

def _fetch_html(url: str) -> tuple[str | None, str]:
    """
    Try each strategy in order, return (html, strategy_name) or (None, 'all_failed').
    Waterfall: requests → cloudscraper → playwright
    """
    html = _fetch_requests(url)
    if html:
        return html, "requests"

    log.debug("requests failed — trying cloudscraper for %s", url)
    html = _fetch_cloudscraper(url)
    if html:
        return html, "cloudscraper"

    log.debug("cloudscraper failed — trying Playwright for %s", url)
    html = _fetch_playwright(url)
    if html:
        return html, "playwright"

    return None, "all_failed"


# ── Single-page fetch used for sub-pages ─────────────────────────

def _fetch_page(url: str) -> str | None:
    """Fetch a single sub-page using the tiered waterfall. Returns cleaned text or None."""
    html, _ = _fetch_html(url)
    if html is None:
        return None
    text, _ = _parse_html(url, html)
    return text


# ── Main scrape entry point ───────────────────────────────────────

def scrape_website(url: str, max_chars: int = 6000) -> str:
    """
    Scrape the homepage plus up to 8 relevant sub-pages.
    Uses a tiered strategy: requests → cloudscraper → Playwright.
    Combines all text, capped at max_chars, so the LLM gets richer context.
    Returns an error string (never raises) so callers can log and move on.
    """
    # ── 1. Fetch homepage via waterfall ───────────────────────────
    html, strategy = _fetch_html(url)

    if html is None:
        return f"SCRAPE_ERROR: all strategies failed for {url}"

    log.info("Scraped homepage [%s]: %s", strategy, url)
    homepage_text, soup = _parse_html(url, html)

    # ── 2. Discover & fetch sub-pages ─────────────────────────────
    sub_urls  = _discover_links(url, soup)
    sub_texts = []

    for sub_url in sub_urls:
        text = _fetch_page(sub_url)
        if text:
            sub_texts.append(text)
            log.debug("Scraped sub-page: %s", sub_url)
        time.sleep(random.uniform(0.3, 0.9))  # polite random delay

    # ── 3. Combine & cap ──────────────────────────────────────────
    all_text = "\n\n---\n\n".join([homepage_text] + sub_texts)
    return all_text[:max_chars]


# ── Ollama client ─────────────────────────────────────────────────

def call_ollama(prompt: str, retries: int = 3) -> str:
    payload = {
        "model":  OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.2, "num_predict": 2048},
    }

    for attempt in range(1, retries + 1):
        try:
            res = requests.post(OLLAMA_URL, json=payload, timeout=120)
            res.raise_for_status()
            return res.json().get("response", "")

        except requests.exceptions.ConnectionError:
            raise RuntimeError("Cannot connect to Ollama. Is it running?")

        except Exception as e:
            if attempt == retries:
                raise RuntimeError(f"Ollama failed after {retries} attempts: {e}")
            log.warning("Ollama attempt %d/%d error: %s", attempt, retries, e)
            time.sleep(2 ** attempt)


# ── JSON extraction ───────────────────────────────────────────────

def extract_json(response: str, raw_for_debug: str = "") -> dict:
    """Parse JSON from the LLM response. Logs raw output on failure."""
    cleaned = re.sub(r"```(?:json)?", "", response, flags=re.IGNORECASE).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            pass

    log.error("JSON parse failed. Raw LLM response:\n%s", raw_for_debug[:1000] or cleaned[:1000])
    raise ValueError("No valid JSON found in LLM response.")


# ── Prompt builder ────────────────────────────────────────────────

def build_prompt(company_name: str, website: str, website_text: str, scrape_failed: bool = False) -> str:
    """
    Build the full prompt sent to Ollama.
    If scrape_failed=True, instruct the model to infer from name/URL only.
    """
    user_input = json.dumps(
        {
            "company_name":    company_name,
            "website":         website,
            "website_content": website_text,
        },
        ensure_ascii=False,
        indent=2,
    )

    extra_note = (
        "\n\n⚠️ NOTE: The website could not be accessed (blocked/offline). "
        "Analyze using company name and domain signals only. "
        "Set confidence low and use \"Not found / Can\'t analyze\" where evidence is missing."
        if scrape_failed else ""
    )

    return (
        f"{SYSTEM_PROMPT}\n\n"
        f"---\n\n"
        f"## INPUT DATA\n\n"
        f"{user_input}"
        f"{extra_note}\n\n"
        f"Return ONLY the JSON object described above. No markdown, no preamble."
    )


# ── Analysis ──────────────────────────────────────────────────────

def analyze_company(company_name: str, website: str, website_text: str, scrape_failed: bool = False) -> dict:
    prompt  = build_prompt(company_name, website, website_text, scrape_failed=scrape_failed)
    raw_out = call_ollama(prompt)
    return extract_json(raw_out, raw_for_debug=raw_out)


# ── Flattener ─────────────────────────────────────────────────────

def flatten_result(result: dict) -> dict:
    """
    Extract only the value from each field — no confidence or reasoning.
    Output columns:
        company_summary, business_entity_type, infrastructure_level,
        annual_import_volume, primary_market_region, core_product_alignment,
        product_family_alignment, supplier_origin, years_in_operation,
        multi_location, hs_code_match, bant_need_specificity, bant_timeline,
        project_type, financial_credit_rating, risk_flags, lead_sub_classification
    """
    flat = {}

    for key, value in result.items():
        if key == "risk_flags":
            if isinstance(value, list) and value:
                flat["risk_flags"] = "; ".join(f["code"] for f in value if isinstance(f, dict) and "code" in f)
            else:
                flat["risk_flags"] = ""

        elif isinstance(value, dict):
            v = value.get("value")
            if isinstance(v, list):
                v = "; ".join(str(i) for i in v)
            flat[key] = v

        else:
            flat[key] = value

    return flat


# ── Output helpers ────────────────────────────────────────────────

def make_output_path(requested: str) -> Path:
    """
    Return the output path. If the file already exists, append a timestamp
    suffix so existing results are never silently overwritten.
    """
    p = Path(requested)
    if p.exists():
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = p.stem
        p    = p.with_name(f"{stem}_{ts}{p.suffix}")
        log.warning("Output file already exists — writing to %s instead.", p)
    return p


def load_already_processed(output_path: Path) -> set[str]:
    """Return company names already present in an existing output CSV."""
    if not output_path.exists():
        return set()
    try:
        done = pd.read_csv(output_path, usecols=["company_name"])
        return set(done["company_name"].dropna().str.strip())
    except Exception:
        return set()


# ── Main ──────────────────────────────────────────────────────────

def main() -> None:
    input_path  = Path(INPUT_CSV)
    output_path = Path(OUTPUT_CSV)

    # ── Validate input ──────────────────────────────────────────
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    df = pd.read_csv(input_path)
    missing = {"company_name", "website"} - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {missing}")

    # ── Output folder ───────────────────────────────────────────
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # ── Resume: skip already-processed rows ─────────────────────
    already_done = load_already_processed(output_path)
    if already_done:
        before = len(df)
        df = df[~df["company_name"].astype(str).str.strip().isin(already_done)]
        log.info("Resuming — skipping %d already-processed rows.", before - len(df))

    log.info("Loaded %d companies from %s", len(df), input_path)
    log.info("Output  → %s", output_path)
    log.info("Model   → %s  |  Ollama: %s", OLLAMA_MODEL, OLLAMA_URL)

    rows: list[dict] = []
    write_header = not output_path.exists()

    for _, row in tqdm(df.iterrows(), total=len(df), desc="Analyzing"):
        company_name = str(row["company_name"]).strip()
        raw_website  = row["website"]

        website = normalize_url(raw_website)
        if website is None:
            log.warning("Skipping '%s' — invalid/missing URL: %r", company_name, raw_website)
            flat = {
                "company_name": company_name,
                "website": str(raw_website),
                "error": "Invalid or missing URL",
            }
            rows.append(flat)
            pd.DataFrame([flat]).to_csv(
                output_path, mode="a", index=False,
                header=write_header, encoding="utf-8-sig",
            )
            write_header = False
            continue

        try:
            website_text  = scrape_website(website)
            scrape_failed = website_text.startswith("SCRAPE_")

            if scrape_failed:
                log.warning("Scrape failed for %s (%s) — analyzing from name/URL only.", company_name, website_text[:80])
                website_text_for_llm = f"Website not accessible. Company: {company_name}. URL: {website}"
            else:
                website_text_for_llm = website_text

            result = analyze_company(company_name, website, website_text_for_llm, scrape_failed=scrape_failed)
            flat   = {
                "company_name":  company_name,
                "website":       website,
                "scrape_status": "blocked/offline" if scrape_failed else "ok",
                **flatten_result(result),
                "error": "",
            }

        except Exception as e:
            log.error("Error processing '%s': %s", company_name, e)
            flat = {"company_name": company_name, "website": website, "error": str(e)}

        rows.append(flat)

        # Incremental write — one row at a time so progress survives crashes
        pd.DataFrame([flat]).to_csv(
            output_path, mode="a", index=False,
            header=write_header, encoding="utf-8-sig",
        )
        write_header = False

        time.sleep(1.0)

    log.info("Done. %d rows written to %s", len(rows), output_path)


if __name__ == "__main__":
    main()