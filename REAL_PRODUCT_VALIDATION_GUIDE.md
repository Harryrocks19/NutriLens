# Real Product Validation Guide — NutriLens AI

Beginner-friendly guide for validating nutrition extraction on real Indian packaged-food label photographs using Windows 11 PowerShell.

**Status:** Validation framework ready. No real-world testing performed yet.

**Repository:** https://github.com/Harryrocks19/NutriLens.git  
**Branch:** master  
**Commit:** bd637b8

---

## 1. Supported Dataset Format

Each product is a "test case" containing product identification, photograph reference, manually verified nutrition values (from packaging, NOT OCR), serving size, and measurement basis.

### Supported Nutrition Fields (10 fields)

| Field | Unit | Example |
|-------|------|---------|
| energy_kcal | kcal | 350 |
| total_fat_g | g | 12 |
| saturated_fat_g | g | 5 |
| trans_fat_g | g | 0 |
| total_carbs_g | g | 65 |
| sugar_g | g | 22 |
| added_sugar_g | g | 5 |
| dietary_fibre_g | g | 3 |
| protein_g | g | 8 |
| sodium_mg | mg | 450 |

### Supported Categories

`biscuits`, `chips`, `instant_noodles`, `breakfast_cereals`, `packaged_drinks`, `packaged_snacks`, `dairy_products`, `protein_products`, `ready_to_eat`, `other`

### Supported Measurement Bases

`per_100g`, `per_100ml`, `per_serving`


**Important:** Leave a field blank (empty) if it is not listed on the label. Do not guess or estimate.

---

## 4. Exact Dataset Structure — JSON Format

Save as `C:/NutriLens/backend/tests/validation/datasets/my_products.json`:

```json
{
  "name": "my_real_products",
  "cases": [
    {
      "product_id": "RP-001",
      "category": "biscuits",
      "product_name": "Sample Glucose Biscuit",
      "brand": "SampleBrand",
      "barcode": "8901000000001",
      "image_path": "datasets/images/sample_biscuit_001.jpg",
      "ocr_text": null,
      "serving_size": "30",
      "serving_unit": "g",
      "measurement_basis": "per_100g",
      "reference": {
        "energy_kcal": 350.0,
        "total_fat_g": 12.0,
        "saturated_fat_g": 5.0,
### CSV Format (spreadsheet-friendly)

Save as `C:/NutriLens/backend/tests/validation/datasets/my_products.csv`:

| product_id | category | product_name | brand | barcode | image_path | serving_size | serving_unit | measurement_basis | energy_kcal | total_fat_g | saturated_fat_g | trans_fat_g | total_carbs_g | sugar_g | added_sugar_g | dietary_fibre_g | protein_g | sodium_mg | validation_status | notes | image_is_real |
|------------|----------|--------------|-------|---------|------------|--------------|--------------|-------------------|-------------|-------------|-----------------|-------------|---------------|---------|---------------|-----------------|-----------|-------------|-------------------|-------|---------------|
| RP-001 | biscuits | Sample Glucose Biscuit | SampleBrand | 8901000000001 | datasets/images/sample_biscuit_001.jpg | 30 | g | per_100g | 350.0 | 12.0 | 5.0 | 0.0 | 65.0 | 22.0 | 5.0 | 3.0 | 8.0 | 450.0 | pending | First real product test | TRUE |

**Important CSV rules:**
- Leave nutrition fields empty if not on the label (e.g., added sugar)
- Set `image_is_real` to `TRUE` for real photos, `FALSE` for synthetic
- Use periods as decimal separators (e.g., `350.0`, not `350,0`)

---
        "trans_fat_g": 0.0,
        "total_carbs_g": 65.0,
        "sugar_g": 22.0,
        "added_sugar_g": 5.0,
        "dietary_fibre_g": 3.0,
        "protein_g": 8.0,
        "sodium_mg": 450.0
      },
      "extraction_result": null,
      "validation_status": "pending",
      "notes": "First real product test",
      "image_is_real": true
    }
  ]
}
```
---
---

