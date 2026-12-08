import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../core/energy.dart';
import '../../providers.dart';
import '../profile/profile_screen.dart';
import '../ui.dart';
import 'meal_screen.dart';

/// Section 1 — Kunlik kkal: today's norm, what's eaten, the deficit bank and the four meals.
class TodayScreen extends ConsumerWidget {
  const TodayScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(profileProvider).value;
    final today = ref.watch(todayProvider);
    final now = DateTime.now();
    return Scaffold(
      appBar: AppBar(
        toolbarHeight: 72,
        title: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Muted(dateUz(now)),
          const Text('Bugun'),
        ]),
        actions: [
          Padding(padding: const EdgeInsets.only(right: 12), child: IconButton.filledTonal(
            tooltip: 'Profil va sozlamalar', icon: const Icon(Icons.person_outline),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ProfileScreen())),
          )),
        ],
      ),
      body: today.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Xatolik: $e')),
        data: (d) => ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 24), children: [
          if (profile != null) _RingCard(profile: profile, data: d),
          const SizedBox(height: 12),
          if (profile != null && d.bank != null) _BankCard(profile: profile, bank: d.bank!, data: d),
          const SizedBox(height: 12),
          for (final m in meals.keys) ...[
            _MealCard(meal: m, data: d),
            const SizedBox(height: 10),
          ],
          _WaterMini(glasses: d.water, goal: profile?.waterGlasses ?? 6),
        ]),
      ),
    );
  }
}

class _RingCard extends StatelessWidget {
  const _RingCard({required this.profile, required this.data});
  final Profile profile;
  final TodayData data;

  @override
  Widget build(BuildContext context) {
    final norm = data.bank?.todayNorm ?? profile.dailyNorm;
    final left = norm - data.eaten;
    final total = data.protein * 4 + data.fat * 9 + data.carbs * 4;
    double share(double kcal) => total <= 0 ? 0 : kcal / total;
    return AppCard(child: Column(children: [
      Row(children: [
        SizedBox(width: 132, height: 132, child: CustomPaint(
          painter: _Ring(norm <= 0 ? 0 : data.eaten / norm, over: left < 0),
          child: Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
            Text(n0(left.abs()), style: TextStyle(fontSize: 28, fontWeight: FontWeight.w800,
                color: left < 0 ? AppColors.orange : AppColors.ink)),
            Muted(left < 0 ? 'kkal ortiqcha' : 'kkal qoldi', size: 12),
          ])),
        )),
        const SizedBox(width: 16),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          _kv('Bugungi norma', '${n0(norm)} kkal'),
          _kv('Yeyildi', '${n0(data.eaten)} kkal'),
          _kv('Sport (bankka)', '+${n0(data.exerciseNet)} kkal'),
        ])),
      ]),
      const SizedBox(height: 14),
      Row(children: [
        _macro('Oqsil', data.protein, share(data.protein * 4), AppColors.green),
        const SizedBox(width: 10),
        _macro('Yog‘', data.fat, share(data.fat * 9), AppColors.orange),
        const SizedBox(width: 10),
        _macro('Uglevod', data.carbs, share(data.carbs * 4), AppColors.blue),
      ]),
    ]));
  }

  Widget _kv(String k, String v) => Padding(padding: const EdgeInsets.symmetric(vertical: 3), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        Muted(k, size: 12),
        Text(v, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
      ]));

  Widget _macro(String name, double g, double share, Color c) => Expanded(child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        Muted(name, size: 12),
        Text('${n0(g)} g', style: const TextStyle(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        Bar(share, color: c, height: 6),
      ]));
}

class _Ring extends CustomPainter {
  _Ring(this.value, {this.over = false});
  final double value;
  final bool over;
  @override
  void paint(Canvas canvas, Size size) {
    final r = Rect.fromLTWH(7, 7, size.width - 14, size.height - 14);
    final bg = Paint()..color = AppColors.track..style = PaintingStyle.stroke..strokeWidth = 14;
    final fg = Paint()
      ..color = over ? AppColors.orange : AppColors.green
      ..style = PaintingStyle.stroke
      ..strokeWidth = 14
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(r, 0, 2 * math.pi, false, bg);
    canvas.drawArc(r, -math.pi / 2, 2 * math.pi * value.clamp(0, 1), false, fg);
  }

  @override
  bool shouldRepaint(_Ring old) => old.value != value || old.over != over;
}

