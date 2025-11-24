import requests
from bs4 import BeautifulSoup
import json
import os
import time
import re

# ======================================
# URL LIST FOR TESTING OR FULL SCRAPE
# ======================================
RECIPE_URLS_FILE = "data/recipe_urls.txt"  # full site list

# --------------------------------------
# Helper: clean HTML text
# --------------------------------------
def clean(el):
    if el and hasattr(el, "get_text"):
        return el.get_text(strip=True)
    return ""


# ======================================================
# Extract raw time text (prep, cook, total)
# ======================================================
def extract_time_text(soup, key):
    """
    Extracts times like:
      "10 minutes"
      "1 hour 30 minutes"
    Keys: prep, cook, total, marinate
    """

    candidate_keys = [key]

    if key == "marinate":
        candidate_keys += ["additional", "inactive", "rest", "resting"]

    for ck in candidate_keys:
        hours_span = soup.select_one(
            f"span.wprm-recipe-details-hours.wprm-recipe-{ck}_time"
        )
        minutes_span = soup.select_one(
            f"span.wprm-recipe-details-minutes.wprm-recipe-{ck}_time"
        )

        if hours_span or minutes_span:
            parts = []
            if hours_span:
                parts.append(f"{hours_span.get_text(strip=True)} hour")
            if minutes_span:
                parts.append(f"{minutes_span.get_text(strip=True)} minute")
            return " ".join(parts)

    return ""


# ======================================================
# Convert raw "2 hours 30 minutes" → 150 minutes
# ======================================================
def parse_time_to_minutes(text):
    text = text.lower()
    minutes = 0

    hr = re.findall(r"(\d+)\s*hour", text)
    if hr:
        minutes += int(hr[0]) * 60

    mn = re.findall(r"(\d+)\s*minute", text)
    if mn:
        minutes += int(mn[0])

    return minutes


# ======================================================
# MAIN SCRAPER FOR ONE RECIPE
# ======================================================
def scrape_recipe(url):

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }

    try:
        r = requests.get(url, headers=headers, timeout=10)
        r.raise_for_status()
    except Exception as e:
        print(f"[ERROR] Failed to fetch {url}: {e}")
        return None

    soup = BeautifulSoup(r.text, "html.parser")

    # -------------------------------
    # TITLE
    # -------------------------------
    title = clean(soup.find("h1", class_="entry-title"))

    # -------------------------------
    # INGREDIENTS WITH COSTS
    # -------------------------------
    ingredients = []
    total_cost = 0

    for item in soup.select("li.wprm-recipe-ingredient"):
        amount = clean(item.select_one(".wprm-recipe-ingredient-amount"))
        unit   = clean(item.select_one(".wprm-recipe-ingredient-unit"))
        name   = clean(item.select_one(".wprm-recipe-ingredient-name"))

        notes_el = item.select_one("span[class*='wprm-recipe-ingredient-notes']")
        notes = clean(notes_el)

        cost = None
        if "$" in notes:
            try:
                cost = float(notes.replace("(", "").replace(")", "").replace("$", ""))
                total_cost += cost
            except:
                cost = None

        ingredients.append({
            "amount": amount,
            "unit": unit,
            "name": name,
            "cost": cost
        })

    # -------------------------------
    # INSTRUCTIONS (deduplicated)
    # -------------------------------
    raw_steps = [
        clean(step)
        for step in soup.select("div.wprm-recipe-instruction-text")
    ]

    # remove duplicate steps
    instructions = list(dict.fromkeys(raw_steps))

    # -------------------------------
    # TIMES
    # -------------------------------
    prep_raw  = extract_time_text(soup, "prep")
    cook_raw  = extract_time_text(soup, "cook")
    total_raw = extract_time_text(soup, "total")

    prep_minutes  = parse_time_to_minutes(prep_raw)
    cook_minutes  = parse_time_to_minutes(cook_raw)
    total_minutes = parse_time_to_minutes(total_raw)

    if total_minutes == 0:
        total_minutes = prep_minutes + cook_minutes

    added_time = total_minutes - prep_minutes - cook_minutes
    if added_time < 0:
        added_time = 0

    # -------------------------------
    # FINAL DICT
    # -------------------------------
    return {
        "url": url,
        "title": title,
        "total_cost": total_cost,
        "prep_time": prep_minutes,
        "cook_time": cook_minutes,
        "added_time": added_time,
        "total_time": total_minutes,
        "ingredients": ingredients,
        "instructions": instructions,
    }


# ======================================================
# DRIVER
# ======================================================
def main():

    os.makedirs("data", exist_ok=True)

    # load URLs
    with open(RECIPE_URLS_FILE, "r") as f:
        recipe_urls = [line.strip() for line in f if line.strip()]

    all_recipes = []

    print(f"Scraping {len(recipe_urls)} recipes...\n")

    for i, url in enumerate(recipe_urls, 1):
        print(f"[{i}/{len(recipe_urls)}] {url}")
        data = scrape_recipe(url)
        if data:
            all_recipes.append(data)
        time.sleep(0.4)

    with open("data/recipes.json", "w", encoding="utf-8") as f:
        json.dump(all_recipes, f, indent=4)

    print("\nSaved recipes to data/recipes.json")


if __name__ == "__main__":
    main()
