/// Energy maths for the daily calorie screen, the deficit bank and sport.
/// Pure functions only — unit tested in test/energy_test.dart.
library;

import 'dart:math' as math;

/// 1 kg of body fat ≈ 7 700 kcal (the usual planning figure).
const kcalPerKgFat = 7700.0;

/// MET formula from the Compendium sheet: MET × kg × minutes × 0.0166.
const metMinuteFactor = 0.0166;

enum Sex { male, female }

/// Activity levels used for TDEE = BMR × factor.
const activityLevels = <String, (String, double)>{
  'sedentary': ('Kam harakat (o‘tirib ishlayman)', 1.2),
  'light': ('Yengil faol (haftada 1–3 marta sport)', 1.375),
  'moderate': ('O‘rtacha faol (haftada 3–5 marta)', 1.55),
  'active': ('Faol (haftada 6–7 marta)', 1.725),
  'very_active': ('Juda faol (og‘ir jismoniy ish)', 1.9),
};

class Profile {
  const Profile({
    required this.sex,
    required this.age,
    required this.heightCm,
    required this.weightKg,
    required this.activity,
    required this.goalKg,
    required this.planDays,
    required this.planStart,
    this.waterGlasses = 6,
    this.glassMl = 250,
  });

  final Sex sex;
  final int age;
  final double heightCm, weightKg;
  final String activity;

  /// Negative = lose weight, positive = gain, 0 = keep.
  final double goalKg;
  final int planDays;
  final DateTime planStart;
  final int waterGlasses, glassMl;

  /// Mifflin–St Jeor.
  double get bmr => 10 * weightKg + 6.25 * heightCm - 5 * age + (sex == Sex.male ? 5 : -161);
  double get tdee => bmr * (activityLevels[activity]?.$2 ?? 1.2);

  /// Total deficit the plan needs (positive for weight loss).
  double get planDeficit => -goalKg * kcalPerKgFat;
  double get dailyDeficitPlan => planDeficit / planDays;
  double get weeklyDeficitPlan => dailyDeficitPlan * 7;

  /// Lowest daily intake we will ever suggest.
  double get minIntake => sex == Sex.male ? 1500 : 1200;

  double get dailyNorm => math.max(minIntake, tdee - dailyDeficitPlan);

  /// True when the goal asks for less than the safe minimum intake.
  bool get planTooFast => tdee - dailyDeficitPlan < minIntake;

  int dayIndex(DateTime d) => _day(d).difference(_day(planStart)).inDays;

  Map<String, Object> toJson() => {
        'sex': sex.name, 'age': age, 'heightCm': heightCm, 'weightKg': weightKg, 'activity': activity,
        'goalKg': goalKg, 'planDays': planDays, 'planStart': planStart.toIso8601String(),
        'waterGlasses': waterGlasses, 'glassMl': glassMl,
      };

  factory Profile.fromJson(Map<String, dynamic> j) => Profile(
        sex: j['sex'] == 'female' ? Sex.female : Sex.male,
        age: (j['age'] as num).toInt(),
        heightCm: (j['heightCm'] as num).toDouble(),
        weightKg: (j['weightKg'] as num).toDouble(),
        activity: j['activity'] as String,
        goalKg: (j['goalKg'] as num).toDouble(),
        planDays: (j['planDays'] as num).toInt(),
        planStart: DateTime.parse(j['planStart'] as String),
        waterGlasses: (j['waterGlasses'] as num?)?.toInt() ?? 6,
        glassMl: (j['glassMl'] as num?)?.toInt() ?? 250,
      );

  Profile copyWith({int? waterGlasses}) => Profile(
      sex: sex, age: age, heightCm: heightCm, weightKg: weightKg, activity: activity, goalKg: goalKg,
      planDays: planDays, planStart: planStart, waterGlasses: waterGlasses ?? this.waterGlasses, glassMl: glassMl);
}

DateTime _day(DateTime d) => DateTime(d.year, d.month, d.day);

/// Total kcal burned by an activity (what the sheet's formula gives).
double exerciseGross(double met, double kg, double minutes) => met * kg * minutes * metMinuteFactor;

/// Extra kcal beyond resting — this is what goes into the bank (resting is already in the daily norm).
double exerciseNet(double met, double kg, double minutes) => math.max(0, met - 1) * kg * minutes * metMinuteFactor;

/// Minutes of an activity needed for [kcal] of extra (net) burn.
int minutesForNet(double kcal, double met, double kg) =>
    met <= 1 ? 0 : (kcal / ((met - 1) * kg * metMinuteFactor)).round();

/// One day in the bank.
class DayEnergy {
  const DayEnergy({required this.day, required this.eaten, required this.exerciseNet});
  final DateTime day;
  final double eaten, exerciseNet;
}

class BankState {
  BankState({
    required this.todayDeficit,
    required this.weekDeficit,
    required this.weekPlan,
    required this.periodDeficit,
    required this.periodPlan,
    required this.daysLeft,
    required this.todayNorm,
  });

  /// Today's running deficit (TDEE + sport − eaten so far); not yet in the bank.
  final double todayDeficit;
  final double weekDeficit, weekPlan, periodDeficit, periodPlan;
  final int daysLeft;

  /// Suggested intake for today, adjusted so the period goal is still reachable.
  final double todayNorm;

  double get progress => periodPlan <= 0 ? 0 : (periodDeficit / periodPlan).clamp(0, 1).toDouble();
}

/// Bank = Σ (TDEE + extra sport − eaten) over the plan's finished days (before [today]).
/// Today is still open: its running deficit is returned separately and banked tomorrow.
BankState computeBank(Profile p, List<DayEnergy> days, DateTime today) {
  final t = p.dayIndex(today);
  final weekStart = (t ~/ 7) * 7;
  double period = 0, week = 0, todayDef = 0;
  for (final d in days) {
    final i = p.dayIndex(d.day);
    if (i < 0 || i > t || i >= p.planDays) continue;
    final def = p.tdee + d.exerciseNet - d.eaten;
    if (i == t) {
      todayDef = def; // still open: shown separately, banked when the day ends
      continue;
    }
    period += def;
    if (i >= weekStart) week += def;
  }
  final daysLeft = math.max(1, p.planDays - t);
  final neededToday = (p.planDeficit - period) / daysLeft;
  final norm = (p.tdee - neededToday).clamp(p.minIntake, p.tdee + 500).toDouble();
  return BankState(
    todayDeficit: todayDef,
    weekDeficit: week,
    weekPlan: p.weeklyDeficitPlan,
    periodDeficit: period,
    periodPlan: p.planDeficit,
    daysLeft: daysLeft - 1,
    todayNorm: norm,
  );
}
