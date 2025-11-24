import sqlite3
import json
import os

DB_PATH = "data/recipes.db"
JSON_PATH = "data/recipes.json"

# =========================================================
# Create the database + tables
# =========================================================
def create_tables(cur):
    # recipes table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT UNIQUE,
            title TEXT,
            total_cost REAL,
            prep_time INTEGER,
            cook_time INTEGER,
            added_time INTEGER,
            total_time INTEGER,
            instructions TEXT
        );
    """)

    # ingredients table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ingredients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER,
            amount TEXT,
            unit TEXT,
            name TEXT,
            cost REAL,
            FOREIGN KEY (recipe_id) REFERENCES recipes(id)
        );
    """)


# =========================================================
# Insert JSON → SQLite
# =========================================================
def insert_json_data(cur):
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        recipes = json.load(f)

    for r in recipes:

        # Insert recipe
        cur.execute("""
            INSERT OR IGNORE INTO recipes
            (url, title, total_cost, prep_time, cook_time, added_time, total_time, instructions)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            r["url"],
            r["title"],
            r["total_cost"],
            r["prep_time"],
            r["cook_time"],
            r["added_time"],
            r["total_time"],
            "\n".join(r["instructions"])   # convert list → multiline text
        ))

        recipe_id = cur.lastrowid  # ID used to link ingredients

        # Insert ingredients
        for ing in r["ingredients"]:
            cost = ing["cost"] if ing["cost"] is not None else 0.0

            cur.execute("""
                INSERT INTO ingredients
                (recipe_id, amount, unit, name, cost)
                VALUES (?, ?, ?, ?, ?)
            """, (
                recipe_id,
                ing["amount"],
                ing["unit"],
                ing["name"],
                cost
            ))


# =========================================================
# MAIN ENTRY POINT
# =========================================================
def main():
    os.makedirs("data", exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    print("Creating tables...")
    create_tables(cur)

    print("Inserting data from JSON...")
    insert_json_data(cur)

    conn.commit()
    conn.close()

    print("\n🎉 Database setup complete!")
    print(f"📁 Saved to {DB_PATH}")


if __name__ == "__main__":
    main()