## 2. Directory Structure

All validation files live under:

```
C:/NutriLens/backend/tests/validation/
├── __init__.py

## 5. Entering Manually Verified Nutrition Values

Read values **directly from the product packaging**, not from OCR output.

### Per 100g / Per 100ml Basis

If the label says "Nutrition Information per 100g":
- `measurement_basis`: `per_100g` (or `per_100ml`)
- `serving_size`: empty or `100`
- `serving_unit`: `g` (or `ml`)
- All nutrition values are as printed for 100g

### Per Serving Basis

If the label says "Per serving (30g)":
- `measurement_basis`: `per_serving`
- `serving_size`: `30`
- `serving_unit`: `g`
- All nutrition values are as printed for one serving

### Missing Values

If a field is not on the label (e.g., "Added Sugars" not listed):
- Leave the value empty in JSON (`null`) or CSV (blank cell)
- The validator will treat it as "not expected" — if extraction finds it, that's flagged as incorrect

---

## 6. Exact Windows PowerShell Commands

Run all commands from `C:/NutriLens/backend/`.

### Step 1: Create your dataset file

Create `C:/NutriLens/backend/tests/validation/datasets/my_products.json` using any text editor (Notepad, VS Code, etc.) following the JSON format in Section 4.

### Step 2: Run validation on your dataset

```powershell
cd C:/NutriLens/backend
.venv\Scripts\python.exe -c "
from tests.validation.dataset import ValidationDataset
from tests.validation.validator import validate_dataset, save_report, print_summary

# Load your dataset
ds = ValidationDataset(name='my_real_products')
ds.load_json('tests/validation/datasets/my_products.json')

## 7. Reading the Validation Report

The generated `validation_report.json` contains:

### Aggregate Metrics

| Field | Meaning |
|-------|---------|
| `total_cases` | Number of products tested |
| `real_image_cases` | Number with real photographs |
| `synthetic_cases` | Number with synthetic text only |
| `total_fields_tested` | Total nutrition fields across all products |
| `total_correct` | Fields where extraction matched reference (within 5% tolerance) |
| `total_missing` | Reference values that extraction failed to find |
| `total_incorrect` | Extraction found a value but it was wrong |
| `total_both_missing` | Both reference and extraction are empty (correctly) |
| `overall_field_accuracy_pct` | Percentage of all fields correctly extracted |

### Per-Category Metrics

Shows accuracy broken down by product category (biscuits, chips, etc.).

### Per-Field Metrics

Shows accuracy for each nutrition field (energy, sugar, sodium, etc.) with average error percentage.

### Case Results (per product)

| Field | Meaning |
|-------|---------|
| `product_id` | Your product identifier |
| `validation_status` | `passed`, `failed`, or `needs_review` |
| `field_accuracy_pct` | Percentage of fields correct for this product |
| `overall_confidence` | System's confidence score (0.0 to 1.0) |
| `image_is_real` | `true` for real photos, `false` for synthetic |
| `notes` | Human-readable explanation of any issues |

### Per-Field Details (within each case)

| Field | Meaning |
|-------|---------|
| `expected` | Value from your manual reference |
| `extracted` | Value found by OCR + extraction |
| `status` | `correct`, `missing`, `incorrect`, `both_missing` |
| `error_pct` | Percentage difference from expected (only if both present) |
| `confidence` | Extraction confidence for this field |

---

## 8. Identifying Incorrect Extraction and Unit Conversion

### Incorrect Extraction

Look for fields with `status: "incorrect"` in the report:

```json
{
  "field_name": "sugar_g",
  "expected": 22.0,
  "extracted": 28.0,
  "match": false,
  "error_pct": 27.27,
  "status": "incorrect",
  "confidence": 0.9
}
```

This means OCR read "28 g" instead of "22 g" — likely an OCR reading error.

### Missing Extraction

Look for `status: "missing"`:


## Complete Example (Sample Data — NOT a Real Product)

