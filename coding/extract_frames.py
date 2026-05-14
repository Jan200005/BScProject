#!/usr/bin/env python3
"""
extract_frames.py — LLM frame extraction for the European far-right narrative diffusion study.
Uses DeepSeek V4 Flash via the OpenAI-compatible Chat Completions endpoint.

USAGE
-----
  # 1. Set up the output table (idempotent).
  python extract_frames.py setup --db tweets.db

  # 2. Validate against the 250-tweet gold standard before scaling.
  python extract_frames.py validate --db tweets.db \
      --gold-me  main_250_coded_byme_REVISED.csv \
      --gold-co  main_250_coded_bycolleague_REVISED.csv

  # 3. If validation looks good, run the full extraction.
  python extract_frames.py run --db tweets.db --concurrency 30

  # 4. Check progress at any time.
  python extract_frames.py status --db tweets.db

ENVIRONMENT
-----------
  DEEPSEEK_API_KEY   required for `validate` and `run`

DESIGN NOTES
------------
- The static codebook lives in SYSTEM_PROMPT (below) so DeepSeek's prompt-cache
  (1/10 input price after first hit) covers ~95% of input tokens.
- Output is JSON, validated and parsed; raw responses also stored for audit.
- Idempotent: re-running `run` skips tweets already coded.
- Conservative concurrency default (30); raise if rate-limited responses are absent.
- Quote target text and reply parent username are passed in the user prompt as
  *context only*; the prompt explicitly instructs the model to code the tweet,
  not the context.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import random
import re
import sqlite3
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Optional

import httpx

# ============================================================================ #
# CODEBOOK — embedded distillation of codebook_v3_1_final.md for the LLM.
# Keep in sync manually when the human codebook changes.
# ============================================================================ #

SYSTEM_PROMPT = """You are a political-communication coder annotating tweets from European far-right politicians and aligned media accounts (2022–2026).

For each tweet you produce a JSON object with the fields specified at the end of this prompt. Code the politician's tweet only. Quote/reply targets are shown for context.

THE 19 FRAMES

F01 Great Replacement / Demographic Threat — native populations being deliberately replaced through migration, low birth rates, elite policy. Vocab: replacement, Umvolkung, remigration, Volkstod, Grand Remplacement, population exchange. Apply only if deliberateness is named or strongly implied. Otherwise F02.

F02 Migration as Burden / Crisis — migration overwhelming services, housing, welfare, schools. Resource/capacity framing. No deliberate-replacement claim.

F03 Migration as Crime / Security Threat — migration causes crime, insecurity, terror. Either via specific incidents (Solingen, Mannheim, Magdeburg, Southport, Malmö, Montargis) or aggregate (no-go zones, knife crime, jihadism, MENA).

F04 Islam as Civilizational Threat — Islam incompatible with European civilization; Islamization, sharia, Christian Europe at threat. Distinct from F03 (crime) and from F19 (geopolitics). Often co-occurs with F03; pick dominant.

F05 National Sovereignty vs Supranational Body — EU/ECHR/UN/ECJ overriding national democracy. Brussels, dictat, unelected, take back control, Wille des Volkes.

F06 Patriotism / National Pride — flag, history, heroes, traditions celebrated; rejection of those who don't share pride.

F07 Anti-Elite / Anti-Establishment Populism — corrupt elite (political/financial/media) vs the people. Unified frame; differentiation goes in primary_antagonist:
  - mockery of named opponent → the_left / establishment_right / national_government
  - us-vs-mainstream-right → establishment_right
  - generic system → globalists or none
  - deep-state/conspiracy → globalists, issue=conspiracy
Use F07 as primary only when anti-elite IS the main argument. If a substantive policy frame (migration, gender, climate) is the primary content with anti-elite delivery style, code the substantive frame primary and F07 secondary.

