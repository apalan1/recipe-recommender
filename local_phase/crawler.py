import requests
from bs4 import BeautifulSoup
import re
import os
import time

SITEMAP_INDEX = [
    f"https://www.budgetbytes.com/post-sitemap{i}.xml"
    for i in range(1, 2)  # BudgetBytes has 2 sitemaps found
]

OUTPUT_PATH = "data/recipe_urls.txt"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# -----------------------------------------------------------
# Helper: Check if a page is actually a recipe
# -----------------------------------------------------------
def is_valid_recipe(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return False

        soup = BeautifulSoup(r.text, "html.parser")

        # Required recipe markers:
        has_name = soup.select_one(".wprm-recipe-name")
        has_ing = soup.select(".wprm-recipe-ingredient")

        return bool(has_name and has_ing)

    except:
        return False


# -----------------------------------------------------------
# Main crawler
# -----------------------------------------------------------
def main():
    os.makedirs("data", exist_ok=True)
    all_urls = []

    print("Fetching BudgetBytes recipe sitemaps...\n")

    # loop through all sitemaps
    for sm_url in SITEMAP_INDEX:
        print(f"Fetching: {sm_url}")

        try:
            r = requests.get(sm_url, headers=HEADERS, timeout=10)
            r.raise_for_status()
        except Exception as e:
            print(f"   ✗ Failed to fetch sitemap: {e}")
            continue

        urls = re.findall(r"<loc>(.*?)</loc>", r.text)
        print(f"   → Found {len(urls)} URLs")
        all_urls.extend(urls)

        time.sleep(0.5)

    print(f"\nTotal URLs gathered from all sitemaps: {len(all_urls)}\n")

    valid_recipe_urls = []

    # Validate recipes
    print("Validating recipe pages...\n")
    for url in all_urls:
        print(f"Checking: {url}")
        if is_valid_recipe(url):
            print("   ✓ Valid recipe")
            valid_recipe_urls.append(url)
        else:
            print("   ✗ Not a recipe")

        time.sleep(0.5)

    # Save results
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        for u in valid_recipe_urls:
            f.write(u + "\n")

    print("\n======================================")
    print(f"Valid recipes found: {len(valid_recipe_urls)}")
    print(f"Saved to: {OUTPUT_PATH}")
    print("======================================\n")


if __name__ == "__main__":
    main()
