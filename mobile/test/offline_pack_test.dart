import 'dart:io';

import 'package:drift/native.dart';
import 'package:fit_control/core/api_client.dart';
import 'package:fit_control/data/food_repository.dart';
import 'package:fit_control/data/local/database.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('bundled offline pack loads and is searchable in 3 languages', () async {
    final db = AppDatabase(NativeDatabase.memory());
    final repo = FoodRepository(ApiClient(baseUrl: 'http://127.0.0.1:9', token: () => null), db);
    final n = await repo.loadPackFile(File('assets/offline_pack.sqlite').copySync('${Directory.systemTemp.path}/p.sqlite'));
    expect(n, greaterThan(10000));
    expect(await db.foodCount(), n);
    for (final q in ['olma', 'яблоко', 'apple', 'osh', 'suzma']) {
      expect(await db.searchOffline(q), isNotEmpty, reason: q);
    }
    final counts = await db.categoryCounts();
    expect(counts['uzbek_foods'], greaterThan(30));
    await db.close();
  });
}