This example uses clearly labelled sample data. **Do not treat this as a real product.**

### Image File

Save a sample label photo as:
```
C:/NutriLens/backend/tests/validation/datasets/images/sample_label_001.jpg
```

### Dataset Entry (JSON)

Save as `C:/NutriLens/backend/tests/validation/datasets/sample_validation.json`:

```json
{
  "name": "sample_validation",
  "cases": [
    {
      "product_id": "SAMPLE-001",
      "category": "biscuits",
      "product_name": "Sample Glucose Biscuit",
      "brand": "SampleBrand",
      "barcode": "8901000000001",
      "image_path": "datasets/images/sample_label_001.jpg",
      "ocr_text": null,
      "serving_size": null,
      "serving_unit": null,
      "measurement_basis": "per_100g",
      "reference": {
        "energy_kcal": 350.0,
        "total_fat_g": 12.0,
        "saturated_fat_g": 5.0,
        "trans_fat_g": 0.0,
        "total_carbs_g": 65.0,
        "sugar_g": 22.0,
        "added_sugar_g": 5.0,
        "dietary_fibre_g": 3.0,
        "protein_g": 8.0,
        "sodium_mg": 450.0
      },
      "extraction_result": null,
      "validation_status": "pending",
      "notes": "SAMPLE DATA - Not a real product",
      "image_is_real": true
    }
  ]
}
```

### Run Validation

```powershell
cd C:/NutriLens/backend
.venv\Scripts\python.exe -c "
from tests.validation.dataset import ValidationDataset
from tests.validation.validator import validate_dataset, save_report, print_summary

ds = ValidationDataset(name='sample_validation')
ds.load_json('tests/validation/datasets/sample_validation.json')

report = validate_dataset(ds)
print_summary(report)
save_report(report, 'tests/validation/reports/sample_report.json')
"
```

---

## Remaining Technical Limitations

| Limitation | Description |
|------------|-------------|
| No real images tested yet | The framework is ready but no actual product photographs have been validated |
| OCR quality depends on image | Blurry, low-contrast, or angled photos will produce poor extraction |
| Tesseract must be installed | `C:\Program Files\Tesseract-OCR\tesseract.exe` must exist |
| Single language only | English OCR only (`lang="eng"`). Hindi or regional language labels may not extract well |
| No batch image UI | All validation is via PowerShell command line, not a GUI |
| Confidence not calibrated | Confidence scores (0.0–1.0) are heuristic, not calibrated against a large labelled dataset |
| 5% tolerance fixed | Numerical tolerance is hardcoded at 5% — cannot be configured per-field |

---

## Summary Checklist

Before running real validation:

- [ ] Photograph product label (Nutrition Information panel clearly visible)
- [ ] Copy image to `backend/tests/validation/datasets/images/`
- [ ] Create dataset JSON/CSV with manually verified values from packaging
- [ ] Set `image_is_real: true` (or `TRUE` in CSV)
- [ ] Run PowerShell validation command
- [ ] Review `backend/tests/validation/reports/validation_report.json`
- [ ] Fix any extraction errors by improving image quality or adjusting dataset

---

**Do not invent real product information. Do not claim accuracy without actual image testing.**

```json
{
  "field_name": "added_sugar_g",
  "expected": 5.0,
  "extracted": null,
  "status": "missing"
}
```

This means the label lists "Added Sugars: 5 g" but OCR didn't capture it — could be blurry text or unusual formatting.

### Unit Conversion Issues

The system converts per-serving values to per-100g automatically. Check `per_100g` in the extraction result:

```json
{
  "serving_size": "30",
  "serving_unit": "g",
  "serving_basis": "per_serving",
  "per_100g": {
    "energy_kcal": 1166.67,
    "sugar_g": 73.33
  }
}
```

If `serving_size` is wrong, the per-100g conversion will be wrong. Verify `serving_size` and `serving_unit` match the label.

### kJ to kcal Conversion

If the label shows energy in kJ (e.g., "1464 kJ"), the system converts to kcal:

