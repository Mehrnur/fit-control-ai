import 'dart:convert';

import 'package:flutter/services.dart' show rootBundle;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/legacy.dart';

import 'core/energy.dart';
import 'data/local/database.dart';
import 'providers.dart';

/// Bumped after every write so screens re-read their data.
final tickProvider = StateProvider<int>((ref) => 0);
void bump(WidgetRef ref) => ref.read(tickProvider.notifier).state++;

const meals = <String, String>{
  'breakfast': 'Nonushta',
  'lunch': 'Tushlik',
  'dinner': 'Kechki ovqat',
  'snack': 'Gazaklar',
};

/// "… qo‘shish" forms.
const mealsTo = <String, String>{
  'breakfast': 'Nonushtaga',
  'lunch': 'Tushlikka',
  'dinner': 'Kechki ovqatga',
  'snack': 'Gazaklarga',
};

// ------------------------------------------------------------------ static data (assets)
class Activity {
  Activity(this.id, this.name, this.met);
  final int id;
  final String name;
  final double met;
}

final activitiesProvider = FutureProvider<List<Activity>>((ref) async {
  final j = jsonDecode(await rootBundle.loadString('assets/activities.json')) as Map<String, dynamic>;
  return [
    for (final a in (j['activities'] as List).cast<Map<String, dynamic>>())
      Activity((a['id'] as num).toInt(), a['name'] as String, (a['met'] as num).toDouble())
  ];
});

class Habit {
  Habit(this.id, this.name, this.time);
  final String id, name;
  final String? time;
}

class HabitBook {
  HabitBook(this.daily, this.beforeMeal, this.duringMeal, this.afterMeal, this.source);
  final List<Habit> daily;
  final List<String> beforeMeal, duringMeal, afterMeal;
  final String source;
}

final habitBookProvider = FutureProvider<HabitBook>((ref) async {
  final j = jsonDecode(await rootBundle.loadString('assets/habits.json')) as Map<String, dynamic>;
  List<String> l(String k) => (j[k] as List).cast<String>();
  return HabitBook(
    [for (final h in (j['daily'] as List).cast<Map<String, dynamic>>()) Habit(h['id'] as String, h['name'] as String, h['time'] as String?)],
    l('before_meal'), l('during_meal'), l('after_meal'), j['source'] as String,
  );
});

// ------------------------------------------------------------------ profile
final profileProvider = FutureProvider<Profile?>((ref) async {
  ref.watch(tickProvider);
  final raw = await ref.watch(databaseProvider).getValue('profile');
  return raw == null ? null : Profile.fromJson(jsonDecode(raw) as Map<String, dynamic>);
});

Future<void> saveProfile(AppDatabase db, Profile p) => db.setValue('profile', jsonEncode(p.toJson()));

/// Habits the user switched on (ids); null = all on.
final enabledHabitsProvider = FutureProvider<Set<String>?>((ref) async {
  ref.watch(tickProvider);
  final raw = await ref.watch(databaseProvider).getValue('habits_enabled');
  return raw == null ? null : (jsonDecode(raw) as List).cast<String>().toSet();
});

// ------------------------------------------------------------------ today
class TodayData {
  TodayData({required this.byMeal, required this.eaten, required this.protein, required this.fat,
      required this.carbs, required this.exercises, required this.exerciseNet, required this.bank,
      required this.water});
  final Map<String, List<DiaryEntry>> byMeal;
  final double eaten, protein, fat, carbs, exerciseNet;
  final List<ExerciseLog> exercises;
  final BankState? bank;
  final int water;
}

double _sum(Iterable<DiaryEntry> es, double? Function(DiaryEntry) f) => es.fold(0.0, (a, e) => a + (f(e) ?? 0));

