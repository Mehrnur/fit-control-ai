import 'package:drift/drift.dart';
import 'package:drift_flutter/drift_flutter.dart';

import '../../core/normalize.dart';

part 'database.g.dart';

/// Offline copy of the most-used foods (filled from GET /api/foods/offline-pack),
/// plus the user's favourites, recent foods and diary entries waiting to sync.
class Foods extends Table {
  TextColumn get id => text()();
  TextColumn get nameUz => text().nullable()();
  TextColumn get nameRu => text().nullable()();
  TextColumn get nameEn => text()();
  TextColumn get category => text().nullable()();
  TextColumn get preparationState => text().nullable()();
  TextColumn get brandName => text().nullable()();
  RealColumn get caloriesKcal => real().nullable()();
  RealColumn get proteinG => real().nullable()();
  RealColumn get fatG => real().nullable()();
  RealColumn get carbohydrateG => real().nullable()();
  RealColumn get fiberG => real().nullable()();
  RealColumn get sugarG => real().nullable()();
  TextColumn get dataQuality => text().nullable()();
  TextColumn get source => text().nullable()();
  IntColumn get popularity => integer().withDefault(const Constant(0))();
  BoolColumn get isLiquid => boolean().withDefault(const Constant(false))();
  BoolColumn get isFavorite => boolean().withDefault(const Constant(false))();
  DateTimeColumn get lastUsedAt => dateTime().nullable()();

  @override
  Set<Column> get primaryKey => {id};
}

class Aliases extends Table {
  IntColumn get rowId => integer().autoIncrement()();
  TextColumn get foodId => text().references(Foods, #id, onDelete: KeyAction.cascade)();
  TextColumn get alias => text()();
  TextColumn get lang => text()();
  TextColumn get aliasNorm => text()();
  RealColumn get weight => real().withDefault(const Constant(1.0))();
}

class Portions extends Table {
  TextColumn get id => text()();
  TextColumn get foodId => text().references(Foods, #id, onDelete: KeyAction.cascade)();
  TextColumn get unit => text()();
  RealColumn get amount => real().withDefault(const Constant(1.0))();
  TextColumn get size => text().nullable()();
  TextColumn get labelUz => text().nullable()();
  TextColumn get labelRu => text().nullable()();
  TextColumn get labelEn => text().nullable()();
  RealColumn get gramWeight => real()();
  BoolColumn get isDefault => boolean().withDefault(const Constant(false))();
  BoolColumn get isEstimated => boolean().withDefault(const Constant(false))();

  @override
  Set<Column> get primaryKey => {id};
}

class DiaryEntries extends Table {
  TextColumn get id => text()(); // client-generated UUID, sent to the server for idempotent sync
  TextColumn get foodId => text()();
  TextColumn get foodName => text()();
  DateTimeColumn get eatenAt => dateTime()();
  TextColumn get meal => text().nullable()();
  RealColumn get quantity => real()();
  TextColumn get unit => text()();
  RealColumn get grams => real()();
  RealColumn get caloriesKcal => real().nullable()();
  RealColumn get proteinG => real().nullable()();
  RealColumn get fatG => real().nullable()();
  RealColumn get carbohydrateG => real().nullable()();
  BoolColumn get synced => boolean().withDefault(const Constant(false))();

  @override
  Set<Column> get primaryKey => {id};
}

/// Small settings store (profile JSON, reminder settings).
class KeyValues extends Table {
  TextColumn get key => text()();
  TextColumn get value => text()();
  @override
  Set<Column> get primaryKey => {key};
}

/// Glasses of water per day (day = local date at midnight).
class WaterLogs extends Table {
  DateTimeColumn get day => dateTime()();
  IntColumn get glasses => integer().withDefault(const Constant(0))();
  @override
  Set<Column> get primaryKey => {day};
}

/// Logged sport. Gross = sheet formula (shown); net = minus resting (banked).
class ExerciseLogs extends Table {
  TextColumn get id => text()();
  DateTimeColumn get doneAt => dateTime()();
  IntColumn get activityId => integer()();
  TextColumn get name => text()();
  RealColumn get met => real()();
  RealColumn get minutes => real()();
  RealColumn get weightKg => real()();
  RealColumn get kcalGross => real()();
  RealColumn get kcalNet => real()();
  @override
  Set<Column> get primaryKey => {id};
}

/// Habits ticked per day.
class HabitChecks extends Table {
  DateTimeColumn get day => dateTime()();
  TextColumn get habitId => text()();
  @override
  Set<Column> get primaryKey => {day, habitId};
}

class OfflineHit {
  OfflineHit(this.food, this.score);
  final Food food;
  final double score;
}

@DriftDatabase(tables: [Foods, Aliases, Portions, DiaryEntries, KeyValues, WaterLogs, ExerciseLogs, HabitChecks])
class AppDatabase extends _$AppDatabase {
  AppDatabase([QueryExecutor? e]) : super(e ?? driftDatabase(name: 'fit_control_food'));

  @override
  int get schemaVersion => 2;

  @override
  MigrationStrategy get migration => MigrationStrategy(
        onCreate: (m) => m.createAll(),
        onUpgrade: (m, from, to) async {
          if (from < 2) {
            await m.createTable(keyValues);
            await m.createTable(waterLogs);
            await m.createTable(exerciseLogs);
            await m.createTable(habitChecks);
          }
        },
      );

  static DateTime dayOf(DateTime d) => DateTime(d.year, d.month, d.day);

  // ---------------------------------------------------------------- settings
  Future<String?> getValue(String key) async =>
      (await (select(keyValues)..where((k) => k.key.equals(key))).getSingleOrNull())?.value;

  Future<void> setValue(String key, String value) =>
      into(keyValues).insertOnConflictUpdate(KeyValuesCompanion.insert(key: key, value: value));

