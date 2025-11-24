CREATE TABLE recipes (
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

CREATE TABLE ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id INTEGER,
    amount TEXT,
    unit TEXT,
    name TEXT,
    cost REAL,
    FOREIGN KEY (recipe_id) REFERENCES recipes(id)
);
