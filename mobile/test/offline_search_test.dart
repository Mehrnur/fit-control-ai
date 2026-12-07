import 'package:drift/drift.dart' hide isNull;
import 'package:drift/native.dart';
import 'package:fit_control/core/normalize.dart';
import 'package:fit_control/data/local/database.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  late AppDatabase db;
  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    Future<void> food(String id, String en, String state, List<(String, String)> aliases) async {
      await db.into(db.foods).insert(FoodsCompanion.insert(id: id, nameEn: en, preparationState: Value(state)));
      for (final (a, lang) in aliases) {
        await db.into(db.aliases).insert(AliasesCompanion.insert(foodId: id, alias: a, lang: lang, aliasNorm: normalize(a)));
      }
    }
    await food('apple', 'Apples, raw', 'raw', [('Olma', 'uz'), ('Яблоко', 'ru'), ('Apple', 'en')]);
    await food('tomato', 'Tomatoes, raw', 'raw', [('Pomidor', 'uz'), ('Помидор', 'ru'), ('Tomato', 'en')]);
    await food('potato_boiled', 'Potatoes, boiled', 'boiled', [('Kartoshka, qaynatilgan', 'uz'), ('Kartoshka', 'uz')]);
  });
  tearDown(() => db.close());

  test('offline search: three languages, typo, raw/cooked filter', () async {
    for (final q in ['olma', 'яблоко', 'apple']) {
      expect((await db.searchOffline(q)).first.food.id, 'apple', reason: q);
    }
    expect((await db.searchOffline('pomidr')).first.food.id, 'tomato');
    expect(await db.searchOffline('kartoshka', state: 'raw'), isEmpty);
    expect((await db.searchOffline('kartoshka', state: 'cooked')).first.food.id, 'potato_boiled');
  });
}
