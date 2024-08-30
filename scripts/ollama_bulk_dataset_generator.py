import argparse
import csv
import hashlib
import json
import os
import re
import time
from typing import List, Dict, Tuple

import requests

OLLAMA_URL = "http://localhost:11434"

VALID_TEAMS = {
    "UI Team", "Backend Team", "Database Team", "DevOps Team",
    "Mobile Team", "Security Team", "Analytics Team", "QA Team"
}

CSV_FIELDS = ["bug_id", "title", "description", "assignee_team"]


PROMPT_TEMPLATE = """You are generating realistic software bug tickets.

Output strictly a JSON array of objects with keys:
- "title": short, specific (5–12 words), no trailing punctuation.
- "description": 1–3 sentences, concise but concrete (what, where, reproduction hint).
- "assignee_team": one of exactly: ["UI Team","Backend Team","Database Team","DevOps Team","Mobile Team","Security Team","Analytics Team","QA Team"].

Constraints:
- No duplicate titles in the same batch.
- Vary domains across web, API, DB, mobile, security, analytics, devops, QA.
- Use precise language (HTTP verbs, endpoints, status codes, SQL terms, CSS props, mobile/FCM/APNs, etc.) where relevant.
- DO NOT include code fences, prose, or any text outside the JSON array.
- DO NOT include fields other than the three specified.
- Generate exactly {batch_size} items.

Examples of good titles:
- "Night mode leaves card headers unstyled"
- "PATCH /users returns 204 with JSON body"
- "Safari rejects multipart upload boundary"

Produce only the JSON array.
"""


def parse_args():
    p = argparse.ArgumentParser(description="Grow bugs.csv using Ollama-generated bug tickets.")
    p.add_argument("--outfile", default="bugs.csv", help="CSV file path (default: bugs.csv)")
    p.add_argument("--model", default="llama3", help="Ollama model name")
    p.add_argument("--target", type=int, default=200, help="Total new unique rows to add this run")
    p.add_argument("--batch-size", type=int, default=12, help="How many items to ask per LLM call")
    p.add_argument("--temperature", type=float, default=0.7, help="Sampling temperature")
    p.add_argument("--max-retries", type=int, default=4, help="Max retries per generation batch")
    p.add_argument("--sleep", type=float, default=0.5, help="Sleep seconds between requests")
    return p.parse_args()


