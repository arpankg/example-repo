"""
Extract all phone calls from Close CRM using the Close API.

Usage:
    export CLOSE_API_KEY="your_api_key_here"
    python extract_close_calls.py [--output calls.json] [--csv calls.csv]

API Docs: https://developer.close.com/resources/activities/call/
"""

import argparse
import csv
import json
import os
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE_URL = "https://api.close.com/api/v1"
CALLS_ENDPOINT = f"{BASE_URL}/activity/call/"
PAGE_SIZE = 100  # max per request


def get_api_key():
    key = os.environ.get("CLOSE_API_KEY")
    if not key:
        print("Error: CLOSE_API_KEY environment variable is not set.", file=sys.stderr)
        print("Get your API key from Close → Settings → API Keys.", file=sys.stderr)
        sys.exit(1)
    return key


def fetch_page(api_key, skip=0, limit=PAGE_SIZE):
    """Fetch a single page of call activities."""
    params = {"_skip": skip, "_limit": limit}
    url = f"{CALLS_ENDPOINT}?{urlencode(params)}"

    request = Request(url)
    # Close uses HTTP Basic Auth with API key as username, empty password
    import base64
    credentials = base64.b64encode(f"{api_key}:".encode()).decode()
    request.add_header("Authorization", f"Basic {credentials}")
    request.add_header("Accept", "application/json")

    max_retries = 4
    for attempt in range(max_retries):
        try:
            with urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode())
        except HTTPError as e:
            if e.code == 429:
                retry_after = int(e.headers.get("Retry-After", 2 ** (attempt + 1)))
                print(f"  Rate limited. Waiting {retry_after}s...", file=sys.stderr)
                time.sleep(retry_after)
                continue
            elif e.code == 401:
                print("Error: Invalid API key (401 Unauthorized).", file=sys.stderr)
                sys.exit(1)
            else:
                raise
        except URLError:
            if attempt < max_retries - 1:
                wait = 2 ** (attempt + 1)
                print(f"  Network error. Retrying in {wait}s...", file=sys.stderr)
                time.sleep(wait)
                continue
            raise
    return None


def fetch_all_calls(api_key):
    """Fetch all call activities using pagination."""
    all_calls = []
    skip = 0

    while True:
        print(f"Fetching calls {skip}–{skip + PAGE_SIZE}...", file=sys.stderr)
        result = fetch_page(api_key, skip=skip, limit=PAGE_SIZE)
        if result is None:
            print("Error: Failed to fetch calls after retries.", file=sys.stderr)
            sys.exit(1)

        calls = result.get("data", [])
        all_calls.extend(calls)

        if not result.get("has_more", False):
            break

        skip += PAGE_SIZE

    return all_calls


def write_csv(calls, filepath):
    """Write calls to a CSV file."""
    if not calls:
        print("No calls to write.", file=sys.stderr)
        return

    fields = [
        "id",
        "date_created",
        "date_updated",
        "direction",
        "disposition",
        "status",
        "duration",
        "call_method",
        "cost",
        "phone",
        "remote_phone",
        "local_phone",
        "user_id",
        "user_name",
        "lead_id",
        "lead_name",
        "contact_id",
        "contact_name",
        "note",
        "recording_url",
        "voicemail_url",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()

        for call in calls:
            row = {
                "id": call.get("id", ""),
                "date_created": call.get("date_created", ""),
                "date_updated": call.get("date_updated", ""),
                "direction": call.get("direction", ""),
                "disposition": call.get("disposition", ""),
                "status": call.get("status", ""),
                "duration": call.get("duration", ""),
                "call_method": call.get("call_method", ""),
                "cost": call.get("cost", ""),
                "phone": call.get("phone", ""),
                "remote_phone": call.get("remote_phone", ""),
                "local_phone": call.get("local_phone", ""),
                "user_id": call.get("user_id", ""),
                "user_name": call.get("user_name", ""),
                "lead_id": call.get("lead_id", ""),
                "lead_name": call.get("lead_name", ""),
                "contact_id": call.get("contact_id", ""),
                "contact_name": call.get("contact_name", ""),
                "note": call.get("note", ""),
                "recording_url": call.get("recording_url", ""),
                "voicemail_url": call.get("voicemail_url", ""),
            }
            writer.writerow(row)

    print(f"CSV written to {filepath}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Extract all phone calls from Close CRM.")
    parser.add_argument("--output", "-o", help="Output JSON file path (default: stdout)")
    parser.add_argument("--csv", help="Also write results to a CSV file")
    args = parser.parse_args()

    api_key = get_api_key()
    calls = fetch_all_calls(api_key)

    print(f"\nFetched {len(calls)} calls total.", file=sys.stderr)

    if args.csv:
        write_csv(calls, args.csv)

    output = json.dumps(calls, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"JSON written to {args.output}", file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    main()
