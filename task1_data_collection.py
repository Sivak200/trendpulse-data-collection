"""
TrendPulse Task 1 — Data Collection
===================================

This script fetches trending story data from the HackerNews API and
categorises each story into one of five predefined categories based on
keywords appearing in the story title.  The categories and their associated
keywords are defined below.

The program performs the following steps:

1. It requests the list of top story IDs from the HackerNews API.  Only
   the first 500 IDs are considered to limit the amount of data processed.
2. For each category, it iterates through the list of IDs and requests
   individual story details from the API.  If the story title contains
   a keyword that matches the current category and the category has
   collected fewer than 25 stories, the story is recorded.
3. After processing each category, the script pauses for two seconds to
   respect API usage guidelines.  It does **not** pause between
   individual story fetches.
4. Once up to 25 stories have been collected for each category (or the
   list of available stories is exhausted), all collected stories are
   saved to a JSON file in a `data/` directory.  The filename includes
   the current date to uniquely identify the run.
5. The script prints a summary of how many stories were collected and
   where the data were saved.

If a network request fails for any reason (connection errors, timeouts,
non‑200 HTTP responses), the error is printed and processing continues
with the next item.  This ensures the script doesn't crash on transient
issues.

This script uses only standard library modules and the widely used
`requests` library.  It does not require any authentication or API keys
because the HackerNews API is publicly accessible.

Usage:
    python task1_data_collection.py

The script will create a `data/` directory (if not present) and write
a JSON file named `trends_YYYYMMDD.json` containing the collected
stories.

Author: TrendPulse Team
"""

import os
import json
import time
from datetime import datetime
from typing import Dict, List, Optional

import requests

# Base URLs for the HackerNews API
TOP_STORIES_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
ITEM_URL_TEMPLATE = "https://hacker-news.firebaseio.com/v0/item/{id}.json"

# HTTP headers for requests
HEADERS = {"User-Agent": "TrendPulse/1.0"}

# Category definitions
CATEGORIES: Dict[str, List[str]] = {
    "technology": [
        "AI", "software", "tech", "code", "computer",
        "data", "cloud", "API", "GPU", "LLM"
    ],
    "worldnews": [
        "war", "government", "country", "president", "election",
        "climate", "attack", "global"
    ],
    "sports": [
        "NFL", "NBA", "FIFA", "sport", "game",
        "team", "player", "league", "championship"
    ],
    "science": [
        "research", "study", "space", "physics", "biology",
        "discovery", "NASA", "genome"
    ],
    "entertainment": [
        "movie", "film", "music", "Netflix", "game",
        "book", "show", "award", "streaming"
    ],
}

def fetch_json(url: str) -> Optional[dict]:
    """Fetch JSON from the given URL with error handling.

    Returns the parsed JSON on success or ``None`` on failure.  Any
    exceptions or non‑200 status codes result in the function printing
    an error message and returning ``None``.

    Args:
        url: The URL to request.

    Returns:
        A dictionary representing the JSON response, or ``None`` if the
        request failed.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Request to {url} failed: {e}")
        return None


def assign_category(title: str) -> Optional[str]:
    """Assign a category to a story based on its title.

    The function performs a case‑insensitive search for any of the
    keywords defined in ``CATEGORIES``.  Categories are checked in the
    order they appear in ``CATEGORIES``.  If the title contains a
    keyword from multiple categories, the first matching category
    encountered is returned.

    Args:
        title: The story title.

    Returns:
        The name of the matching category, or ``None`` if no keywords
        match.
    """
    lower_title = title.lower()
    for category, keywords in CATEGORIES.items():
        for keyword in keywords:
            if keyword.lower() in lower_title:
                return category
    return None


def collect_stories() -> List[dict]:
    """Collect up to 25 stories per category from the top stories list.

    This function fetches the list of top story IDs and iterates over
    each category defined in ``CATEGORIES``.  For each category, it
    iterates through the list of top story IDs, fetches each story,
    assigns a category based on its title, and records the story if it
    matches the current category and the category hasn't yet collected
    25 stories.  After processing each category, the function sleeps
    for two seconds.

    Returns:
        A list of story dictionaries with the required fields.
    """
    stories: List[dict] = []
    # Fetch top story IDs
    data = fetch_json(TOP_STORIES_URL)
    if not data:
        print("Failed to fetch top stories; no data collected.")
        return stories
    # We only consider the first 500 IDs
    top_story_ids = data[:500]

    # Preload all story details in a cache to avoid repeated network calls
    story_cache: Dict[int, Optional[dict]] = {}

    # Loop over categories sequentially
    for category_name in CATEGORIES.keys():
        collected_count = 0
        print(f"Collecting category '{category_name}'...")
        for story_id in top_story_ids:
            if collected_count >= 25:
                break
            # Fetch or reuse story details
            if story_id not in story_cache:
                item_url = ITEM_URL_TEMPLATE.format(id=story_id)
                story_cache[story_id] = fetch_json(item_url)
            story = story_cache.get(story_id)
            # Skip if the story could not be fetched
            if not story:
                continue
            # Skip if title missing
            title = story.get("title")
            if not title:
                continue
            # Determine category for this story
            story_category = assign_category(title)
            if story_category != category_name:
                continue
            # We have a match; build the record
            record = {
                "post_id": story.get("id"),
                "title": title,
                "category": category_name,
                "score": story.get("score", 0),
                "num_comments": story.get("descendants", 0),
                "author": story.get("by"),
                "collected_at": datetime.now().isoformat(),
            }
            stories.append(record)
            collected_count += 1
        # Sleep for two seconds between categories
        time.sleep(2)
    return stories


def save_stories_to_file(stories: List[dict]) -> None:
    """Save the collected stories to a JSON file.

    The filename includes the current date in YYYYMMDD format.  The
    function creates a ``data/`` directory if it does not already
    exist and writes the stories list as JSON with indentation for
    readability.

    Args:
        stories: The list of story dictionaries to save.
    """
    # Determine current date for filename
    today = datetime.now().strftime("%Y%m%d")
    filename = f"trends_{today}.json"
    # Ensure data directory exists
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(data_dir, exist_ok=True)
    file_path = os.path.join(data_dir, filename)
    # Write JSON file
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(stories, f, ensure_ascii=False, indent=2)
    # Print summary
    print(f"Collected {len(stories)} stories. Saved to {os.path.join('data', filename)}")


def main() -> None:
    """Main entry point for the script."""
    stories = collect_stories()
    if not stories:
        print("No stories were collected.")
        return
    save_stories_to_file(stories)


if __name__ == "__main__":
    main()
