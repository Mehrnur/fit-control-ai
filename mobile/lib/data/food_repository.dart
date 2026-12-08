import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:drift/drift.dart';
import 'package:flutter/services.dart' show rootBundle;
import 'package:path_provider/path_provider.dart';
import 'package:sqlite3/sqlite3.dart' as s3;

import '../core/api_client.dart';
import '../core/config.dart';
import '../core/normalize.dart';
import 'local/database.dart';
import 'models.dart' as m;

/// Online-first, offline-fallback access to the food database.
class FoodRepository {
  FoodRepository(this.api, this.db);
  final ApiClient api;
  final AppDatabase db;

  Future<List<m.FoodSummary>> search(String q, {String? category, String? state}) async {
    try {
      final r = await api.get('/api/foods/search', {'q': q, 'category': category, 'state': state});
      final mine = category != null ? <OfflineHit>[] : await db.searchOffline(q, category: 'user', limit: 5);
      return [
        for (final h in mine) _fromLocal(h.food),
        for (final j in r['items'] as List) m.FoodSummary.fromJson(j as Map<String, dynamic>),
      ];
    } catch (_) {
      final hits = await db.searchOffline(q, state: state, category: category);
      return [for (final h in hits) _fromLocal(h.food)];
    }
  }

  Future<Map<String, dynamic>> detail(String id) async {
    try {
      return Map<String, dynamic>.from(await api.get('/api/foods/$id') as Map);
    } catch (_) {
      final f = await (db.select(db.foods)..where((t) => t.id.equals(id))).getSingleOrNull();
      if (f == null) rethrow;
      final ps = await db.portionsFor(id);
      return {
        ..._localJson(f),
        'portions': [
          for (final p in ps)
            {'id': p.id, 'unit': p.unit, 'amount': p.amount, 'size': p.size, 'label_uz': p.labelUz,
             'label_ru': p.labelRu, 'label_en': p.labelEn, 'gram_weight': p.gramWeight,
             'is_default': p.isDefault, 'is_estimated': p.isEstimated}
        ],
        'offline': true,
      };
    }
  }

  Future<List<Map<String, dynamic>>> categories() async {
    try {
      return List<Map<String, dynamic>>.from(await api.get('/api/food-categories') as List);
    } catch (_) {
      final counts = await db.categoryCounts();
      final all = jsonDecode(await rootBundle.loadString('assets/categories.json')) as List;
      return [
        for (final c in all.cast<Map<String, dynamic>>())
          if ((counts[c['code']] ?? 0) > 0) {...c, 'food_count': counts[c['code']]}
      ];
    }
  }