class _BankCard extends ConsumerWidget {
  const _BankCard({required this.profile, required this.bank, required this.data});
  final Profile profile;
  final BankState bank;
  final TodayData data;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final acts = ref.watch(activitiesProvider).value;
    final offer = acts == null ? null : bonusOffer(acts, profile.weightKg, DateTime.now());
    final losing = profile.goalKg < 0;
    final doneOffer = offer != null && data.exercises.any((e) => e.activityId == offer.activity.id);
    return AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      CardTitle('Defitsit banki', trailing: Muted('${bank.daysLeft} kun qoldi')),
      const SizedBox(height: 8),
      if (losing) ...[
        Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          Text(n0(bank.periodDeficit), style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: AppColors.green)),
          const SizedBox(width: 6),
          Padding(padding: const EdgeInsets.only(bottom: 4), child: Muted('/ ${n0(bank.periodPlan)} kkal')),
        ]),
        const SizedBox(height: 6),
        Bar(bank.progress),
        const SizedBox(height: 10),
        Row(children: [
          Expanded(child: _small('Bu hafta', '${n0(bank.weekDeficit)} / ${n0(bank.weekPlan)}')),
          Expanded(child: _small('Bugun (kech bankka tushadi)', n0(bank.todayDeficit))),
        ]),
        const SizedBox(height: 4),
        Muted('≈ ${n1(bank.periodDeficit / kcalPerKgFat)} kg yog‘ ga teng', size: 12),
      ] else
        const Muted('Maqsad: vaznni saqlash yoki oshirish. Bank faqat ozishda yuritiladi.'),
      if (offer != null && !doneOffer) ...[
        const SizedBox(height: 12),
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(color: AppColors.greenSoft, borderRadius: BorderRadius.circular(14)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Bonus taklif: +${offer.kcal} kkal defitsit', style: const TextStyle(fontWeight: FontWeight.w800, color: AppColors.green)),
            const SizedBox(height: 4),
            Text('${offer.activity.name} — ${offer.minutes} daqiqa'),
            const SizedBox(height: 8),
            Row(children: [
              FilledButton(onPressed: () async {
                await logExercise(ref.read(databaseProvider), offer.activity, offer.minutes.toDouble(), profile.weightKg);
                bump(ref);
              }, child: const Text('Bajardim')),
              const SizedBox(width: 8),
              TextButton(onPressed: () => ref.read(tabProvider.notifier).state = 3, child: const Text('Boshqa sport')),
            ]),
          ]),
        ),
      ],
    ]));
  }

  Widget _small(String k, String v) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Muted(k, size: 12),
        Text('$v kkal', style: const TextStyle(fontWeight: FontWeight.w700)),
      ]);
}

class _MealCard extends StatelessWidget {
  const _MealCard({required this.meal, required this.data});
  final String meal;
  final TodayData data;

  static const _icons = {
    'breakfast': Icons.free_breakfast_outlined,
    'lunch': Icons.lunch_dining_outlined,
    'dinner': Icons.dinner_dining_outlined,
    'snack': Icons.apple,
  };

  @override
  Widget build(BuildContext context) {
    final es = data.byMeal[meal] ?? [];
    final kcal = es.fold<double>(0, (a, e) => a + (e.caloriesKcal ?? 0));
    return Material(
      color: Colors.white,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20), side: const BorderSide(color: AppColors.line)),
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => MealScreen(meal: meal))),
        child: Padding(padding: const EdgeInsets.all(14), child: Row(children: [
          Container(width: 44, height: 44,
              decoration: BoxDecoration(color: AppColors.greenSoft, borderRadius: BorderRadius.circular(12)),
              child: Icon(_icons[meal], color: AppColors.green)),
          const SizedBox(width: 12),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(meals[meal]!, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
            Muted(es.isEmpty ? 'Hali hech narsa qo‘shilmagan' : es.map((e) => e.foodName).join(', '), size: 12),
          ])),
          const SizedBox(width: 8),
          if (es.isNotEmpty) Text('${n0(kcal)} kkal', style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(width: 6),
          const Icon(Icons.add_circle, color: AppColors.green, size: 30),
        ])),
      ),
    );
  }
}

class _WaterMini extends ConsumerWidget {
  const _WaterMini({required this.glasses, required this.goal});
  final int glasses, goal;
  @override
  Widget build(BuildContext context, WidgetRef ref) => Material(
        color: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20), side: const BorderSide(color: AppColors.line)),
        child: InkWell(
          borderRadius: BorderRadius.circular(20),
          onTap: () => ref.read(tabProvider.notifier).state = 2,
          child: Padding(padding: const EdgeInsets.all(14), child: Row(children: [
            const Icon(Icons.water_drop, color: AppColors.blue),
            const SizedBox(width: 10),
            Expanded(child: Text('Suv: $glasses / $goal stakan', style: const TextStyle(fontWeight: FontWeight.w700))),
            SizedBox(width: 90, child: Bar(goal == 0 ? 0 : glasses / goal, color: AppColors.blue)),
          ])),
        ),
      );
}
