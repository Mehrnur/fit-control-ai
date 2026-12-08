import 'dart:io';

import 'package:drift/native.dart';
import 'package:fit_control/app_state.dart';
import 'package:fit_control/core/api_client.dart';
import 'package:fit_control/core/energy.dart';
import 'package:fit_control/data/food_repository.dart';
import 'package:fit_control/data/local/database.dart';
import 'package:fit_control/features/products/products_screen.dart';
import 'package:fit_control/features/profile/profile_screen.dart';
import 'package:fit_control/features/sport/sport_screen.dart';
import 'package:fit_control/features/today/meal_screen.dart';
import 'package:fit_control/features/today/today_screen.dart';
import 'package:fit_control/features/ui.dart';
import 'package:fit_control/features/water/water_screen.dart';
import 'package:fit_control/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  late AppDatabase db;
  late FoodRepository repo;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    repo = FoodRepository(ApiClient(baseUrl: 'http://127.0.0.1:9', token: () => null), db);
  });
  tearDown(() => db.close());

  Future<void> pump(WidgetTester t, Widget w) async {
    t.view.physicalSize = const Size(1080, 2400);
    t.view.devicePixelRatio = 2.6;
    addTearDown(t.view.reset);
    await t.pumpWidget(ProviderScope(
      overrides: [databaseProvider.overrideWithValue(db), repoProvider.overrideWithValue(repo)],
      child: MaterialApp(theme: appTheme(), home: w),
    ));
    for (var i = 0; i < 6; i++) {
      await t.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 100)));
      await t.pump();
    }
  }

  testWidgets('all sections render with a profile and some data', (t) async {
    await t.runAsync(() async {
      await repo.loadPackFile(File('assets/offline_pack.sqlite').copySync('${Directory.systemTemp.path}/s.sqlite'));
      await saveProfile(db, Profile(sex: Sex.male, age: 30, heightCm: 178, weightKg: 82, activity: 'light',
          goalKg: -3, planDays: 30, planStart: DateTime.now().subtract(const Duration(days: 3))));
      final apple = (await db.searchOffline('olma')).first.food;
      await repo.addToDiary(food: {'id': apple.id, 'name_en': apple.nameEn, 'name_uz': apple.nameUz,
          'calories_kcal': apple.caloriesKcal}, quantity: 150, unit: 'g', grams: 150, meal: 'breakfast');
      await db.setWater(DateTime.now(), 3);
      await logExercise(db, Activity(18, 'Yurish', 4.8), 30, 82);
    });

    await pump(t, const TodayScreen());
    expect(find.text('Defitsit banki'), findsOneWidget);
    expect(find.text('Nonushta'), findsOneWidget);
    await t.scrollUntilVisible(find.textContaining('Suv: 3 / 6'), 300, scrollable: find.byType(Scrollable).first);
    expect(find.textContaining('Suv: 3 / 6'), findsOneWidget);

    await pump(t, const MealScreen(meal: 'breakfast'));
    expect(find.text('Qo‘shilganlar'), findsOneWidget);

    await pump(t, const ProductsScreen());
    expect(find.text('Sevimlilar'), findsOneWidget);
    expect(find.text('Mevalar'), findsOneWidget);

    await pump(t, const WaterScreen());
    expect(find.text('3 / 6'), findsOneWidget);

    await pump(t, const SportScreen());
    expect(find.text('Bugungi odatlar'), findsOneWidget);
    await t.scrollUntilVisible(find.textContaining('bankka +'), 400, scrollable: find.byType(Scrollable).first);
    expect(find.textContaining('bankka +'), findsOneWidget);
  });

  testWidgets('first run shows the profile form', (t) async {
    await pump(t, const ProfileScreen(firstRun: true));
    expect(find.byType(TextField), findsWidgets);
  });

  test('own food is searchable and survives a pack refresh', () async {
    await repo.addUserFood(name: 'Buvijon somsasi', kcal: 310, protein: 9);
    await repo.loadPackFile(File('assets/offline_pack.sqlite').copySync('${Directory.systemTemp.path}/u.sqlite'));
    final hits = await db.searchOffline('buvijon somsa');
    expect(hits.first.food.nameUz, 'Buvijon somsasi');
    expect((await repo.userFoods()).length, 1);
  });
}
