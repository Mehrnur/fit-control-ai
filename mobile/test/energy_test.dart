import 'package:fit_control/core/energy.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final start = DateTime(2026, 12, 1);
  final p = Profile(sex: Sex.male, age: 30, heightCm: 178, weightKg: 80, activity: 'moderate',
      goalKg: -3, planDays: 30, planStart: start);

  test('BMR, TDEE and plan', () {
    expect(p.bmr, closeAs(10 * 80 + 6.25 * 178 - 150 + 5));
    expect(p.tdee, closeAs(p.bmr * 1.55));
    expect(p.planDeficit, 23100);
    expect(p.dailyDeficitPlan, 770);
    expect(p.weeklyDeficitPlan, 5390);
    expect(p.dailyNorm, closeAs(p.tdee - 770));
  });

  test('sport: gross shown, net banked (the agreed rule)', () {
    expect(exerciseGross(4.8, 80, 30).round(), 191);
    expect(exerciseNet(4.8, 80, 30).round(), 151);
    expect(minutesForNet(300, 4.8, 80), 59);
    expect(minutesForNet(300, 8.5, 80), 30);
    expect(minutesForNet(300, 1.0, 80), 0);
  });

  test('bank: finished days only, today separate, norm adapts', () {
    final today = DateTime(2026, 12, 4, 15);
    final days = [
      DayEnergy(day: DateTime(2026, 12, 1), eaten: p.tdee - 800, exerciseNet: 0),
      DayEnergy(day: DateTime(2026, 12, 2), eaten: p.tdee - 700, exerciseNet: 100),
      DayEnergy(day: DateTime(2026, 12, 3), eaten: p.tdee + 200, exerciseNet: 0), // over-ate
      DayEnergy(day: DateTime(2026, 12, 4), eaten: 500, exerciseNet: 0),
      DayEnergy(day: DateTime(2026, 11, 30), eaten: 0, exerciseNet: 0), // before plan: ignored
    ];
    final b = computeBank(p, days, today);
    expect(b.periodDeficit, closeAs(800 + 800 - 200));
    expect(b.weekDeficit, closeAs(1400));
    expect(b.todayDeficit, closeAs(p.tdee - 500));
    expect(b.daysLeft, 26);
    // 23100 − 1400 left over 27 days → a bit more than the 770 plan
    expect(b.todayNorm, closeAs(p.tdee - (23100 - 1400) / 27));
    expect(b.progress, closeAs(1400 / 23100));
  });

  test('never suggests eating below the safe minimum', () {
    final fast = Profile(sex: Sex.female, age: 30, heightCm: 160, weightKg: 60, activity: 'sedentary',
        goalKg: -8, planDays: 30, planStart: start);
    expect(fast.planTooFast, isTrue);
    expect(fast.dailyNorm, 1200);
  });
}

Matcher closeAs(num v) => closeTo(v, 0.01);
