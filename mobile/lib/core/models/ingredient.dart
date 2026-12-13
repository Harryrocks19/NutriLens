class Ingredient {
  const Ingredient({
    required this.id,
    required this.canonicalName,
    this.type,
    this.function,
    this.insCode,
    this.explanation,
    this.status,
    this.aliases = const [],
    this.evidence = const [],
  });

  final String id;
  final String canonicalName;
  final String? type;
  final String? function;
  final String? insCode;
  final String? explanation;
  final String? status;
  final List<IngredientAlias> aliases;
  final List<IngredientEvidence> evidence;

  factory Ingredient.fromJson(Map<String, dynamic> j) => Ingredient(
        id: j['id'] as String,
        canonicalName: j['canonical_name'] as String,
        type: j['type'] as String?,
        function: j['function'] as String?,
        insCode: j['ins_code'] as String?,
        explanation: j['explanation'] as String?,
        status: j['status'] as String?,
        aliases: (j['aliases'] as List<dynamic>?)
                ?.map((e) => IngredientAlias.fromJson(e as Map<String, dynamic>))
                .toList() ?? [],
        evidence: (j['evidence'] as List<dynamic>?)
                ?.map((e) => IngredientEvidence.fromJson(e as Map<String, dynamic>))
                .toList() ?? [],
      );
}

class IngredientAlias {
  const IngredientAlias({
    required this.alias,
    this.language,
    this.source,
  });
  final String alias;
  final String? language;
  final String? source;

  factory IngredientAlias.fromJson(Map<String, dynamic> j) => IngredientAlias(
        alias: j['alias'] as String,
        language: j['language'] as String?,
        source: j['source'] as String?,
      );
}

class IngredientEvidence {
  const IngredientEvidence({
    required this.claimType,
    this.notes,
    this.source,
  });
  final String? claimType;
  final String? notes;
  final IngredientEvidenceSource? source;

  factory IngredientEvidence.fromJson(Map<String, dynamic> j) => IngredientEvidence(
        claimType: j['claim_type'] as String?,
        notes: j['notes'] as String?,
        source: j['source'] != null
            ? IngredientEvidenceSource.fromJson(j['source'] as Map<String, dynamic>)
            : null,
      );
}

class IngredientEvidenceSource {
  const IngredientEvidenceSource({
    required this.title,
    this.publisher,
    this.sourceType,
    this.evidenceLevel,
  });
  final String title;
  final String? publisher;
  final String? sourceType;
  final String? evidenceLevel;

  factory IngredientEvidenceSource.fromJson(Map<String, dynamic> j) =>
      IngredientEvidenceSource(
        title: j['title'] as String,
        publisher: j['publisher'] as String?,
        sourceType: j['source_type'] as String?,
        evidenceLevel: j['evidence_level'] as String?,
      );
}

class NormalizedIngredient {
  const NormalizedIngredient({
    required this.rawText,
    this.matchedIngredientId,
    this.confidence,
    this.matchType,
  });
  final String rawText;
  final String? matchedIngredientId;
  final double? confidence;
  final String? matchType;

  factory NormalizedIngredient.fromJson(Map<String, dynamic> j) =>
      NormalizedIngredient(
        rawText: j['raw_text'] as String,
        matchedIngredientId: j['matched_ingredient_id'] as String?,
        confidence: (j['confidence'] as num?)?.toDouble(),
        matchType: j['match_type'] as String?,
      );
}