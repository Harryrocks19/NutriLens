class ProductCategory {
  const ProductCategory({
    required this.id,
    required this.name,
    required this.slug,
  });

  final String id;
  final String name;
  final String slug;

  factory ProductCategory.fromJson(Map<String, dynamic> j) => ProductCategory(
        id: j['id'] as String,
        name: j['name'] as String,
        slug: j['slug'] as String,
      );
}

class Product {
  const Product({
    required this.id,
    required this.name,
    this.barcode,
    this.brand,
    this.market = 'IN',
    this.status = 'active',
    this.category,
  });

  final String id;
  final String name;
  final String? barcode;
  final String? brand;
  final String market;
  final String status;
  final ProductCategory? category;

  String get displayName => brand != null ? '$brand $name' : name;

  factory Product.fromJson(Map<String, dynamic> j) => Product(
        id: j['id'] as String,
        name: j['name'] as String,
        barcode: j['barcode'] as String?,
        brand: j['brand'] as String?,
        market: j['market'] as String? ?? 'IN',
        status: j['status'] as String? ?? 'active',
        category: j['category'] != null
            ? ProductCategory.fromJson(j['category'] as Map<String, dynamic>)
            : null,
      );
}

class ProductNutrition {
  const ProductNutrition({
    this.servingValue,
    this.servingUnit,
    this.energyKcal,
    this.totalFatG,
    this.saturatedFatG,
    this.transFatG,
    this.totalCarbsG,
    this.sugarG,
    this.addedSugarG,
    this.dietaryFibreG,
    this.proteinG,
    this.sodiumMg,
    this.source,
  });

  final double? servingValue;
  final String? servingUnit;
  final double? energyKcal;
  final double? totalFatG;
  final double? saturatedFatG;
  final double? transFatG;
  final double? totalCarbsG;
  final double? sugarG;
  final double? addedSugarG;
  final double? dietaryFibreG;
  final double? proteinG;
  final double? sodiumMg;
  final String? source;

  factory ProductNutrition.fromJson(Map<String, dynamic> j) => ProductNutrition(
        servingValue: (j['serving_value'] as num?)?.toDouble(),
        servingUnit: j['serving_unit'] as String?,
        energyKcal: (j['energy_kcal'] as num?)?.toDouble(),
        totalFatG: (j['total_fat_g'] as num?)?.toDouble(),
        saturatedFatG: (j['saturated_fat_g'] as num?)?.toDouble(),
        transFatG: (j['trans_fat_g'] as num?)?.toDouble(),
        totalCarbsG: (j['total_carbs_g'] as num?)?.toDouble(),
        sugarG: (j['sugar_g'] as num?)?.toDouble(),
        addedSugarG: (j['added_sugar_g'] as num?)?.toDouble(),
        dietaryFibreG: (j['dietary_fibre_g'] as num?)?.toDouble(),
        proteinG: (j['protein_g'] as num?)?.toDouble(),
        sodiumMg: (j['sodium_mg'] as num?)?.toDouble(),
        source: j['source'] as String?,
      );
}

class ProductIngredient {
  const ProductIngredient({
    required this.canonicalName,
    this.rawText,
    this.type,
    this.function,
    this.insCode,
    this.explanation,
    this.position,
  });

  final String canonicalName;
  final String? rawText;
  final String? type;
  final String? function;
  final String? insCode;
  final String? explanation;
  final int? position;

  factory ProductIngredient.fromJson(Map<String, dynamic> j) {
    final ing = j['ingredient'] as Map<String, dynamic>;
    return ProductIngredient(
      canonicalName: ing['canonical_name'] as String,
      rawText: j['raw_text'] as String?,
      type: ing['type'] as String?,
      function: ing['function'] as String?,
      insCode: ing['ins_code'] as String?,
      explanation: ing['explanation'] as String?,
      position: j['position'] as int?,
    );
  }
}