def ensure_csv(outpath: str):
    exists = os.path.exists(outpath)
    if not exists:
        with open(outpath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()


def load_existing(outpath: str) -> Tuple[int, set]:
    """
    Returns (max_bug_id, dedupe_set_of_hashes)
    """
    max_id = 0
    seen = set()
    if not os.path.exists(outpath):
        return (0, seen)
    with open(outpath, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                max_id = max(max_id, int(row.get("bug_id", 0)))
            except ValueError:
                pass
            h = hash_pair(row.get("title", ""), row.get("description", ""))
            seen.add(h)
    return (max_id, seen)


def hash_pair(title: str, description: str) -> str:
    norm_title = normalize_text(title)
    norm_desc  = normalize_text(description)
    h = hashlib.sha256((norm_title + "\n" + norm_desc).encode("utf-8")).hexdigest()
    return h


def normalize_text(t: str) -> str:
    t = t.replace("\r", " ").strip()
    t = re.sub(r"\s+", " ", t)
    return t


def clean_item(item: Dict) -> Dict:
    title = normalize_text(str(item.get("title", "")))[:200]
    # Remove trailing punctuation from title (keep internal punctuation)
    title = re.sub(r"[.:;!?\s]+$", "", title)

    description = normalize_text(str(item.get("description", "")))
    # keep descriptions reasonable length
    description = description[:1200]

    team = normalize_text(str(item.get("assignee_team", "")))
    if team not in VALID_TEAMS:
        # Try light normalization (case-insensitive match)
        for vt in VALID_TEAMS:
            if team.lower() == vt.lower():
                team = vt
                break
        else:
            # Fallback to heuristic mapping by keyword
            lower = team.lower()
            if any(k in lower for k in ["ui", "css", "front"]):
                team = "UI Team"
            elif any(k in lower for k in ["db", "sql", "postgres", "mysql"]):
                team = "Database Team"
            elif any(k in lower for k in ["ios", "android", "mobile"]):
                team = "Mobile Team"
            elif any(k in lower for k in ["sec", "xss", "csrf", "authz", "authn"]):
                team = "Security Team"
            elif any(k in lower for k in ["devops", "k8s", "kubernetes", "cicd", "pipeline", "infra"]):
                team = "DevOps Team"
            elif any(k in lower for k in ["analytics", "ab", "experiment", "tracking", "ga", "segment"]):
                team = "Analytics Team"
            elif any(k in lower for k in ["qa", "test", "selenium"]):
                team = "QA Team"
            else:
                # default most common
                team = "Backend Team"

    return {"title": title, "description": description, "assignee_team": team}


def request_from_ollama(model: str, prompt: str, temperature: float) -> str:
    """
    Calls /api/generate with streaming and returns the concatenated response text.
    """
    url = f"{OLLAMA_URL}/api/generate"
    payload = {
        "model": model,
        "prompt": prompt,
        "options": {"temperature": temperature},
        "stream": True
    }
    with requests.post(url, json=payload, stream=True, timeout=300) as r:
        r.raise_for_status()
        chunks = []
        for line in r.iter_lines():
            if not line:
                continue
            try:
                obj = json.loads(line.decode("utf-8"))
                if "response" in obj:
                    chunks.append(obj["response"])
            except json.JSONDecodeError:
                # ignore weird lines
                continue
        return "".join(chunks)


def extract_json_array(text: str) -> List[Dict]:
    """
    Attempts to extract and parse the first top-level JSON array from text.
    Robust to stray prose or accidental code fences.
    """
    # If fenced
    # Remove markdown fences
    text = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE).replace("```", "")
    # Find first '[' and matching last ']'
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON array found in model response.")
    candidate = text[start:end+1]
    # Sometimes there are trailing commas—attempt a light fix
    candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError as e:
        # Try a second pass: remove BOM or stray control chars
        candidate2 = candidate.encode("utf-8", "ignore").decode("utf-8")
        data = json.loads(candidate2)
    if not isinstance(data, list):
        raise ValueError("Top-level JSON is not an array.")
    # ensure dicts
    items = []
    for it in data:
        if isinstance(it, dict):
            items.append(it)
    return items


def generate_batch(model: str, batch_size: int, temperature: float, max_retries: int) -> List[Dict]:
    prompt = PROMPT_TEMPLATE.format(batch_size=batch_size)
    backoff = 1.5
    delay = 1.0
    last_err = None
    for _ in range(max_retries):
        try:
            raw = request_from_ollama(model, prompt, temperature)
            items = extract_json_array(raw)
            return items
        except Exception as e:
            last_err = e
            time.sleep(delay)
            delay *= backoff
    raise RuntimeError(f"Failed to get valid JSON from Ollama after {max_retries} tries: {last_err}")


def main():
    args = parse_args()
    ensure_csv(args.outfile)
    max_id, seen = load_existing(args.outfile)

    added = 0
    print(f"[init] Loaded {len(seen)} existing unique rows. Starting bug_id at {max_id + 1}.")

    with open(args.outfile, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        while added < args.target:
            try:
                batch = generate_batch(args.model, args.batch_size, args.temperature, args.max_retries)
            except Exception as e:
                print(f"[warn] generation error: {e}")
                time.sleep(max(1.0, args.sleep))
                continue

            cleaned = [clean_item(x) for x in batch]
            new_rows = []
            for item in cleaned:
                # validate minimal shape
                if not item["title"] or not item["description"] or item["assignee_team"] not in VALID_TEAMS:
                    continue
                h = hash_pair(item["title"], item["description"])
                if h in seen:
                    continue
                seen.add(h)
                max_id += 1
                new_rows.append({
                    "bug_id": max_id,
                    "title": item["title"],
                    "description": item["description"],
                    "assignee_team": item["assignee_team"]
                })

            if new_rows:
                writer.writerows(new_rows)
                f.flush()
                os.fsync(f.fileno())
                added += len(new_rows)
                print(f"[ok] appended {len(new_rows)} (total added this run: {added}/{args.target})")
            else:
                print("[info] batch yielded no new unique rows; adjusting temperature slightly to diversify...")
                # Nudge temperature for more variety
                args.temperature = min(1.2, args.temperature + 0.05)

            time.sleep(args.sleep)

    print(f"[done] Added {added} new unique rows to {args.outfile}.")


if __name__ == "__main__":
    main()
