from pydantic import BaseModel, Field


class ProductCategoryRead(BaseModel):
    id: str
    name: str
    slug: str
    model_config = {"from_attributes": True}


class NutritionRead(BaseModel):
    serving_value: float | None
    serving_unit: str | None
    energy_kcal: float | None
    total_fat_g: float | None
    saturated_fat_g: float | None
    trans_fat_g: float | None
    total_carbs_g: float | None
    sugar_g: float | None
    added_sugar_g: float | None
    dietary_fibre_g: float | None
    protein_g: float | None
    sodium_mg: float | None
    source: str | None
    model_config = {"from_attributes": True}


class IngredientRead(BaseModel):
    id: str
    canonical_name: str
    type: str | None
    function: str | None
    ins_code: str | None
    explanation: str | None
    model_config = {"from_attributes": True}


class ProductIngredientRead(BaseModel):
    ingredient: IngredientRead
    raw_text: str | None
    position: int | None
    confidence: float | None
    model_config = {"from_attributes": True}


class ProductRead(BaseModel):
    id: str
    barcode: str | None
    brand: str | None
    name: str
    market: str
    status: str
    category: ProductCategoryRead | None
    model_config = {"from_attributes": True}


class ProductCreate(BaseModel):
    barcode: str | None = None
    brand: str | None = None
    name: str = Field(min_length=1, max_length=300)
    category_id: str | None = None
    market: str = "IN"


class ProductUpdate(BaseModel):
    brand: str | None = None
    name: str | None = None
    category_id: str | None = None
    status: str | None = None


class ProductSourceRead(BaseModel):
    id: str
    source_type: str
    source_ref: str | None
    captured_at: str | None
    verified_at: str | None
    model_config = {"from_attributes": True}
