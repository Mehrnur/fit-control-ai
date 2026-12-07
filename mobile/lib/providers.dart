import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/legacy.dart';

import 'core/api_client.dart';
import 'data/food_repository.dart';
import 'data/local/database.dart';

final databaseProvider = Provider<AppDatabase>((ref) {
  final db = AppDatabase();
  ref.onDispose(db.close);
  return db;
});
final apiProvider = Provider<ApiClient>((ref) => ApiClient());
final repoProvider = Provider<FoodRepository>((ref) => FoodRepository(ref.watch(apiProvider), ref.watch(databaseProvider)));

/// UI language for food names: uz | ru | en
final langProvider = StateProvider<String>((ref) => 'uz');