```
1464 kJ × 0.239006 = 349.9 kcal
```

Check `fields.energy_kcal.source` — if it's `ocr_kj_conversion`, the value was converted from kJ.

### Conflict Detection

If both `energy_kcal` and `energy_kj` are present on the label but they don't match after conversion, the system flags them as `conflicting` and reduces confidence.

---

## 9. Image-Based OCR Integration

**The validation pipeline now processes real image files through OCR.**

### How it works

When a test case has `image_path` set and no `ocr_text` override:
1. `ocr_from_image()` loads the image with Pillow
2. Preprocesses it (grayscale, contrast enhancement, resize if <1000px)
3. Runs Tesseract OCR with `--psm 6` (same as the main app's `scan_service.py`)
4. Returns the raw text
5. The validator passes this text to `NutritionExtractor` for nutrition parsing
6. Results are compared against your manual reference

### Tesseract Location

The validator expects Tesseract at:
```
C:\Program Files\Tesseract-OCR\tesseract.exe
```

If Tesseract is installed elsewhere, update `TESSERACT_CMD` in `backend/tests/validation/validator.py`.

---

# Run validation (this will OCR your images automatically)
report = validate_dataset(ds)

# Print summary to console
print_summary(report)

# Save detailed report to JSON
save_report(report, 'tests/validation/reports/validation_report.json')

print('Report saved to tests/validation/reports/validation_report.json')
"
```

### Step 3: View the report

```powershell
# Open the JSON report in Notepad
notepad C:/NutriLens/backend/tests/validation/reports/validation_report.json
```

Or read it in PowerShell:
```powershell
Get-Content C:/NutriLens/backend/tests/validation/reports/validation_report.json
```

### Testing OCR on a Single Image

```powershell
cd C:/NutriLens/backend
.venv\Scripts\python.exe -c "
from tests.validation.validator import ocr_from_image
result = ocr_from_image('tests/validation/datasets/images/sample_label_001.jpg')
print('OCR Confidence:', result['confidence'])
print('---OCR TEXT---')
print(result['raw_text'])
"
```

---
├── dataset.py          # Dataset structure (TestCase, ValidationDataset)
├── validator.py        # Validation pipeline + image OCR integration
├── datasets/           # YOUR dataset files go here (.json or .csv)
├── fixtures/           # Synthetic test fixtures (do not use for real products)
└── reports/            # Generated validation reports (.json)
```

### Image Directory

Product photographs go in:

```
C:/NutriLens/backend/tests/validation/datasets/images/
```

Store each product's label photo here and reference it by path in your dataset.

**Example:** `datasets/images/sample_label_001.jpg`

---

## 3. Creating a Dataset Entry for One Real Product

### Step A: Photograph the Label

1. Place the packaged food on a flat surface with good lighting
2. Photograph the **Nutrition Information** panel (the table with Energy, Fat, Sugar, Protein, Sodium)
3. Ensure the text is readable — no blur, no glare, good contrast
4. Save the photo as JPG or PNG
5. Copy it to `C:/NutriLens/backend/tests/validation/datasets/images/`

**Example filename:** `sample_biscuit_001.jpg`

### Step B: Record Manually Verified Values

Read the values directly from the product packaging (not from OCR). For each nutrition field, record:

| What to record | Where to find it |
|---------------|------------------|
| Product name | Front of pack or nutrition table header |
| Brand | Front of pack |
| Barcode | EAN-13 number below the barcode |
| Serving size | "Per serving: 30g" or similar on the nutrition table |
| Measurement basis | "Per 100g", "Per 100ml", or "Per serving" at top of table |
| Energy | kcal value |
| Total Fat | g value |
| Saturated Fat | g value |
| Trans Fat | g value |
| Total Carbohydrate | g value |
| Sugar | g value |
| Added Sugar | g value (if listed) |
| Dietary Fibre | g value |
| Protein | g value |
| Sodium | mg value |

**Important:** Leave a field blank (empty) if it is not listed on the label. Do not guess or estimate.

---