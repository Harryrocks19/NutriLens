"""Ground-truth dataset structure for real-world nutrition validation.

Each test case represents a manually verified Indian packaged-food label.
Reference values must be entered from actual product packaging - NOT from OCR output.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DATASET_DIR = Path(__file__).resolve().parent.parent / "datasets"
FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"

ALLOWED_CATEGORIES = [
    "biscuits", "chips", "instant_noodles", "breakfast_cereals",
    "packaged_drinks", "packaged_snacks", "dairy_products",
    "protein_products", "ready_to_eat", "other",
]
ALLOWED_BASES = ["per_100g", "per_100ml", "per_serving"]
NUTRITION_FIELDS = [
    "energy_kcal", "total_fat_g", "saturated_fat_g", "trans_fat_g",
    "total_carbs_g", "sugar_g", "added_sugar_g", "dietary_fibre_g",
    "protein_g", "sodium_mg",
]


@dataclass
class NutritionReference:
    """Manually verified nutrition reference values from product packaging."""

    energy_kcal: float | None = None
    total_fat_g: float | None = None
    saturated_fat_g: float | None = None
    trans_fat_g: float | None = None
    total_carbs_g: float | None = None
    sugar_g: float | None = None
    added_sugar_g: float | None = None
    dietary_fibre_g: float | None = None
    protein_g: float | None = None
    sodium_mg: float | None = None

    def to_dict(self) -> dict[str, float | None]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NutritionReference:
        return cls(**{k: data.get(k) for k in NUTRITION_FIELDS if k in data})


@dataclass
class TestCase:
    """A single validation test case for a packaged-food label."""

    product_id: str
    category: str
    product_name: str
    brand: str | None = None
    barcode: str | None = None
    image_path: str | None = None
    ocr_text: str | None = None
    serving_size: str | None = None
    serving_unit: str | None = None
    measurement_basis: str | None = None
    reference: NutritionReference = field(default_factory=NutritionReference)
    extraction_result: dict[str, Any] | None = None
    validation_status: str = "pending"
    notes: str | None = None
    image_is_real: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "product_id": self.product_id,
            "category": self.category,
            "product_name": self.product_name,
            "brand": self.brand,
            "barcode": self.barcode,
            "image_path": self.image_path,
            "ocr_text": self.ocr_text,
            "serving_size": self.serving_size,
            "serving_unit": self.serving_unit,
            "measurement_basis": self.measurement_basis,
            "reference": self.reference.to_dict(),
            "extraction_result": self.extraction_result,
            "validation_status": self.validation_status,
            "notes": self.notes,
            "image_is_real": self.image_is_real,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TestCase:
        ref = NutritionReference.from_dict(data.get("reference", {}))
        return cls(
            product_id=data["product_id"],
            category=data["category"],
            product_name=data["product_name"],
            brand=data.get("brand"),
            barcode=data.get("barcode"),
            image_path=data.get("image_path"),
            ocr_text=data.get("ocr_text"),
            serving_size=data.get("serving_size"),
            serving_unit=data.get("serving_unit"),
            measurement_basis=data.get("measurement_basis"),
            reference=ref,
            extraction_result=data.get("extraction_result"),
            validation_status=data.get("validation_status", "pending"),
            notes=data.get("notes"),
            image_is_real=data.get("image_is_real", False),
        )


class ValidationDataset:
    """Collection of validation test cases with load/save support."""

    def __init__(self, name: str = "default"):
        self.name = name
        self.cases: list[TestCase] = []

    def add_case(self, case: TestCase) -> None:
        self.cases.append(case)

    def get_case(self, product_id: str) -> TestCase | None:
        for case in self.cases:
            if case.product_id == product_id:
                return case
        return None

    def save_csv(self, path: str | Path) -> None:
        """Save dataset to CSV for manual editing in spreadsheet tools."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "product_id", "category", "product_name", "brand", "barcode",
                    "image_path", "ocr_text", "serving_size", "serving_unit",
                    "measurement_basis",
                    "energy_kcal", "total_fat_g", "saturated_fat_g", "trans_fat_g",
                    "total_carbs_g", "sugar_g", "added_sugar_g", "dietary_fibre_g",
                    "protein_g", "sodium_mg",
                    "validation_status", "notes", "image_is_real",
                ],
            )
            writer.writeheader()
            for case in self.cases:
                row = {
                    "product_id": case.product_id,
                    "category": case.category,
                    "product_name": case.product_name,
                    "brand": case.brand or "",
                    "barcode": case.barcode or "",
                    "image_path": case.image_path or "",
                    "ocr_text": case.ocr_text or "",
                    "serving_size": case.serving_size or "",
                    "serving_unit": case.serving_unit or "",
                    "measurement_basis": case.measurement_basis or "",
                    "validation_status": case.validation_status,
                    "notes": case.notes or "",
                    "image_is_real": case.image_is_real,
                }
                ref = case.reference.to_dict()
                for field_name in NUTRITION_FIELDS:
                    val = ref.get(field_name)
                    row[field_name] = val if val is not None else ""
                writer.writerow(row)

    def load_csv(self, path: str | Path) -> None:
        """Load dataset from CSV."""
        path = Path(path)
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ref = NutritionReference(
                    energy_kcal=self._parse_optional_float(row.get("energy_kcal")),
                    total_fat_g=self._parse_optional_float(row.get("total_fat_g")),
                    saturated_fat_g=self._parse_optional_float(row.get("saturated_fat_g")),
                    trans_fat_g=self._parse_optional_float(row.get("trans_fat_g")),
                    total_carbs_g=self._parse_optional_float(row.get("total_carbs_g")),
                    sugar_g=self._parse_optional_float(row.get("sugar_g")),
                    added_sugar_g=self._parse_optional_float(row.get("added_sugar_g")),
                    dietary_fibre_g=self._parse_optional_float(row.get("dietary_fibre_g")),
                    protein_g=self._parse_optional_float(row.get("protein_g")),
                    sodium_mg=self._parse_optional_float(row.get("sodium_mg")),
                )
                case = TestCase(
                    product_id=row["product_id"],
                    category=row["category"],
                    product_name=row["product_name"],
                    brand=row.get("brand") or None,
                    barcode=row.get("barcode") or None,
                    image_path=row.get("image_path") or None,
                    ocr_text=row.get("ocr_text") or None,
                    serving_size=row.get("serving_size") or None,
                    serving_unit=row.get("serving_unit") or None,
                    measurement_basis=row.get("measurement_basis") or None,
                    reference=ref,
                    validation_status=row.get("validation_status", "pending"),
                    notes=row.get("notes") or None,
                    image_is_real=row.get("image_is_real", "").lower() == "true",
                )
                self.add_case(case)

    def save_json(self, path: str | Path) -> None:
        """Save dataset to JSON."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"name": self.name, "cases": [c.to_dict() for c in self.cases]}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load_json(self, path: str | Path) -> None:
        """Load dataset from JSON."""
        path = Path(path)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.name = data.get("name", self.name)
        self.cases = [TestCase.from_dict(c) for c in data.get("cases", [])]

    @staticmethod
    def _parse_optional_float(val: str | None) -> float | None:
        if not val or not val.strip():
            return None
        try:
            return float(val.strip())
        except (ValueError, TypeError):
            return None

    def real_image_count(self) -> int:
        return sum(1 for c in self.cases if c.image_is_real)

    def synthetic_count(self) -> int:
        return sum(1 for c in self.cases if not c.image_is_real)

    def summary(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "total_cases": len(self.cases),
            "real_images": self.real_image_count(),
            "synthetic_fixtures": self.synthetic_count(),
            "categories": sorted({c.category for c in self.cases}),
            "statuses": {
                s: sum(1 for c in self.cases if c.validation_status == s)
                for s in ("pending", "passed", "failed", "needs_review")
            },
        }


def create_example_dataset() -> ValidationDataset:
    """Create an example dataset with SYNTHETIC entries only.

    These are NOT real products. They are templates showing the expected format.
    Replace with real manually-verified products for actual validation.
    """
    ds = ValidationDataset(name="example_indian_packaged_foods")

    ds.add_case(
        TestCase(
            product_id="EX-001",
            category="biscuits",
            product_name="Example Glucose Biscuit",
            brand="ExampleBrand",
            barcode="8901000000001",
            image_path=None,
            ocr_text=(
                "Nutrition Information per 100g:\n"
                "Energy 350 kcal\n"
                "Total Fat 12 g\n"
                "Saturated Fat 5 g\n"
                "Trans Fat 0 g\n"
                "Carbohydrate 65 g\n"
                "Sugar 22 g\n"
                "Dietary Fibre 3 g\n"
                "Protein 8 g\n"
                "Sodium 450 mg"
            ),
            serving_size=None,
            serving_unit=None,
            measurement_basis="per_100g",
            reference=NutritionReference(
                energy_kcal=350.0,
                total_fat_g=12.0,
                saturated_fat_g=5.0,
                trans_fat_g=0.0,
                total_carbs_g=65.0,
                sugar_g=22.0,
                dietary_fibre_g=3.0,
                protein_g=8.0,
                sodium_mg=450.0,
            ),
            image_is_real=False,
            notes="SYNTHETIC EXAMPLE - Replace with real product data",
        )
    )

    ds.add_case(
        TestCase(
            product_id="EX-002",
            category="instant_noodles",
            product_name="Example Instant Noodles",
            brand="ExampleBrand",
            barcode="8901000000002",
            image_path=None,
            ocr_text=(
                "Nutrition Facts per 100g:\n"
                "Energy 460 kcal\n"
                "Total Fat 16 g\n"
                "Saturated Fat 7 g\n"
                "Trans Fat 0 g\n"
                "Carbohydrate 68 g\n"
                "Sugar 3 g\n"
                "Protein 9 g\n"
                "Sodium 1200 mg"
            ),
            serving_size=None,
            serving_unit=None,
            measurement_basis="per_100g",
            reference=NutritionReference(
                energy_kcal=460.0,
                total_fat_g=16.0,
                saturated_fat_g=7.0,
                trans_fat_g=0.0,
                total_carbs_g=68.0,
                sugar_g=3.0,
                protein_g=9.0,
                sodium_mg=1200.0,
            ),
            image_is_real=False,
            notes="SYNTHETIC EXAMPLE - Replace with real product data",
        )
    )

    return ds