  // ---------------------------------------------------------------- water
  Future<int> waterFor(DateTime day) async =>
      (await (select(waterLogs)..where((w) => w.day.equals(dayOf(day)))).getSingleOrNull())?.glasses ?? 0;

  Future<void> setWater(DateTime day, int glasses) => into(waterLogs)
      .insertOnConflictUpdate(WaterLogsCompanion.insert(day: dayOf(day), glasses: Value(glasses)));

  Future<Map<DateTime, int>> waterRange(DateTime from, DateTime to) async {
    final rows = await (select(waterLogs)
          ..where((w) => w.day.isBiggerOrEqualValue(dayOf(from)) & w.day.isSmallerOrEqualValue(dayOf(to))))
        .get();
    return {for (final r in rows) r.day: r.glasses};
  }

  // ---------------------------------------------------------------- sport
  Future<List<ExerciseLog>> exercisesBetween(DateTime from, DateTime to) => (select(exerciseLogs)
        ..where((e) => e.doneAt.isBiggerOrEqualValue(from) & e.doneAt.isSmallerThanValue(to))
        ..orderBy([(e) => OrderingTerm.asc(e.doneAt)]))
      .get();

  // ---------------------------------------------------------------- habits
  Future<Set<String>> habitsFor(DateTime day) async =>
      {for (final h in await (select(habitChecks)..where((h) => h.day.equals(dayOf(day)))).get()) h.habitId};

  Future<void> setHabit(DateTime day, String id, bool done) async {
    if (done) {
      await into(habitChecks).insertOnConflictUpdate(HabitChecksCompanion.insert(day: dayOf(day), habitId: id));
    } else {
      await (delete(habitChecks)..where((h) => h.day.equals(dayOf(day)) & h.habitId.equals(id))).go();
    }
  }

  Future<Map<DateTime, int>> habitCounts(DateTime from, DateTime to) async {
    final rows = await (select(habitChecks)
          ..where((h) => h.day.isBiggerOrEqualValue(dayOf(from)) & h.day.isSmallerOrEqualValue(dayOf(to))))
        .get();
    final out = <DateTime, int>{};
    for (final r in rows) {
      out[r.day] = (out[r.day] ?? 0) + 1;
    }
    return out;
  }

  /// Diary between two instants (all meals).
  Future<List<DiaryEntry>> diaryBetween(DateTime from, DateTime to) => (select(diaryEntries)
        ..where((d) => d.eatenAt.isBiggerOrEqualValue(from) & d.eatenAt.isSmallerThanValue(to))
        ..orderBy([(d) => OrderingTerm.asc(d.eatenAt)]))
      .get();

  Future<List<Food>> foodsInCategory(String category, {int limit = 300}) => (select(foods)
        ..where((f) => f.category.equals(category))
        ..orderBy([(f) => OrderingTerm.desc(f.popularity), (f) => OrderingTerm.asc(f.nameUz)])
        ..limit(limit))
      .get();

  /// Typo-tolerant multilingual search over the offline pack.
  Future<List<OfflineHit>> searchOffline(String query, {int limit = 20, double minScore = 60, String? state, String? category}) async {
    final q = normalize(query);
    if (q.isEmpty) return [];
    final rows = await (select(aliases).join([innerJoin(foods, foods.id.equalsExp(aliases.foodId))])).get();
    final best = <String, double>{};
    final byId = <String, Food>{};
    for (final r in rows) {
      final a = r.readTable(aliases);
      final f = r.readTable(foods);
      if (category != null && f.category != category) continue;
      if (state == 'raw' && f.preparationState != 'raw') continue;
      if (state == 'cooked' && (f.preparationState == 'raw' || f.preparationState == null)) continue;
      final s = aliasScore(q, a.aliasNorm, a.weight, f.popularity);
      if (s >= minScore && s > (best[f.id] ?? -1)) {
        best[f.id] = s;
        byId[f.id] = f;
      }
    }
    final ids = best.keys.toList()..sort((a, b) => best[b]!.compareTo(best[a]!));
    return [for (final id in ids.take(limit)) OfflineHit(byId[id]!, best[id]!)];
  }

  Future<int> foodCount() async {
    final c = foods.id.count();
    return (await (selectOnly(foods)..addColumns([c])).getSingle()).read(c) ?? 0;
  }

  Future<Map<String, int>> categoryCounts() async {
    final c = foods.id.count();
    final rows = await (selectOnly(foods)..addColumns([foods.category, c])..groupBy([foods.category])).get();
    return {for (final r in rows) if (r.read(foods.category) != null) r.read(foods.category)!: r.read(c) ?? 0};
  }

  Future<List<Portion>> portionsFor(String foodId) =>
      (select(portions)..where((p) => p.foodId.equals(foodId))).get();

  Future<List<Food>> favorites() => (select(foods)..where((f) => f.isFavorite.equals(true))).get();

  Future<List<Food>> recent({int limit = 30}) => (select(foods)
        ..where((f) => f.lastUsedAt.isNotNull())
        ..orderBy([(f) => OrderingTerm.desc(f.lastUsedAt)])
        ..limit(limit))
      .get();

  Future<List<DiaryEntry>> diaryForDay(DateTime day) {
    final start = DateTime(day.year, day.month, day.day);
    final end = start.add(const Duration(days: 1));
    return (select(diaryEntries)
          ..where((d) => d.eatenAt.isBiggerOrEqualValue(start) & d.eatenAt.isSmallerThanValue(end))
          ..orderBy([(d) => OrderingTerm.asc(d.eatenAt)]))
        .get();
  }

  Future<List<DiaryEntry>> unsyncedDiary() => (select(diaryEntries)..where((d) => d.synced.equals(false))).get();
}
