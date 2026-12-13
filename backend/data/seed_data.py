"""
seed_data.py — NutriLens initial dataset seed.

Run from backend/ directory:
    python data/seed_data.py

Seeds:
  - 6 product categories (Indian packaged food focus)
  - 30 common ingredients with INS codes and explanations
  - 6 sample products across categories with nutrition, ingredients, and sources
  - 1 methodology version (v1.0)

Safe to run multiple times — uses get-or-create pattern.
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.core.config import settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine(settings.database_url)
Session = sessionmaker(bind=engine)


def get_or_create(db, model, defaults=None, **kwargs):
    instance = db.query(model).filter_by(**kwargs).first()
    if instance:
        return instance, False
    params = {**kwargs, **(defaults or {})}
    instance = model(**params)
    db.add(instance)
    db.flush()
    return instance, True


def seed():
    from app.models.product import ProductCategory, Product, ProductSource
    from app.models.ingredient import Ingredient, IngredientAlias, ProductIngredient
    from app.models.nutrition import NutritionFacts
    from app.models.analysis import MethodologyVersion

    db = Session()
    try:
        print("Seeding product categories...")
        categories = [
            {"name": "Biscuits & Cookies",   "slug": "biscuits-cookies"},
            {"name": "Snacks & Namkeen",      "slug": "snacks-namkeen"},
            {"name": "Instant Noodles",       "slug": "instant-noodles"},
            {"name": "Packaged Beverages",    "slug": "packaged-beverages"},
            {"name": "Breakfast Cereals",     "slug": "breakfast-cereals"},
            {"name": "Chocolates & Confectionery", "slug": "chocolates-confectionery"},
        ]
        cat_map = {}
        for c in categories:
            obj, created = get_or_create(db, ProductCategory, name=c["name"], slug=c["slug"])
            cat_map[c["slug"]] = obj
            if created:
                print(f"  + Category: {c['name']}")

        print("Seeding ingredients...")
        ingredients_data = [
            # (canonical_name, type, function, ins_code, explanation)
            ("Sugar", "natural", "sweetener", None,
             "Refined sucrose used as a sweetener. High intake linked to dental caries and metabolic issues."),
            ("Wheat Flour", "natural", "base", None,
             "Ground wheat grain. Primary carbohydrate source in baked goods."),
            ("Palm Oil", "natural", "fat", None,
             "Vegetable oil from oil palm fruit. High in saturated fat. Widely used in Indian snacks."),
            ("Salt", "natural", "preservative/flavour", None,
             "Sodium chloride. Enhances flavour. Excess sodium linked to hypertension."),
            ("Edible Vegetable Oil", "natural", "fat", None,
             "Generic term for refined plant-based oils used in cooking and processing."),
            ("Maida", "natural", "base", None,
             "Refined wheat flour with bran and germ removed. Low in fibre compared to whole wheat."),
            ("Glucose", "natural", "sweetener", None,
             "Simple sugar (monosaccharide). Rapidly absorbed; raises blood glucose quickly."),
            ("Milk Solids", "natural", "flavour/texture", None,
             "Dried dairy components. Adds flavour, protein and fat to baked goods."),
            ("Raising Agent (INS 500ii)", "additive", "leavening", "500ii",
             "Sodium bicarbonate. Releases CO2 to leaven baked goods. Generally recognised as safe."),
            ("Emulsifier (INS 322)", "additive", "emulsifier", "322",
             "Lecithin (usually soy-derived). Helps mix oil and water. Generally recognised as safe."),
            ("Emulsifier (INS 471)", "additive", "emulsifier", "471",
             "Mono- and diglycerides of fatty acids. Improves texture and shelf life. Generally recognised as safe."),
            ("Acidity Regulator (INS 330)", "additive", "acidity regulator", "330",
             "Citric acid. Controls pH and acts as a preservative. Naturally found in citrus fruits."),
            ("Preservative (INS 211)", "additive", "preservative", "211",
             "Sodium benzoate. Inhibits microbial growth. Some studies suggest sensitivity in certain individuals."),
            ("Artificial Flavour", "additive", "flavour", None,
             "Synthetic flavouring compounds. Specific identity not always disclosed on label."),
            ("Colour (INS 110)", "additive", "colour", "110",
             "Sunset Yellow FCF. Synthetic azo dye. Some studies link high doses to hyperactivity in children."),
            ("Colour (INS 102)", "additive", "colour", "102",
             "Tartrazine. Synthetic azo dye. May cause reactions in aspirin-sensitive individuals."),
            ("Iodised Salt", "natural", "mineral/flavour", None,
             "Salt fortified with iodine. Helps prevent iodine deficiency disorders."),
            ("Whole Wheat Flour", "natural", "base", None,
             "Flour retaining bran and germ. Higher fibre and nutrient content than refined flour."),
            ("Cocoa Solids", "natural", "flavour", None,
             "Processed cacao. Contains flavonoids and caffeine. Contributes to chocolate flavour."),
            ("Hydrogenated Vegetable Fat", "natural", "fat", None,
             "Partially or fully hydrogenated plant oil. May contain trans fats depending on process."),
            ("Potassium Sorbate (INS 202)", "additive", "preservative", "202",
             "Preservative that inhibits mould and yeast. Commonly used in beverages and packaged foods."),
            ("Monosodium Glutamate (INS 621)", "additive", "flavour enhancer", "621",
             "Flavour enhancer (MSG). Umami taste. Safe for most people in normal amounts."),
            ("Refined Wheat Flour", "natural", "base", None,
             "Wheat flour milled to remove bran and germ. Common base in Indian packaged foods."),
            ("Palmolein", "natural", "fat", None,
             "Liquid fraction of palm oil. Used in frying and snacks."),
            ("Milk Powder", "natural", "dairy", None,
             "Dried milk solids. Adds protein and creaminess."),
            ("Cocoa Powder", "natural", "flavour", None,
             "Unsweetened cocoa. Provides chocolate flavour and antioxidants."),
            ("Carrageenan (INS 407)", "additive", "thickener", "407",
             "Seaweed-derived thickener and stabiliser. Used in dairy and plant-based products."),
            ("Guar Gum (INS 412)", "additive", "thickener", "412",
             "Guar bean-derived thickener. Improves texture in sauces and ice creams."),
        ]
        ing_map = {}
        for row in ingredients_data:
            name, itype, func, ins, expl = row
            obj, created = get_or_create(
                db, Ingredient,
                defaults={"type": itype, "function": func, "ins_code": ins, "explanation": expl},
                canonical_name=name,
            )
            ing_map[name] = obj
            if created:
                print(f"  + Ingredient: {name}")
                # Add alias for INS code if present
                if ins:
                    db.add(IngredientAlias(ingredient_id=obj.id, alias=f"INS {ins}", language="en", source="fssai"))

        print("Seeding sample products...")
        products_data = [
            {
                "barcode": "8901234567890",
                "name": "Glucose Biscuits (Sample)",
                "brand": "Sample Brand",
                "category": "biscuits-cookies",
                "nutrition": {
                    "serving_value": 100.0, "serving_unit": "g",
                    "energy_kcal": 450.0, "total_fat_g": 12.0,
                    "saturated_fat_g": 5.5, "trans_fat_g": 0.0,
                    "total_carbs_g": 74.0, "sugar_g": 22.0,
                    "dietary_fibre_g": 1.5, "protein_g": 7.0,
                    "sodium_mg": 380.0, "source": "manual",
                },
                "ingredients": [
                    ("Wheat Flour", 1), ("Sugar", 2), ("Edible Vegetable Oil", 3),
                    ("Glucose", 4), ("Milk Solids", 5), ("Iodised Salt", 6),
                    ("Raising Agent (INS 500ii)", 7), ("Emulsifier (INS 322)", 8),
                ],
                "sources": [
                    ("manufacturer_label", "Sample Brand packaging", "2026-01-15", "2026-01-16"),
                ],
            },
            {
                "barcode": "8901030101012",
                "name": "Masala Noodles",
                "brand": "QuickCook",
                "category": "instant-noodles",
                "nutrition": {
                    "serving_value": 80.0, "serving_unit": "g",
                    "energy_kcal": 380.0, "total_fat_g": 14.0,
                    "saturated_fat_g": 6.0, "trans_fat_g": 0.5,
                    "total_carbs_g": 52.0, "sugar_g": 3.0,
                    "dietary_fibre_g": 2.0, "protein_g": 8.0,
                    "sodium_mg": 950.0, "source": "manual",
                },
                "ingredients": [
                    ("Refined Wheat Flour", 1), ("Palm Oil", 2), ("Salt", 3),
                    ("Monosodium Glutamate (INS 621)", 4), ("Iodised Salt", 5),
                    ("Artificial Flavour", 6), ("Colour (INS 110)", 7),
                ],
                "sources": [
                    ("manufacturer_label", "QuickCook Masala Noodles pack", "2026-02-10", "2026-02-12"),
                ],
            },
            {
                "barcode": "8901234000123",
                "name": "Choco Chips Cookies",
                "brand": "SweetBite",
                "category": "biscuits-cookies",
                "nutrition": {
                    "serving_value": 100.0, "serving_unit": "g",
                    "energy_kcal": 495.0, "total_fat_g": 24.0,
                    "saturated_fat_g": 12.0, "trans_fat_g": 0.0,
                    "total_carbs_g": 64.0, "sugar_g": 38.0,
                    "dietary_fibre_g": 3.0, "protein_g": 6.0,
                    "sodium_mg": 240.0, "source": "manual",
                },
                "ingredients": [
                    ("Wheat Flour", 1), ("Sugar", 2), ("Palm Oil", 3),
                    ("Cocoa Powder", 4), ("Milk Powder", 5), ("Salt", 6),
                    ("Emulsifier (INS 322)", 7), ("Raising Agent (INS 500ii)", 8),
                ],
                "sources": [
                    ("manufacturer_label", "SweetBite Choco Chips Cookies pack", "2026-02-20", "2026-02-22"),
                ],
            },
            {
                "barcode": "8901045000998",
                "name": "Mango Fruit Drink",
                "brand": "FreshSip",
                "category": "packaged-beverages",
                "nutrition": {
                    "serving_value": 200.0, "serving_unit": "ml",
                    "energy_kcal": 85.0, "total_fat_g": 0.2,
                    "saturated_fat_g": 0.0, "trans_fat_g": 0.0,
                    "total_carbs_g": 21.0, "sugar_g": 20.0,
                    "dietary_fibre_g": 0.5, "protein_g": 0.2,
                    "sodium_mg": 15.0, "source": "manual",
                },
                "ingredients": [
                    ("Water", 1), ("Sugar", 2), ("Mango Pulp", 3),
                    ("Acidity Regulator (INS 330)", 4), ("Preservative (INS 211)", 5),
                    ("Artificial Flavour", 6), ("Colour (INS 110)", 7),
                ],
                "sources": [
                    ("manufacturer_label", "FreshSip Mango Fruit Drink bottle", "2026-03-01", "2026-03-03"),
                ],
            },
            {
                "barcode": "8901234567999",
                "name": "Corn Flakes Breakfast Cereal",
                "brand": "CrispMorning",
                "category": "breakfast-cereals",
                "nutrition": {
                    "serving_value": 30.0, "serving_unit": "g",
                    "energy_kcal": 115.0, "total_fat_g": 0.5,
                    "saturated_fat_g": 0.1, "trans_fat_g": 0.0,
                    "total_carbs_g": 26.0, "sugar_g": 4.0,
                    "dietary_fibre_g": 1.0, "protein_g": 2.5,
                    "sodium_mg": 210.0, "source": "manual",
                },
                "ingredients": [
                    ("Maize", 1), ("Sugar", 2), ("Salt", 3),
                    ("Malt Extract", 4), ("Antioxidant (INS 300)", 5),
                ],
                "sources": [
                    ("manufacturer_label", "CrispMorning Corn Flakes box", "2026-03-15", "2026-03-17"),
                ],
            },
            {
                "barcode": "8901000999887",
                "name": "Milk Chocolate Bar",
                "brand": "CocoaRich",
                "category": "chocolates-confectionery",
                "nutrition": {
                    "serving_value": 40.0, "serving_unit": "g",
                    "energy_kcal": 215.0, "total_fat_g": 13.0,
                    "saturated_fat_g": 8.0, "trans_fat_g": 0.0,
                    "total_carbs_g": 23.0, "sugar_g": 21.0,
                    "dietary_fibre_g": 1.5, "protein_g": 3.5,
                    "sodium_mg": 25.0, "source": "manual",
                },
                "ingredients": [
                    ("Sugar", 1), ("Cocoa Solids", 2), ("Milk Solids", 3),
                    ("Palm Oil", 4), ("Emulsifier (INS 322)", 5), ("Artificial Flavour", 6),
                ],
                "sources": [
                    ("manufacturer_label", "CocoaRich Milk Chocolate Bar wrapper", "2026-04-01", "2026-04-02"),
                ],
            },
        ]
        for pdata in products_data:
            cat = cat_map[pdata["category"]]
            product, created = get_or_create(
                db, Product,
                defaults={
                    "brand": pdata["brand"],
                    "category_id": cat.id,
                    "market": "IN",
                    "status": "active",
                },
                barcode=pdata["barcode"],
                name=pdata["name"],
            )
            if created:
                print(f"  + Product: {pdata['name']} ({pdata['barcode']})")

                # Nutrition facts
                n = pdata["nutrition"]
                db.add(NutritionFacts(
                    product_id=product.id,
                    serving_value=n["serving_value"],
                    serving_unit=n["serving_unit"],
                    energy_kcal=n["energy_kcal"],
                    total_fat_g=n["total_fat_g"],
                    saturated_fat_g=n["saturated_fat_g"],
                    trans_fat_g=n["trans_fat_g"],
                    total_carbs_g=n["total_carbs_g"],
                    sugar_g=n["sugar_g"],
                    dietary_fibre_g=n["dietary_fibre_g"],
                    protein_g=n["protein_g"],
                    sodium_mg=n["sodium_mg"],
                    source=n["source"],
                ))

                # Product ingredients
                for ing_name, pos in pdata["ingredients"]:
                    if ing_name in ing_map:
                        db.add(ProductIngredient(
                            product_id=product.id,
                            ingredient_id=ing_map[ing_name].id,
                            raw_text=ing_name,
                            position=pos,
                            confidence=1.0,
                        ))

                # Product sources
                for src_type, src_ref, captured, verified in pdata["sources"]:
                    db.add(ProductSource(
                        product_id=product.id,
                        source_type=src_type,
                        source_ref=src_ref,
                        captured_at=captured,
                        verified_at=verified,
                    ))

        print("Seeding methodology version...")
        mv, created = get_or_create(
            db, MethodologyVersion,
            defaults={
                "name": "NutriLens Scoring v1",
                "formula_config": json.dumps({
                    "ingredient_weight": 0.35,
                    "nutrition_weight": 0.40,
                    "suitability_weight": 0.25,
                    "action_labels": {
                        "good": "Better Choice",
                        "moderate": "Occasional Choice",
                        "poor": "Not a Good Match",
                    }
                }),
                "effective_from": "2026-01-01",
                "status": "active",
            },
            version="1.0.0",
        )
        if created:
            print("  + MethodologyVersion: 1.0.0")

        db.commit()
        print("\nSeed complete.")

    except Exception as e:
        db.rollback()
        print(f"Seed failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