final todayProvider = FutureProvider<TodayData>((ref) async {
  ref.watch(tickProvider);
  final db = ref.watch(databaseProvider);
  final profile = await ref.watch(profileProvider.future);
  final now = DateTime.now();
  final start = AppDatabase.dayOf(now);
  final end = start.add(const Duration(days: 1));
  final today = await db.diaryBetween(start, end);
  final ex = await db.exercisesBetween(start, end);

  BankState? bank;
  if (profile != null) {
    final from = AppDatabase.dayOf(profile.planStart);
    final diary = await db.diaryBetween(from, end);
    final sport = await db.exercisesBetween(from, end);
    final days = <DateTime, (double, double)>{};
    for (final e in diary) {
      final d = AppDatabase.dayOf(e.eatenAt);
      final v = days[d] ?? (0, 0);
      days[d] = (v.$1 + (e.caloriesKcal ?? 0), v.$2);
    }
    for (final e in sport) {
      final d = AppDatabase.dayOf(e.doneAt);
      final v = days[d] ?? (0, 0);
      days[d] = (v.$1, v.$2 + e.kcalNet);
    }
    // a past day with nothing logged is not counted as "ate nothing"
    final list = [for (final e in days.entries) DayEnergy(day: e.key, eaten: e.value.$1, exerciseNet: e.value.$2)];
    if (!days.containsKey(start)) list.add(DayEnergy(day: start, eaten: 0, exerciseNet: 0));
    bank = computeBank(profile, list, now);
  }
  return TodayData(
    byMeal: {for (final m in meals.keys) m: today.where((e) => (e.meal ?? 'snack') == m).toList()},
    eaten: _sum(today, (e) => e.caloriesKcal),
    protein: _sum(today, (e) => e.proteinG),
    fat: _sum(today, (e) => e.fatG),
    carbs: _sum(today, (e) => e.carbohydrateG),
    exercises: ex,
    exerciseNet: ex.fold(0.0, (a, e) => a + e.kcalNet),
    bank: bank,
    water: await db.waterFor(now),
  );
});

// ------------------------------------------------------------------ sport helpers
Future<void> logExercise(AppDatabase db, Activity a, double minutes, double kg) =>
    db.into(db.exerciseLogs).insert(ExerciseLogsCompanion.insert(
        id: '${DateTime.now().microsecondsSinceEpoch}-${a.id}', doneAt: DateTime.now(), activityId: a.id, name: a.name,
        met: a.met, minutes: minutes, weightKg: kg, kcalGross: exerciseGross(a.met, kg, minutes),
        kcalNet: exerciseNet(a.met, kg, minutes)));

Future<void> deleteExercise(AppDatabase db, String id) =>
    (db.delete(db.exerciseLogs)..where((e) => e.id.equals(id))).go();

/// Today's bonus offer: 100 or 150 kcal of extra (net) burn with an easy everyday activity.
/// Changes every day so it doesn't get boring.
({Activity activity, int kcal, int minutes})? bonusOffer(List<Activity> all, double kg, DateTime now) {
  final easy = all.where((a) => a.met >= 3 && a.met <= 5).toList();
  if (easy.isEmpty) return null;
  final doy = now.difference(DateTime(now.year)).inDays;
  final a = easy[doy % easy.length];
  final kcal = doy.isEven ? 100 : 150;
  return (activity: a, kcal: kcal, minutes: minutesForNet(kcal.toDouble(), a.met, kg));
}

/// Consecutive days (ending today, or yesterday if today isn't done yet) where [done] holds.
int streak(DateTime today, bool Function(DateTime day) done) {
  var d = AppDatabase.dayOf(today);
  if (!done(d)) d = d.subtract(const Duration(days: 1));
  var n = 0;
  while (done(d) && n < 3650) {
    n++;
    d = d.subtract(const Duration(days: 1));
  }
  return n;
}

const weekdaysShort = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'];
const monthsUz = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'];
const weekdaysUz = ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'];
String dateUz(DateTime d) => '${weekdaysUz[d.weekday - 1]}, ${d.day}-${monthsUz[d.month - 1]}';

/// Bottom navigation tab (0 Bugun, 1 Mahsulotlar, 2 Suv, 3 Sport, 4 Kamera).
final tabProvider = StateProvider<int>((ref) => 0);
