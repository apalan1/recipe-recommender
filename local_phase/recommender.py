import sqlite3
import re

DB_PATH = "data/recipes.db"


# ---------------------------------------------------------
# Fuzzy text normalizer (keeps ingredient matching smart)
# ---------------------------------------------------------
def normalize(text):
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return text.strip()


# ---------------------------------------------------------
# User input → list of normalized words
# ---------------------------------------------------------
def parse_user_list(raw):
    if not raw:
        return []
    return [normalize(x) for x in raw.split(",") if x.strip()]


# ---------------------------------------------------------
# Fuzzy match: return True if any user ingredient word
# appears inside the recipe ingredient name
# ---------------------------------------------------------
def fuzzy_contains(recipe_ing, user_ing_list):
    recipe_norm = normalize(recipe_ing)
    return any(word in recipe_norm for word in user_ing_list)


# ---------------------------------------------------------
# MAIN RECOMMENDER FUNCTION
# ---------------------------------------------------------
def recommend(user_ingredients_raw, allergies_raw, max_time_raw):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Normalize inputs
    user_ingredients = parse_user_list(user_ingredients_raw)
    allergies = parse_user_list(allergies_raw)
    max_time = int(max_time_raw) if max_time_raw else None

    # Pull recipes + ingredients
    cur.execute("""
        SELECT id, url, title, total_time
        FROM recipes;
    """)
    recipes = cur.fetchall()

    results = []

    for recipe_id, url, title, total_time in recipes:

        # Pull all ingredients for this recipe
        cur.execute("""
            SELECT name, cost
            FROM ingredients
            WHERE recipe_id = ?
        """, (recipe_id,))
        ingredient_rows = cur.fetchall()

        ing_names = [row[0] for row in ingredient_rows]
        ing_costs = [row[1] for row in ingredient_rows]

        # -----------------------------------------
        # Allergy check
        # -----------------------------------------
        allergy_block = False
        for ing in ing_names:
            ing_norm = normalize(ing)
            for allergy in allergies:
                if allergy in ing_norm:
                    allergy_block = True
                    break

        if allergy_block:
            continue  # skip this recipe

        # -----------------------------------------
        # Ingredient matching
        # -----------------------------------------
        matched = sum(fuzzy_contains(ing, user_ingredients) for ing in ing_names)
        total_ings = len(ing_names)
        missing_ings = total_ings - matched
        missing_cost = sum(ing_costs[i] for i in range(total_ings) if not fuzzy_contains(ing_names[i], user_ingredients))

        # 1. User ingredient utilization (what % of MY list was used)
        if len(user_ingredients) > 0:
            user_util_percent = min(100, ((matched / len(user_ingredients)) * 100.0))
        else:
            user_util_percent = 0.0

        # 2. Recipe coverage (what % of the RECIPE I have)
        recipe_coverage_percent = (matched / total_ings) * 100.0 if total_ings > 0 else 0

        # 3. Time score
        if max_time is None:
            time_score = 100.0
        else:
            if total_time <= max_time:
                time_score = 100.0
            else:
                # linear penalty
                time_score = max(0, 100 - (total_time - max_time))

        # 4. Cost score
        # cap missing cost at $20 for scaling
        cost_score = max(0, 100 - (missing_cost / 20) * 100)

        # -----------------------------------------
        # Final score with weights
        # -----------------------------------------
        overall_score = (
            0.45 * user_util_percent +
            0.25 * recipe_coverage_percent +
            0.15 * time_score +
            0.15 * cost_score
        )

        results.append({
            "recipe_id": recipe_id,
            "title": title,
            "url": url,
            "total_time": total_time,
            "missing": missing_ings,
            "missing_cost": round(missing_cost, 2),
            "your_ing_used": round(user_util_percent, 2),
            "recipe_cover": round(recipe_coverage_percent, 2),
            "overall_score": round(overall_score, 2),
            "missing_names": [ing_names[i] for i in range(total_ings) if not fuzzy_contains(ing_names[i], user_ingredients)]
        })

    conn.close()

    # Sort highest score → lowest
    results.sort(key=lambda x: x["overall_score"], reverse=True)
    return results


# ---------------------------------------------------------
# Console front-end (simple CLI)
# ---------------------------------------------------------
def main():
    print("Enter ingredients you HAVE (comma-separated):")
    have = input("> ")

    print("\nOptional: Enter allergies to AVOID (comma-separated) or Enter to skip:")
    allergies = input("> ")

    print("\nOptional: Enter MAX total time in minutes or Enter to skip:")
    max_time = input("> ")

    print("\nFinding matching recipes...\n")

    results = recommend(have, allergies, max_time)

    for r in results[:20]:  # show top 20
        print("=" * 80)
        print(f"{r['title']}")
        print(f"ID: {r['recipe_id']} | Score: {r['overall_score']}% |  Ingredients YOU used: {r['your_ing_used']}% | Recipe Coverage: {r['recipe_cover']}% ")
        print(f"  Total time: {r['total_time']} min")
        print(f"  Missing ingredients: {r['missing']} item(s)")
        print(f"  Missing cost: ${r['missing_cost']}")
        print("Missing items:")
        for item in r["missing_names"]:
            print("   -", item)
        print()

    print("\nEnter the ID of a recipe to view full details, or press Enter to exit:")

    while True:
        choice = input("> ").strip()

        # Exit condition
        if choice == "":
            print("Exiting...")
            return

        if not choice.isdigit():
            print("❌ Please enter a valid numeric ID or press Enter to exit.")
            continue

        recipe_id = int(choice)

        # --- Fetch recipe details ---
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute("""
            SELECT title, url, instructions, total_time
            FROM recipes
            WHERE id = ?
        """, (recipe_id,))
        recipe_row = cur.fetchone()

        if not recipe_row:
            print("❌ No recipe found with that ID.")
            conn.close()
            continue  # go back to asking again

        title, url, instructions, total_time = recipe_row

        # --- Fetch ingredients ---
        cur.execute("""
            SELECT amount, unit, name, cost
            FROM ingredients
            WHERE recipe_id = ?
        """, (recipe_id,))
        ingredients = cur.fetchall()
        conn.close()

        # --- Display recipe ---
        print("\n" + "="*60)
        print(f"📌 RECIPE: {title}")
        print(f"⏱  Total time: {total_time} min")
        print(f"🔗 URL: {url}\n")

        print("🥕 INGREDIENTS:")
        for amt, unit, name, cost in ingredients:
            unit_str = f" {unit}" if unit else ""
            cost_str = f"  (${cost})" if cost else ""
            print(f" - {amt}{unit_str} {name}{cost_str}")

        print("\n📖 INSTRUCTIONS:")
        steps = instructions.split("\n")
        for i, step in enumerate(steps, 1):
            print(f" {i}. {step}")

        print("="*60)
        print("\nEnter another recipe ID to view details, or press Enter to exit:")

    
if __name__ == "__main__":
    main()
