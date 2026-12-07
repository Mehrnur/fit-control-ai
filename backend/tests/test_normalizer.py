from fitfood.food_normalizer import detect_preparation_state, map_usda_category, normalize


def test_transliteration_unifies_scripts():
    assert normalize("помидор") == normalize("Pomidor") == "pomidor"
    assert normalize("Go‘sht") == normalize("go'sht") == normalize("гўшт") == "gosht"
    assert normalize("Лагман") == "lagman"
    assert normalize("Лаг‘мон") == normalize("Lag'mon")


def test_preparation_state_detection():
    assert detect_preparation_state("Rice, white, long-grain, regular, raw, enriched") == "raw"
    assert detect_preparation_state("Rice, white, long-grain, regular, enriched, cooked") == "cooked"
    assert detect_preparation_state("Potatoes, boiled, cooked in skin, flesh, without salt") == "boiled"
    assert detect_preparation_state("Potatoes, baked, flesh and skin, without salt") == "baked"
    assert detect_preparation_state("Egg, whole, cooked, fried") == "fried"
    assert detect_preparation_state("Egg, whole, cooked, hard-boiled") == "boiled"
    assert detect_preparation_state("Beef, top sirloin, steak, cooked, grilled") == "grilled"
    assert detect_preparation_state("Fish, salmon, Atlantic, raw, frozen") == "raw"


def test_category_refinement():
    assert map_usda_category("Dairy and Egg Products", "Egg, whole, raw, fresh") == "eggs"
    assert map_usda_category("Finfish and Shellfish Products", "Crustaceans, shrimp, raw") == "seafood"
    assert map_usda_category("Finfish and Shellfish Products", "Fish, carp, raw") == "fish"
    assert map_usda_category("Fruits and Fruit Juices", "Orange juice, raw") == "drinks"
    assert map_usda_category(None, "Something") == "international_foods"


def test_fndds_wweia_categories():
    from fitfood.food_normalizer import map_wweia_category
    assert map_wweia_category("Milk, whole", "Milk, whole") == "dairy"
    assert map_wweia_category("Pizza", "Pizza, cheese") == "fast_food"
    assert map_wweia_category("Fish", "Shrimp, fried") == "seafood"
    assert map_wweia_category("Meat mixed dishes", "Beef stew") == "international_foods"
    assert map_wweia_category("Yeast breads", "Bread, white") == "bread"
