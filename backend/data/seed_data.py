"""
seed_data.py — NutriLens initial dataset seed.

Run from backend/ directory:
    python data/seed_data.py

Seeds:
  - 6 product categories (Indian packaged food focus)
  - 20 common ingredients with INS codes and explanations
  - 1 sample product (Parle-G style biscuit) with nutrition and ingredients
  - 1 methodology version (v1.0)

Safe to run multiple times — uses get-or-create pattern.
"""
import os
import sys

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
    from app.models.product import ProductCategory, Product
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

        print("Seeding sample product...")
        biscuit_cat = cat_map["biscuits-cookies"]
        product, created = get_or_create(
            db, Product,
            defaults={
                "brand": "Sample Brand",
                "category_id": biscuit_cat.id,
                "market": "IN",
                "status": "active",
            },
            barcode="8901234567890",
            name="Glucose Biscuits (Sample)",
        )
        if created:
            print("  + Product: Glucose Biscuits (Sample)")

            # Nutrition facts (per 100g)
            db.add(NutritionFacts(
                product_id=product.id,
                serving_value=100.0,
                serving_unit="g",
                energy_kcal=450.0,
                total_fat_g=12.0,
                saturated_fat_g=5.5,
                trans_fat_g=0.0,
                total_carbs_g=74.0,
                sugar_g=22.0,
                dietary_fibre_g=1.5,
                protein_g=7.0,
                sodium_mg=380.0,
                source="manual",
            ))

            # Product ingredients (in label order)
            label_ingredients = [
                ("Wheat Flour", 1), ("Sugar", 2), ("Edible Vegetable Oil", 3),
                ("Glucose", 4), ("Milk Solids", 5), ("Iodised Salt", 6),
                ("Raising Agent (INS 500ii)", 7), ("Emulsifier (INS 322)", 8),
            ]
            for ing_name, pos in label_ingredients:
                if ing_name in ing_map:
                    db.add(ProductIngredient(
                        product_id=product.id,
                        ingredient_id=ing_map[ing_name].id,
                        raw_text=ing_name,
                        position=pos,
                        confidence=1.0,
                    ))

        print("Seeding methodology version...")
        import json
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