  /// First launch: load the food pack shipped inside the app, so search works with no server.
  /// Also reloads when a new app version ships a different pack.
  Future<int> loadBundledPackIfEmpty() async {
    final data = await rootBundle.load('assets/offline_pack.sqlite');
    final docs = await getApplicationDocumentsDirectory();
    final marker = File('${docs.path}/bundled_pack_version');
    final version = '${data.lengthInBytes}';
    if (await db.foodCount() > 0 && marker.existsSync() && marker.readAsStringSync() == version) return 0;
    final dir = await getTemporaryDirectory();
    final file = File('${dir.path}/bundled_pack.sqlite')
      ..writeAsBytesSync(data.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes));
    final n = await loadPackFile(file);
    marker.writeAsStringSync(version);
    return n;
  }

  /// Download the offline pack (SQLite produced by the backend) and load it into Drift.
  Future<int> syncOfflinePack() async {
    final bytes = await api.download('/api/foods/offline-pack', {'top_n': '${AppConfig.offlinePackSize}'});
    final dir = await getTemporaryDirectory();
    final file = File('${dir.path}/offline_pack.sqlite')..writeAsBytesSync(bytes);
    return loadPackFile(file);
  }

  /// Replace the local food copy with a pack file (keeps favourites / recent).
  Future<int> loadPackFile(File file) async {
    final src = s3.sqlite3.open(file.path, mode: s3.OpenMode.readOnly);
    try {
      final foods = src.select('SELECT * FROM foods');
      final aliases = src.select('SELECT * FROM aliases');
      final portions = src.select('SELECT * FROM portions');
      // keep user state (favourites / recent) across refreshes
      final keep = {for (final f in await db.select(db.foods).get()) f.id: f};
      await db.transaction(() async {
        // the user's own foods live only on this phone: never touched by a refresh
        final mine = [for (final f in keep.values) if (f.category == 'user') f.id];
        await (db.delete(db.aliases)..where((a) => a.foodId.isNotIn(mine))).go();
        await db.delete(db.portions).go();
        // drop foods that left the catalog, unless the user used or starred them
        final ids = {for (final r in foods) r['id'] as String};
        await (db.delete(db.foods)
              ..where((f) => f.id.isNotIn(ids) & (f.category.isNull() | f.category.equals('user').not()) & f.isFavorite.equals(false) & f.lastUsedAt.isNull()))
            .go();
        await db.batch((b) {
          b.insertAllOnConflictUpdate(db.foods, [
            for (final r in foods)
              FoodsCompanion.insert(
                id: r['id'] as String, nameEn: r['name_en'] as String,
                nameUz: Value(r['name_uz'] as String?), nameRu: Value(r['name_ru'] as String?),
                category: Value(r['category'] as String?), preparationState: Value(r['preparation_state'] as String?),
                brandName: Value(r['brand_name'] as String?), caloriesKcal: Value(_d(r['calories_kcal'])),
                proteinG: Value(_d(r['protein_g'])), fatG: Value(_d(r['fat_g'])),
                carbohydrateG: Value(_d(r['carbohydrate_g'])), fiberG: Value(_d(r['fiber_g'])),
                sugarG: Value(_d(r['sugar_g'])), dataQuality: Value(r['data_quality'] as String?),
                source: Value(r['source'] as String?), popularity: Value((r['popularity'] as int?) ?? 0),
                isLiquid: Value((r['is_liquid'] as int? ?? 0) == 1),
                isFavorite: Value(keep[r['id']]?.isFavorite ?? false), lastUsedAt: Value(keep[r['id']]?.lastUsedAt),
              )
          ]);
          b.insertAll(db.aliases, [
            for (final r in aliases)
              AliasesCompanion.insert(foodId: r['food_id'] as String, alias: (r['alias'] as String?) ?? '',
                  lang: r['lang'] as String, aliasNorm: r['alias_norm'] as String, weight: Value(_d(r['weight']) ?? 1))
          ]);
          b.insertAll(db.portions, [
            for (final r in portions)
              PortionsCompanion.insert(id: r['id'] as String, foodId: r['food_id'] as String, unit: r['unit'] as String,
                  gramWeight: _d(r['gram_weight'])!, amount: Value(_d(r['amount']) ?? 1), size: Value(r['size'] as String?),
                  labelUz: Value(r['label_uz'] as String?), labelRu: Value(r['label_ru'] as String?),
                  labelEn: Value(r['label_en'] as String?), isDefault: Value((r['is_default'] as int? ?? 0) == 1),
                  isEstimated: Value((r['is_estimated'] as int? ?? 0) == 1))
          ]);
        });
      });
      return foods.length;
    } finally {
      src.close();
      file.deleteSync();
    }
  }

  /// Add to diary locally first (works offline), then try to sync.
  Future<void> addToDiary({required Map<String, dynamic> food, required double quantity, required String unit,
      required double grams, String? meal, String? portionId}) async {
    final f = m.FoodSummary.fromJson(food);
    final n = m.scaleNutrients(f, grams);
    final id = _uuid();
    await db.into(db.foods).insertOnConflictUpdate(FoodsCompanion.insert(
        id: f.id, nameEn: f.nameEn, nameUz: Value(f.nameUz), nameRu: Value(f.nameRu), category: Value(f.category),
        preparationState: Value(f.preparationState), caloriesKcal: Value(f.caloriesKcal), proteinG: Value(f.proteinG),
        fatG: Value(f.fatG), carbohydrateG: Value(f.carbohydrateG), fiberG: Value(f.fiberG),
        dataQuality: Value(f.dataQuality), source: Value(f.source), lastUsedAt: Value(DateTime.now())));
    await db.into(db.diaryEntries).insert(DiaryEntriesCompanion.insert(
        id: id, foodId: f.id, foodName: f.displayName('uz'), eatenAt: DateTime.now(), meal: Value(meal ?? 'snack'), synced: Value(f.category == 'user'),
        quantity: quantity, unit: unit, grams: grams, caloriesKcal: Value(n['calories_kcal']),
        proteinG: Value(n['protein_g']), fatG: Value(n['fat_g']), carbohydrateG: Value(n['carbohydrate_g'])));
    await syncDiary();
  }

  /// Entries the server already saved (AI camera): mirror them locally, already synced.
  Future<void> mirrorServerEntries(List<Map<String, dynamic>> saved, String? meal) async {
    for (final e in saved) {
      final food = await detail(e['food_id'] as String);
      final f = m.FoodSummary.fromJson(food);
      final grams = (e['grams'] as num).toDouble();
      final n = m.scaleNutrients(f, grams);
      await db.into(db.foods).insertOnConflictUpdate(FoodsCompanion.insert(
          id: f.id, nameEn: f.nameEn, nameUz: Value(f.nameUz), nameRu: Value(f.nameRu), category: Value(f.category),
          caloriesKcal: Value(f.caloriesKcal), proteinG: Value(f.proteinG), fatG: Value(f.fatG),
          carbohydrateG: Value(f.carbohydrateG), dataQuality: Value(f.dataQuality), lastUsedAt: Value(DateTime.now())));
      await db.into(db.diaryEntries).insertOnConflictUpdate(DiaryEntriesCompanion.insert(
          id: e['diary_entry_id'] as String, foodId: f.id, foodName: f.displayName('uz'), eatenAt: DateTime.now(),
          meal: Value(meal ?? 'snack'), quantity: grams, unit: 'g', grams: grams,
          caloriesKcal: Value(n['calories_kcal']), proteinG: Value(n['protein_g']), fatG: Value(n['fat_g']),
          carbohydrateG: Value(n['carbohydrate_g']), synced: const Value(true)));
    }
  }

  /// The user's own food (per 100 g), stored on this phone. Quality D: user-entered, not verified.
  Future<String> addUserFood({required String name, required double kcal, double? protein, double? fat, double? carbs,
      bool liquid = false}) async {
    final id = _uuid();
    await db.into(db.foods).insert(FoodsCompanion.insert(
        id: id, nameEn: name, nameUz: Value(name), category: const Value('user'), caloriesKcal: Value(kcal),
        proteinG: Value(protein), fatG: Value(fat), carbohydrateG: Value(carbs), dataQuality: const Value('D'),
        source: const Value('Foydalanuvchi'), isLiquid: Value(liquid), popularity: const Value(50)));
    await db.into(db.aliases).insert(
        AliasesCompanion.insert(foodId: id, alias: name, lang: 'uz', aliasNorm: normalize(name), weight: const Value(1.2)));
    return id;
  }

  Future<List<m.FoodSummary>> userFoods() async => [
        for (final f in await (db.select(db.foods)..where((t) => t.category.equals('user'))).get()) _fromLocal(f)
      ];

  Future<List<m.FoodSummary>> favorites() async => [for (final f in await db.favorites()) _fromLocal(f)];
  Future<List<m.FoodSummary>> recent() async => [for (final f in await db.recent()) _fromLocal(f)];
  Future<List<m.FoodSummary>> inCategory(String c) async => [for (final f in await db.foodsInCategory(c)) _fromLocal(f)];

  Future<bool> isFavorite(String id) async =>
      (await (db.select(db.foods)..where((t) => t.id.equals(id))).getSingleOrNull())?.isFavorite ?? false;

  Future<void> deleteDiary(String id) async {
    await (db.delete(db.diaryEntries)..where((d) => d.id.equals(id))).go();
    try {
      await api.delete('/api/diary/$id');
    } catch (_) {}
  }

  Future<int> syncDiary() async {
    var sent = 0;
    for (final e in await db.unsyncedDiary()) {
      try {
        await api.post('/api/diary', {
          'client_id': e.id, 'food_id': e.foodId, 'eaten_at': e.eatenAt.toUtc().toIso8601String(), 'meal': e.meal,
          'quantity': e.quantity, 'unit': e.unit, 'grams': e.grams,
        });
        await (db.update(db.diaryEntries)..where((d) => d.id.equals(e.id))).write(const DiaryEntriesCompanion(synced: Value(true)));
        sent++;
      } catch (_) {
        break; // offline: retry later
      }
    }
    return sent;
  }

  Future<void> toggleFavorite(Map<String, dynamic> food, bool fav) async {
    final f = m.FoodSummary.fromJson(food);
    await db.into(db.foods).insertOnConflictUpdate(FoodsCompanion.insert(
        id: f.id, nameEn: f.nameEn, nameUz: Value(f.nameUz), nameRu: Value(f.nameRu),
        caloriesKcal: Value(f.caloriesKcal), proteinG: Value(f.proteinG), fatG: Value(f.fatG),
        carbohydrateG: Value(f.carbohydrateG), isFavorite: Value(fav)));
    try {
      await api.post('/api/favorites', {'food_id': f.id, 'favorite': fav});
    } catch (_) {}
  }

  static m.FoodSummary _fromLocal(Food f) => m.FoodSummary.fromJson(_localJson(f));

  static Map<String, dynamic> _localJson(Food f) => {
        'id': f.id, 'name_uz': f.nameUz, 'name_ru': f.nameRu, 'name_en': f.nameEn, 'category': f.category,
        'preparation_state': f.preparationState, 'brand_name': f.brandName, 'calories_kcal': f.caloriesKcal,
        'protein_g': f.proteinG, 'fat_g': f.fatG, 'carbohydrate_g': f.carbohydrateG, 'fiber_g': f.fiberG,
        'data_quality': f.dataQuality, 'source': f.source, 'is_liquid': f.isLiquid,
      };
}

double? _d(Object? v) => v == null ? null : (v as num).toDouble();

String _uuid() {
  final r = Random.secure();
  final b = List<int>.generate(16, (_) => r.nextInt(256));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  String h(int i) => b[i].toRadixString(16).padLeft(2, '0');
  return '${[for (var i = 0; i < 4; i++) h(i)].join()}-${h(4)}${h(5)}-${h(6)}${h(7)}-${h(8)}${h(9)}-'
      '${[for (var i = 10; i < 16; i++) h(i)].join()}';
}