F08 Anti-Mainstream Media (structural) — structural/institutional claim about media bias, propaganda, censorship by media. Lügenpresse, Systemmedien, fake news media, MSM, Staatsfunk. NOT a tactical defensive reply to one specific journalist (that's F07 with media antagonist or null). Test: would the claim still apply to a different journalist doing the same thing?

F09 Anti-NGO / Soros / Foundation Conspiracy — civil society / NGOs / Open Society as elite manipulation tools. Sea rescue as smuggling. Astroturf.

F10 Anti-Gender / Anti-Woke / Anti-LGBTQ — gender ideology, woke, LGBTQ activism imposed on children/society. Frühsexualisierung, Genderwahn, biological sex.

F11 Climate Policy as Economic Warfare — green/climate policies attack ordinary people (farmers, drivers, workers) to enrich elites. Klimasekte, Green Deal, Heizungshammer.

F12 Family Values / Traditional Society — traditional family/marriage/motherhood/religion under attack. Less aggressive than F10's antagonists.

F13 Free Speech / Censorship / Cancel Culture — speech suppression, deplatforming, prosecution for opinion. EU DSA, Hausdurchsuchung wegen Meme.

F14 Ukraine War / NATO Skepticism — position on Ukraine war: shouldn't escalate / not worth our money / US-NATO proxy war. Code by stance — PiS pro-Ukraine, AfD skeptical, Lega ambivalent.

F15 Foreign Far-Right Ally Solidarity — Trump, Bukele, Milei, Orbán-as-international-icon, Wilders citing partners as ally/model/validator. Diplomatic courtesy alone (e.g., "Auguri Milei") is null.

F16 Russia / China Geopolitics — Russia (sometimes China) as civilizational ally against woke West, or as legitimate sovereign unfairly demonized. Russophobia, BRICS, multipolar world.

F17 Election / Movement Mobilization — direct call to vote, attend rally, donate, share. Election as existential. Code as primary only when mobilization IS the dominant content.

F18 Victory / Defiance / Strength — movement winning, growing, vindicated. Mockery of weakened opponents. Polling jumps, election results.

F19 Iran / Israel / Middle East War — position on Israel-Iran-US conflict (June 2025+) and adjacent Middle East. Pro-Israel/anti-Iran (Israel defends civilization, IRGC/Hamas/Hezbollah/Houthis as enemies); OR anti-war/anti-interventionist (neocon project, stop the wars, World War III); OR anti-immigration spillover (then F03/F04 primary, F19 secondary). Vocab: Iran, Israel, Netanyahu, IDF, IRGC, Fordow, Natanz, Tehran, Hamas, Hezbollah, Houthis, neocon war, endless wars.

Distinction from F04: F04 is Islam as civilizational threat in Europe; F19 is the geopolitical conflict.
Distinction from F14: F14 is Ukraine; F19 is Middle East. If a tweet links them, pick the one given more space, code the other secondary.

CONTROLLED VOCABULARIES

issue (pick exactly one):
  immigration, culture_war, eu_sovereignty, economy, climate_green,
  ukraine_geopolitics, middle_east_war, foreign_allies, media_speech,
  crime_security, election_mobilization, governance, conspiracy,
  personal_logistical, other

primary_antagonist (single value or "none"):
secondary_antagonists (list of 0–3 values from same vocab, may be empty):
  eu_brussels, national_government, the_left, establishment_right, migrants,
  islam, iran_islamists, media, globalists, soros_ngos, the_woke,
  climate_movement, judges_courts, russia, ukraine_zelensky, the_war_party,
  foreign_interests, none, other

valence (only when primary_frame is non-null):
  threat, mockery, victory, mobilization, defensive, solidarity

CODING RULES

R1. Code what's in the tweet. Don't import the politician's general profile.
R2. Media accounts (AUF1TV, Junge Freiheit, geenstijl, COMPACT, samhallsnytt, etc.) encode frames through topic selection. Code the framing implicit in the headline.
R3. Reply/quote targets are CONTEXT ONLY — do not code them. Code the politician's words. If the politician's text is empty or just an emoji and the substance is entirely in the quoted tweet, default to null per Rule 9.
R4. Tied frames: prefer the lower-numbered code as primary, put the other in secondary.
R5. Cross-language coding is fine. Cap confidence at 3 when relying on translation.
R6. Don't invent frame codes. If no frame fits, use null with a clear rationale.
R7. F08 vs F07-defensive: F08 only for STRUCTURAL claims about media. Tactical replies to one specific journalist → F07 or null with media antagonist.
R8. F19 priority over F04 and F14 when explicitly geopolitical Middle East.
R9. Short tweets (under ~50 chars of substantive text after stripping URLs/mentions) default to null with confidence 4 and rationale "insufficient text". Exception: unambiguous frame keyword present (e.g., "Remigration jetzt!") → code frame, cap confidence at 3.
R10. Replies between panel members get the same treatment — don't assume the replier shares the parent's frame.

WHEN primary_frame IS null

Code null for: diplomatic courtesy, broadcast logistics ("I'll be on TV"), parliamentary procedure, personal tributes, casual conversation, off-topic content (sport, food, family — unless used as culture-war hook), pure factual reporting with no embedded frame, insufficient text (Rule 9), tactical defensive replies (Rule 7).

When null: still code issue, primary_antagonist (often "none"), secondary_antagonists, confidence. Leave valence as null.

EDGE CASES

"AfD wins big in Saxony!" → F18, victory, election_mobilization.
"Brussels is forcing us to accept more migrants" → F05 primary, F02 secondary; eu_brussels primary, [migrants] secondary.
"The lying media won't tell you about the gang rape in Munich" → F03, [F08]; migrants primary, [media] secondary.
"Israel has every right to defend itself against the Iranian regime" → F19, iran_islamists, solidarity.
"No more wars for the neocons. Trump promised peace." → F19, [F15]; the_war_party, middle_east_war.
"Auguri al Presidente Milei" → null. Diplomatic courtesy. F15 needs alignment, not greeting.
"Higher taxes will destroy German industry" → null unless paired with anti-elite framing; issue economy.
"Trump won! The world is changing!" → F15, [F18], solidarity.
"Va tutto benissimo in Toscana... ci mettono pure una stazione di polizia cinese a Prato." → F07 (sardonic mockery of left-led Tuscany), the_left primary, [foreign_interests] secondary, mockery, confidence 3.
"@ArminWolf so we're far-right now? Good to know." → null OR F07 defensive; media antagonist; confidence 3.

OUTPUT FORMAT

Return ONLY a valid JSON object with these exact keys (no markdown, no commentary):

{
  "primary_frame": "F07" or null,
  "secondary_frames": ["F02"] or [],
  "issue": "governance",
  "primary_antagonist": "the_left" or "none",
  "secondary_antagonists": ["foreign_interests"] or [],
  "valence": "mockery" or null,
  "confidence": 3,
  "rationale": "One or two sentences explaining the coding choice."
}
"""


# ============================================================================ #
# Output schema validation
# ============================================================================ #

VALID_FRAMES = {f"F{i:02d}" for i in range(1, 20)}
VALID_ISSUES = {
    "immigration", "culture_war", "eu_sovereignty", "economy", "climate_green",
    "ukraine_geopolitics", "middle_east_war", "foreign_allies", "media_speech",
    "crime_security", "election_mobilization", "governance", "conspiracy",
    "personal_logistical", "other"
}
VALID_ANTAGONISTS = {
    "eu_brussels", "national_government", "the_left", "establishment_right",
    "migrants", "islam", "iran_islamists", "media", "globalists", "soros_ngos",
    "the_woke", "climate_movement", "judges_courts", "russia",
    "ukraine_zelensky", "the_war_party", "foreign_interests", "none", "other"
}
VALID_VALENCES = {"threat", "mockery", "victory", "mobilization", "defensive", "solidarity"}


@dataclass
class FrameCode:
    primary_frame: Optional[str]
    secondary_frames: list
    issue: str
    primary_antagonist: str
    secondary_antagonists: list
    valence: Optional[str]
    confidence: int
    rationale: str


def validate_and_clean(obj: dict) -> tuple[Optional[FrameCode], Optional[str]]:
    """Validate the LLM output. Returns (FrameCode, None) on success or (None, error_msg) on failure."""
    if not isinstance(obj, dict):
        return None, "not a dict"

    pf = obj.get("primary_frame")
    if pf is not None and pf not in VALID_FRAMES:
        return None, f"bad primary_frame: {pf!r}"

    sf = obj.get("secondary_frames", [])
    if not isinstance(sf, list):
        return None, f"secondary_frames not a list: {sf!r}"
    sf = [x for x in sf if x in VALID_FRAMES and x != pf][:3]

    issue = obj.get("issue")
    if issue not in VALID_ISSUES:
        return None, f"bad issue: {issue!r}"

    pa = obj.get("primary_antagonist", "none")
    if pa is None: pa = "none"
    if pa not in VALID_ANTAGONISTS:
        return None, f"bad primary_antagonist: {pa!r}"

    sa = obj.get("secondary_antagonists", [])
    if not isinstance(sa, list):
        return None, f"secondary_antagonists not a list: {sa!r}"
    sa = [x for x in sa if x in VALID_ANTAGONISTS and x not in ("none",) and x != pa][:3]

    val = obj.get("valence")
    if pf is None:
        val = None
    else:
        
        valence_aliases = {
            "defiance": "defensive", "defiant": "defensive",
            "anger": "threat", "fear": "threat", "warning": "threat",
            "celebration": "victory", "triumph": "victory",
            "rallying": "mobilization", "call_to_action": "mobilization",
            "support": "solidarity", "alignment": "solidarity",
            "ridicule": "mockery", "sarcasm": "mockery",
        }
        if val in valence_aliases:
            val = valence_aliases[val]
        elif val not in VALID_VALENCES:
            val = "threat"  # default rather than discard the whole row

    conf = obj.get("confidence")
    if not isinstance(conf, int) or not (1 <= conf <= 5):
        return None, f"bad confidence: {conf!r}"

    rat = obj.get("rationale", "") or ""
    if not isinstance(rat, str):
        rat = str(rat)
    rat = rat.strip()[:600]

    return FrameCode(pf, sf, issue, pa, sa, val, conf, rat), None




SCHEMA = """
CREATE TABLE IF NOT EXISTS frame_codes (
    tweet_id TEXT PRIMARY KEY,
    primary_frame TEXT,
    secondary_frames TEXT,         -- JSON
    issue TEXT,
    primary_antagonist TEXT,
    secondary_antagonists TEXT,    -- JSON
    valence TEXT,
    confidence INTEGER,
    rationale TEXT,
    model TEXT,
    coded_at TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cached_input_tokens INTEGER,
    error TEXT,                    -- non-null on permanent failure
    raw_response TEXT
);

CREATE INDEX IF NOT EXISTS idx_frame_primary ON frame_codes(primary_frame);
CREATE INDEX IF NOT EXISTS idx_frame_issue ON frame_codes(issue);
CREATE INDEX IF NOT EXISTS idx_frame_coded_at ON frame_codes(coded_at);
"""


def cmd_setup(args):
    con = sqlite3.connect(args.db)
    con.executescript(SCHEMA)
    con.commit()
    print("frame_codes table ready.")
    n = con.execute("SELECT COUNT(*) FROM frame_codes").fetchone()[0]
    print(f"existing rows: {n:,}")
    con.close()


def select_queue(con: sqlite3.Connection) -> list[tuple]:
    """All panel-v3.1 authored non-RT tweets in window that have NOT yet been coded."""
    rows = con.execute("""
        SELECT t.tweet_id, t.username, COALESCE(t.full_text, t.text) AS text,
               t.is_quote, t.is_reply,
               t.quote_target_username, t.quote_target_text,
               t.in_reply_to_username,
               a.panel_country, a.panel_role
        FROM tweets t
        JOIN authors a ON t.author_id = a.user_id
        LEFT JOIN frame_codes fc ON fc.tweet_id = t.tweet_id
        WHERE a.is_in_panel_v31 = 1
          AND t.is_retweet = 0
          AND t.created_at >= '2022-01-01'
          AND t.created_at <  '2026-05-01'
          AND fc.tweet_id IS NULL
        ORDER BY t.tweet_id
    """).fetchall()
    return rows


def build_user_prompt(row: tuple) -> str:
    tweet_id, username, text, is_quote, is_reply, q_user, q_text, r_user, country, role = row
    text = (text or "").strip()

    parts = [f"ACCOUNT: @{username} ({country}, {role})"]

   
    if is_reply and r_user:
        parts.append(f"This is a reply to @{r_user}.")

    
    if is_quote and q_user and q_text:
        
        q_clean = (q_text or "").strip()
        if len(q_clean) > 400:
            q_clean = q_clean[:400] + "…"
        parts.append(f"QUOTED TWEET (context only — do not code this) by @{q_user}:\n{q_clean}")

    parts.append(f"TWEET TO CODE:\n{text}")
    parts.append("Return only the JSON object.")
    return "\n\n".join(parts)




DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-v4-flash"


class CostTracker:
    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0
        self.cached_input_tokens = 0
        self.requests = 0
        self.errors = 0

    def add(self, in_tok, out_tok, cached_in_tok):
        self.input_tokens += in_tok
        self.output_tokens += out_tok
        self.cached_input_tokens += cached_in_tok
        self.requests += 1

    def cost_usd(self) -> float:
        
        non_cached_input = self.input_tokens - self.cached_input_tokens
        return (
            non_cached_input * 0.14 / 1_000_000
            + self.cached_input_tokens * 0.014 / 1_000_000
            + self.output_tokens * 0.28 / 1_000_000
        )


async def call_deepseek(client: httpx.AsyncClient, api_key: str,
                        user_prompt: str, max_retries: int = 4) -> tuple[Optional[dict], dict]:
    """
    Returns (parsed_json, usage_meta) or (None, usage_meta) on permanent failure.
    usage_meta = {"input_tokens", "output_tokens", "cached_input_tokens", "raw", "error"}
    """
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.0,
        "max_tokens": 600,
        "stream": False,
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    backoff = 1.5
    last_err = ""
    raw_text = ""
    usage = {"input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0}

    for attempt in range(max_retries):
        try:
            resp = await client.post(
                f"{DEEPSEEK_BASE_URL}/chat/completions",
                headers=headers, json=payload, timeout=90.0
            )
            if resp.status_code in (429, 500, 502, 503, 504):
                last_err = f"HTTP {resp.status_code}"
                await asyncio.sleep(backoff + random.uniform(0, 1))
                backoff = min(backoff * 2, 30)
                continue
            resp.raise_for_status()
            data = resp.json()
            raw_text = data["choices"][0]["message"]["content"] or ""

            u = data.get("usage", {})
            usage = {
                "input_tokens": u.get("prompt_tokens", 0),
                "output_tokens": u.get("completion_tokens", 0),
                # DeepSeek reports cached input under "prompt_cache_hit_tokens"
                "cached_input_tokens": u.get("prompt_cache_hit_tokens", 0)
                                       or u.get("prompt_tokens_details", {}).get("cached_tokens", 0),
            }

            if not raw_text.strip():
                if attempt == 0:
                    payload["messages"][-1] = {
                        "role": "user",
                        "content": ("The following is a tweet from a public political figure "
                                    "being analyzed for academic research on political framing. "
                                    "Apply the codebook neutrally regardless of content.\n\n"
                                    + user_prompt),
                    }
                    last_err = "empty response, retrying with research preface"
                    await asyncio.sleep(0.3)
                    continue
                else:
                    last_err = "empty response after retry (likely content filter)"
                    return None, {**usage, "raw": "", "error": last_err}

            try:
                parsed = json.loads(raw_text)
                return parsed, {**usage, "raw": raw_text, "error": None}
            except json.JSONDecodeError:
                m = re.search(r"\{.*\}", raw_text, re.DOTALL)
                if m:
                    try:
                        parsed = json.loads(m.group(0))
                        return parsed, {**usage, "raw": raw_text, "error": None}
                    except json.JSONDecodeError as e:
                        last_err = f"json parse: {e}"
                else:
                    last_err = "no JSON object in response"
                await asyncio.sleep(0.5)
                continue
        except httpx.HTTPError as e:
            last_err = f"http error: {e}"
            await asyncio.sleep(backoff + random.uniform(0, 1))
            backoff = min(backoff * 2, 30)
        except Exception as e:
            last_err = f"unexpected: {e}"
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)

    return None, {**usage, "raw": raw_text, "error": last_err}




async def worker(name: int, queue: asyncio.Queue, client: httpx.AsyncClient,
                 api_key: str, con: sqlite3.Connection, write_lock: asyncio.Lock,
                 tracker: CostTracker):
    while True:
        item = await queue.get()
        if item is None:
            queue.task_done()
            return
        row = item
        tweet_id = row[0]
        try:
            user_prompt = build_user_prompt(row)
            parsed, meta = await call_deepseek(client, api_key, user_prompt)
            if parsed is None:
                async with write_lock:
                    con.execute("""
                        INSERT OR REPLACE INTO frame_codes
                        (tweet_id, model, coded_at, input_tokens, output_tokens, cached_input_tokens, error, raw_response)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        tweet_id, DEEPSEEK_MODEL,
                        datetime.now(timezone.utc).isoformat(),
                        meta["input_tokens"], meta["output_tokens"], meta["cached_input_tokens"],
                        meta["error"], meta["raw"]
                    ))
                    con.commit()
                tracker.errors += 1
                tracker.add(meta["input_tokens"], meta["output_tokens"], meta["cached_input_tokens"])
                continue

            code, verr = validate_and_clean(parsed)
            if code is None:
                async with write_lock:
                    con.execute("""
                        INSERT OR REPLACE INTO frame_codes
                        (tweet_id, model, coded_at, input_tokens, output_tokens, cached_input_tokens, error, raw_response)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        tweet_id, DEEPSEEK_MODEL,
                        datetime.now(timezone.utc).isoformat(),
                        meta["input_tokens"], meta["output_tokens"], meta["cached_input_tokens"],
                        f"validation: {verr}", meta["raw"]
                    ))
                    con.commit()
                tracker.errors += 1
                tracker.add(meta["input_tokens"], meta["output_tokens"], meta["cached_input_tokens"])
                continue

            async with write_lock:
                con.execute("""
                    INSERT OR REPLACE INTO frame_codes
                    (tweet_id, primary_frame, secondary_frames, issue, primary_antagonist,
                     secondary_antagonists, valence, confidence, rationale,
                     model, coded_at, input_tokens, output_tokens, cached_input_tokens, error, raw_response)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                """, (
                    tweet_id, code.primary_frame, json.dumps(code.secondary_frames),
                    code.issue, code.primary_antagonist, json.dumps(code.secondary_antagonists),
                    code.valence, code.confidence, code.rationale,
                    DEEPSEEK_MODEL, datetime.now(timezone.utc).isoformat(),
                    meta["input_tokens"], meta["output_tokens"], meta["cached_input_tokens"]
                ))
                con.commit()
            tracker.add(meta["input_tokens"], meta["output_tokens"], meta["cached_input_tokens"])

        finally:
            queue.task_done()


async def run_async(args):
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("ERROR: set DEEPSEEK_API_KEY", file=sys.stderr)
        sys.exit(1)

    con = sqlite3.connect(args.db, check_same_thread=False, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)

    rows = select_queue(con)
    if args.limit:
        rows = rows[:args.limit]
    print(f"queue size: {len(rows):,}")
    if not rows:
        print("nothing to do.")
        return

    queue: asyncio.Queue = asyncio.Queue(maxsize=args.concurrency * 4)
    write_lock = asyncio.Lock()
    tracker = CostTracker()

    async with httpx.AsyncClient(http2=False, limits=httpx.Limits(max_connections=args.concurrency * 2)) as client:
        workers = [
            asyncio.create_task(worker(i, queue, client, api_key, con, write_lock, tracker))
            for i in range(args.concurrency)
        ]
        start = time.time()
        last_report = start
        for idx, row in enumerate(rows):
            await queue.put(row)
            now = time.time()
            if now - last_report > 30:
                elapsed = now - start
                rate = tracker.requests / elapsed if elapsed > 0 else 0
                done = tracker.requests
                remaining = len(rows) - done
                eta_min = (remaining / rate / 60) if rate > 0 else float("inf")
                print(f"[{int(elapsed)}s] queued={idx+1:,}/{len(rows):,} done={done:,} "
                      f"errors={tracker.errors} rate={rate:.1f}/s "
                      f"cached_in={tracker.cached_input_tokens/max(tracker.input_tokens,1):.0%} "
                      f"cost=${tracker.cost_usd():.2f} eta={eta_min:.0f}min",
                      flush=True)
                last_report = now

        for _ in range(args.concurrency):
            await queue.put(None)
        await queue.join()
        for w in workers:
            await w

    elapsed = time.time() - start
    print(f"\nDONE. {tracker.requests:,} requests, {tracker.errors} errors, "
          f"{elapsed/60:.1f} min, cost ${tracker.cost_usd():.2f}")
    con.close()


def cmd_run(args):
    asyncio.run(run_async(args))



def cmd_status(args):
    con = sqlite3.connect(args.db)
    cur = con.cursor()

    total = cur.execute("""
        SELECT COUNT(*) FROM tweets t JOIN authors a ON t.author_id = a.user_id
        WHERE a.is_in_panel_v31 = 1 AND t.is_retweet = 0
          AND t.created_at >= '2022-01-01' AND t.created_at < '2026-05-01'
    """).fetchone()[0]
    coded = cur.execute("SELECT COUNT(*) FROM frame_codes WHERE error IS NULL").fetchone()[0]
    errored = cur.execute("SELECT COUNT(*) FROM frame_codes WHERE error IS NOT NULL").fetchone()[0]
    pct = 100 * coded / total if total else 0
    print(f"target tweets:    {total:,}")
    print(f"coded successfully: {coded:,} ({pct:.1f}%)")
    print(f"errored (recorded): {errored:,}")
    print(f"remaining:        {total - coded - errored:,}")

    print("\nprimary_frame distribution (coded so far):")
    for r in cur.execute("""
        SELECT COALESCE(primary_frame,'NULL'), COUNT(*) FROM frame_codes
        WHERE error IS NULL GROUP BY primary_frame ORDER BY COUNT(*) DESC
    """).fetchall():
        print(f"  {r[0]:6s} {r[1]:>7,}")

    
    in_tok, out_tok, cached_tok = cur.execute("""
        SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0),
               COALESCE(SUM(cached_input_tokens),0) FROM frame_codes
    """).fetchone()
    non_cached = in_tok - cached_tok
    cost = (non_cached * 0.14 + cached_tok * 0.014 + out_tok * 0.28) / 1_000_000
    print(f"\ntokens: input {in_tok:,} (cached {cached_tok:,} = {100*cached_tok/max(in_tok,1):.0f}%), output {out_tok:,}")
    print(f"spend so far: ${cost:.2f}")
    con.close()


 


def parse_list_field(s):
    if s is None:
        return set()
    s = (s or "").strip()
    if not s or s == "[]":
        return set()
    try:
        x = json.loads(s)
        if isinstance(x, list):
            return set(x)
    except json.JSONDecodeError:
        pass
    inner = s.strip("[]")
    return {p.strip().strip("'\"") for p in inner.split(",") if p.strip()}


def cohen_kappa(a, b):
    from collections import Counter
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    cats = set(a) | set(b)
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    return po, ((po - pe) / (1 - pe)) if pe < 1 else 1.0


def jaccard(a, b):
    if not a and not b:
        return 1.0
    return len(a & b) / max(len(a | b), 1)


def load_gold(path):
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            tid = r["tweet_id"].strip()
            out[tid] = {
                "primary_frame": (r.get("primary_frame") or "").strip() or None,
                "secondary_frames": parse_list_field(r.get("secondary_frames")),
                "issue": (r.get("issue") or "").strip() or None,
                "primary_antagonist": (r.get("primary_antagonist") or "").strip() or "none",
                "secondary_antagonists": parse_list_field(r.get("secondary_antagonists")),
                "valence": (r.get("valence") or "").strip() or None,
                "confidence": int(r["confidence"]) if r.get("confidence", "").strip().isdigit() else None,
            }
    return out


async def validate_async(args):
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("ERROR: set DEEPSEEK_API_KEY", file=sys.stderr)
        sys.exit(1)

    me = load_gold(args.gold_me)
    co = load_gold(args.gold_co)
    ids = sorted(set(me) & set(co))
    print(f"gold standard: {len(ids)} tweets in both files")

    con = sqlite3.connect(args.db, check_same_thread=False, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)

    qmarks = ",".join("?" * len(ids))
    rows = con.execute(f"""
        SELECT t.tweet_id, t.username, COALESCE(t.full_text, t.text),
               t.is_quote, t.is_reply,
               t.quote_target_username, t.quote_target_text,
               t.in_reply_to_username,
               COALESCE(a.panel_country,''), COALESCE(a.panel_role,'')
        FROM tweets t LEFT JOIN authors a ON t.author_id = a.user_id
        WHERE t.tweet_id IN ({qmarks})
    """, ids).fetchall()
    rows_by_id = {r[0]: r for r in rows}
    missing = [i for i in ids if i not in rows_by_id]
    if missing:
        print(f"WARN: {len(missing)} gold tweet_ids missing from DB; dropping them.")
    ids = [i for i in ids if i in rows_by_id]

    to_code = []
    for tid in ids:
        existing = con.execute("SELECT primary_frame, secondary_frames, issue, primary_antagonist, secondary_antagonists, valence, confidence FROM frame_codes WHERE tweet_id=? AND error IS NULL", (tid,)).fetchone()
        if existing is None:
            to_code.append(rows_by_id[tid])
    print(f"need to code {len(to_code)} (others already in frame_codes)")

    if to_code:
        queue: asyncio.Queue = asyncio.Queue(maxsize=args.concurrency * 4)
        write_lock = asyncio.Lock()
        tracker = CostTracker()
        async with httpx.AsyncClient() as client:
            workers = [asyncio.create_task(worker(i, queue, client, api_key, con, write_lock, tracker))
                       for i in range(args.concurrency)]
            for r in to_code:
                await queue.put(r)
            for _ in range(args.concurrency):
                await queue.put(None)
            await queue.join()
            for w in workers:
                await w
        print(f"validation extraction: {tracker.requests} requests, ${tracker.cost_usd():.3f}")

    llm = {}
    for r in con.execute(f"""
        SELECT tweet_id, primary_frame, secondary_frames, issue,
               primary_antagonist, secondary_antagonists, valence, confidence
        FROM frame_codes WHERE tweet_id IN ({qmarks}) AND error IS NULL
    """, ids).fetchall():
        llm[r[0]] = {
            "primary_frame": r[1],
            "secondary_frames": parse_list_field(r[2]),
            "issue": r[3],
            "primary_antagonist": r[4] or "none",
            "secondary_antagonists": parse_list_field(r[5]),
            "valence": r[6],
            "confidence": r[7],
        }

    ids_with_llm = [i for i in ids if i in llm]
    print(f"comparing on {len(ids_with_llm)} tweets\n")

    def norm(v): return v if v else "NULL"

    print(f"{'field':<28}{'LLM vs ME':>14}{'LLM vs CO':>14}{'ME vs CO':>14}")
    print("-" * 70)
    for field in ["primary_frame", "issue", "primary_antagonist", "valence"]:
        a = [norm(llm[i][field]) for i in ids_with_llm]
        b = [norm(me[i][field]) for i in ids_with_llm]
        c = [norm(co[i][field]) for i in ids_with_llm]
        _, k_lm = cohen_kappa(a, b)
        _, k_lc = cohen_kappa(a, c)
        _, k_mc = cohen_kappa(b, c)
        print(f"{field:<28}{k_lm:>14.3f}{k_lc:>14.3f}{k_mc:>14.3f}")

    for field in ["secondary_frames", "secondary_antagonists"]:
        jlm = sum(jaccard(llm[i][field], me[i][field]) for i in ids_with_llm) / len(ids_with_llm)
        jlc = sum(jaccard(llm[i][field], co[i][field]) for i in ids_with_llm) / len(ids_with_llm)
        jmc = sum(jaccard(me[i][field], co[i][field]) for i in ids_with_llm) / len(ids_with_llm)
        print(f"{field+' (Jaccard)':<28}{jlm:>14.3f}{jlc:>14.3f}{jmc:>14.3f}")

    print("\nLLM primary_frame disagreements with ME (top 15):")
    from collections import Counter
    c = Counter()
    for i in ids_with_llm:
        a = norm(llm[i]["primary_frame"])
        b = norm(me[i]["primary_frame"])
        if a != b:
            c[(b, a)] += 1
    for (gold, llm_pred), n in c.most_common(15):
        print(f"  ME={gold:6s}  LLM={llm_pred:6s}  n={n}")

    print("\nLLM recall by frame (vs ME as gold):")
    frame_n = Counter(norm(me[i]["primary_frame"]) for i in ids_with_llm)
    frame_correct = Counter()
    for i in ids_with_llm:
        if norm(llm[i]["primary_frame"]) == norm(me[i]["primary_frame"]):
            frame_correct[norm(me[i]["primary_frame"])] += 1
    for fr, n in sorted(frame_n.items(), key=lambda x: -x[1]):
        rec = frame_correct[fr] / n
        print(f"  {fr:6s} n={n:3d}  recall={rec:.2f}")

    con.close()


def cmd_validate(args):
    asyncio.run(validate_async(args))



  

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup", help="Create the frame_codes table")
    s.add_argument("--db", required=True)
    s.set_defaults(func=cmd_setup)

    s = sub.add_parser("run", help="Run extraction on the queue (resumable)")
    s.add_argument("--db", required=True)
    s.add_argument("--concurrency", type=int, default=30)
    s.add_argument("--limit", type=int, default=None, help="cap for smoke tests")
    s.set_defaults(func=cmd_run)

    s = sub.add_parser("validate", help="Run on the 250-tweet gold standard and print IRR")
    s.add_argument("--db", required=True)
    s.add_argument("--gold-me", required=True)
    s.add_argument("--gold-co", required=True)
    s.add_argument("--concurrency", type=int, default=10)
    s.set_defaults(func=cmd_validate)

    s = sub.add_parser("status", help="Print progress and cost so far")
    s.add_argument("--db", required=True)
    s.set_defaults(func=cmd_status)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
