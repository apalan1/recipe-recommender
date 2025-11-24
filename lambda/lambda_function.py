import json
import boto3
import os
import sqlite3
import re

# -----------------------------
# S3 + SQLite config
# -----------------------------
DB_FILE = "/tmp/recipes.db"
S3_BUCKET = "recipe-recommender-storage"
S3_KEY = "recipes.db"

s3 = boto3.client("s3")

# -----------------------------
# Normalization / fuzzy matching
# -----------------------------
def normalize(text: str) -> str:
    if text is None:
        return ""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return text.strip()


def fuzzy_contains(recipe_ing: str, user_ing_list):
    recipe_norm = normalize(recipe_ing)
    return any(word in recipe_norm for word in user_ing_list if word)


def normalize_list_field(raw):
    """
    Accepts:
        - ["chicken","rice"]
        - "chicken, rice"
    Returns:
        list of normalized tokens
    """
    if raw is None:
        return []

    result = []

    # Handle array input
    if isinstance(raw, list):
        for item in raw:
            if not item:
                continue
            for part in str(item).split(","):
                part = part.strip()
                if part:
                    result.append(normalize(part))
    else:
        # Handle string input
        for part in str(raw).split(","):
            part = part.strip()
            if part:
                result.append(normalize(part))

    return result


def parse_max_time(raw):
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except:
        return None


# -----------------------------
# Load DB from S3 → /tmp
# -----------------------------
def load_database():
    try:
        if not os.path.exists(DB_FILE):
            print(f"Downloading DB: {S3_BUCKET}/{S3_KEY}")
            s3.download_file(S3_BUCKET, S3_KEY, DB_FILE)
            print("DB downloaded.")
        return sqlite3.connect(DB_FILE)
    except Exception as e:
        print("S3/DB ERROR:", str(e))
        raise


# -----------------------------
# Recommendation logic
# -----------------------------
def find_recommendations(conn, ingredients_raw, allergies_raw, max_time_raw):
    cur = conn.cursor()

    user_ingredients = normalize_list_field(ingredients_raw)
    allergies = normalize_list_field(allergies_raw)
    max_time = parse_max_time(max_time_raw)

    # Pull recipes
    cur.execute("""
        SELECT id, url, title, total_time
        FROM recipes;
    """)
    recipes = cur.fetchall()

    results = []

    for recipe_id, url, title, total_time in recipes:

        # Get ingredients for recipe
        cur.execute("""
            SELECT name, cost
            FROM ingredients
            WHERE recipe_id = ?
        """, (recipe_id,))
        rows = cur.fetchall()

        ing_names = [row[0] for row in rows]
        ing_costs = [row[1] if row[1] is not None else 0.0 for row in rows]

        total_ings = len(ing_names)
        if total_ings == 0:
            continue

        # -------------------------
        # Allergy filter
        # -------------------------
        allergy_block = False
        for ing in ing_names:
            ing_norm = normalize(ing)
            for allergy in allergies:
                if allergy in ing_norm:
                    allergy_block = True
                    break
            if allergy_block:
                break
        if allergy_block:
            continue

        # -------------------------
        # Fuzzy ingredient match
        # -------------------------
        matched_list = [fuzzy_contains(ing_names[i], user_ingredients)
                        for i in range(total_ings)]
        matched = sum(1 for m in matched_list if m)
        missing_ings = total_ings - matched

        missing_cost = sum(
            ing_costs[i] for i in range(total_ings) if not matched_list[i]
        )

        # 1. User ingredient utilization
        if len(user_ingredients) > 0:
            user_util_percent = min(100.0, (matched / len(user_ingredients)) * 100.0)
        else:
            user_util_percent = 0.0

        # 2. Recipe coverage
        recipe_coverage_percent = (matched / total_ings) * 100.0

        # 3. Time score
        if max_time is None or total_time is None:
            time_score = 100.0
        else:
            try:
                total_time_int = int(total_time)
            except:
                total_time_int = max_time

            if total_time_int <= max_time:
                time_score = 100.0
            else:
                time_score = max(0.0, 100.0 - (total_time_int - max_time))

        # 4. Cost score
        cost_score = max(0.0, 100.0 - (missing_cost / 20.0) * 100.0)

        # Weighted final score
        overall_score = (
            0.45 * user_util_percent
            + 0.25 * recipe_coverage_percent
            + 0.15 * time_score
            + 0.15 * cost_score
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
            "missing_names": [
                ing_names[i] for i in range(total_ings) if not matched_list[i]
            ]
        })

    # Sort by score, descending
    results.sort(key=lambda x: x["overall_score"], reverse=True)

    # ONLY RETURN TOP 20
    return results[:20]


# -----------------------------
# Recipe details endpoint
# -----------------------------
def get_recipe_details(conn, recipe_id):
    cur = conn.cursor()

    cur.execute("""
        SELECT title, url, instructions, total_time,
               total_cost, prep_time, cook_time, added_time
        FROM recipes
        WHERE id = ?
    """, (recipe_id,))
    row = cur.fetchone()

    if not row:
        return None

    title, url, instructions, total_time, total_cost, prep_time, cook_time, added_time = row

    cur.execute("""
        SELECT amount, unit, name, cost
        FROM ingredients
        WHERE recipe_id = ?
        ORDER BY id
    """, (recipe_id,))
    ing_rows = cur.fetchall()

    ingredients = [{
        "amount": amount,
        "unit": unit,
        "name": name,
        "cost": cost
    } for amount, unit, name, cost in ing_rows]

    return {
        "recipe_id": recipe_id,
        "title": title,
        "url": url,
        "total_time": total_time,
        "total_cost": total_cost,
        "prep_time": prep_time,
        "cook_time": cook_time,
        "added_time": added_time,
        "instructions": instructions,
        "ingredients": ingredients
    }


# -----------------------------
# Safe JSON Parsing
# -----------------------------
def parse_event_body(event):
    raw = event.get("body")

    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except:
            return {"__error__": "invalid"}
    if isinstance(raw, dict):
        return raw

    return {"__error__": "missing"}


# -----------------------------
# API response helper
# -----------------------------
def respond(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body)
    }


# -----------------------------
# Main Lambda Handler
# -----------------------------
def lambda_handler(event, context):

    if event.get("httpMethod") != "POST":
        return respond(400, {"error": "POST only"})

    body = parse_event_body(event)
    if "__error__" in body:
        return respond(400, {"error": "Invalid JSON body"})

    action = body.get("action")
    if not action:
        return respond(400, {"error": "Missing action"})

    conn = load_database()

    try:
        # --- Recommend ---
        if action == "recommend":
            ingredients = body.get("ingredients")
            allergies = body.get("allergies")
            max_time = body.get("max_time")

            results = find_recommendations(conn, ingredients, allergies, max_time)
            return respond(200, {"recommendations": results})

        # --- Details ---
        if action == "details":
            recipe_id = body.get("recipe_id")
            if recipe_id is None:
                return respond(400, {"error": "Missing recipe_id"})

            try:
                recipe_id = int(recipe_id)
            except:
                return respond(400, {"error": "Invalid recipe_id"})

            details = get_recipe_details(conn, recipe_id)
            if not details:
                return respond(404, {"error": "Recipe not found"})

            return respond(200, details)

        # Unknown
        return respond(400, {"error": "Unknown action"})

    finally:
        conn.close()
