/// Plain data classes shared by API and offline layers. Nutrient values are per 100 g
/// (per 100 ml when isLiquid). null = unknown — never shown as 0.
class FoodSummary {
  FoodSummary({required this.id, this.nameUz, this.nameRu, required this.nameEn, this.category,
      this.preparationState, this.brandName, this.caloriesKcal, this.proteinG, this.fatG,
      this.carbohydrateG, this.fiberG, this.dataQuality, this.source, this.isLiquid = false});

  final String id;
  final String? nameUz, nameRu;
  final String nameEn;
  final String? category, preparationState, brandName, dataQuality, source;
  final double? caloriesKcal, proteinG, fatG, carbohydrateG, fiberG;
  final bool isLiquid;

  String displayName(String lang) => switch (lang) {
        'uz' => nameUz ?? nameEn,
        'ru' => nameRu ?? nameEn,
        _ => nameEn,
      };

  factory FoodSummary.fromJson(Map<String, dynamic> j) => FoodSummary(
        id: j['id'] as String,
        nameUz: j['name_uz'] as String?,
        nameRu: j['name_ru'] as String?,
        nameEn: j['name_en'] as String,
        category: j['category'] as String?,
        preparationState: j['preparation_state'] as String?,
        brandName: j['brand_name'] as String?,
        caloriesKcal: _d(j['calories_kcal']),
        proteinG: _d(j['protein_g']),
        fatG: _d(j['fat_g']),
        carbohydrateG: _d(j['carbohydrate_g']),
        fiberG: _d(j['fiber_g']),
        dataQuality: j['data_quality'] as String?,
        source: j['source'] as String?,
        isLiquid: j['is_liquid'] == true || j['is_liquid'] == 1,
      );
}

class Portion {
  Portion({required this.id, required this.unit, this.amount = 1, this.size, this.labelUz, this.labelRu,
      this.labelEn, required this.gramWeight, this.isDefault = false, this.isEstimated = false});
  final String id, unit;
  final double amount, gramWeight;
  final String? size, labelUz, labelRu, labelEn;
  final bool isDefault, isEstimated;

  double get gramsPerOne => gramWeight / amount;

  String label(String lang) => (lang == 'uz' ? labelUz : lang == 'ru' ? labelRu : null) ?? labelEn ?? unit;

  factory Portion.fromJson(Map<String, dynamic> j) => Portion(
        id: j['id'] as String,
        unit: j['unit'] as String,
        amount: _d(j['amount']) ?? 1,
        size: j['size'] as String?,
        labelUz: j['label_uz'] as String?,
        labelRu: j['label_ru'] as String?,
        labelEn: j['label_en'] as String?,
        gramWeight: _d(j['gram_weight'])!,
        isDefault: j['is_default'] == true || j['is_default'] == 1,
        isEstimated: j['is_estimated'] == true || j['is_estimated'] == 1,
      );
}

class PortionException implements Exception {
  PortionException(this.message);
  final String message;
  @override
  String toString() => message;
}

/// Quantity → grams. A measure the food doesn't define is an error, never "100 g".
double gramsFor(double quantity, String unit, List<Portion> portions, {String? portionId}) {
  if (quantity <= 0) throw PortionException('Miqdor 0 dan katta bo‘lishi kerak');
  if (unit == 'g' && portionId == null) return quantity;
  final cands = portions.where((p) => portionId != null ? p.id == portionId : p.unit == unit).toList()
    ..sort((a, b) => (b.isDefault ? 1 : 0) - (a.isDefault ? 1 : 0));
  if (cands.isEmpty) throw PortionException('Bu mahsulot uchun "$unit" o‘lchovi yo‘q — grammda kiriting');
  return double.parse((cands.first.gramsPerOne * quantity).toStringAsFixed(2));
}

/// Scale per-100 g values to grams; unknown stays null.
Map<String, double?> scaleNutrients(FoodSummary f, double grams) {
  double? s(double? v) => v == null ? null : double.parse((v * grams / 100).toStringAsFixed(2));
  return {
    'calories_kcal': s(f.caloriesKcal),
    'protein_g': s(f.proteinG),
    'fat_g': s(f.fatG),
    'carbohydrate_g': s(f.carbohydrateG),
    'fiber_g': s(f.fiberG),
  };
}

double? _d(Object? v) => v == null ? null : (v is num ? v.toDouble() : double.tryParse(v.toString()));
