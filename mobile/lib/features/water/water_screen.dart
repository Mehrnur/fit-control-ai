import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../core/reminders.dart';
import '../../data/local/database.dart';
import '../../providers.dart';
import '../ui.dart';

final _waterWeekProvider = FutureProvider<Map<DateTime, int>>((ref) async {
  ref.watch(tickProvider);
  final now = DateTime.now();
  return ref.watch(databaseProvider).waterRange(now.subtract(const Duration(days: 400)), now);
});

final waterRemindersProvider = FutureProvider<bool>((ref) async {
  ref.watch(tickProvider);
  return await ref.watch(databaseProvider).getValue('water_reminders') != '0';
});

/// Section 3 — Suv: tap a glass to fill it, streak, last 7 days, reminders.
class WaterScreen extends ConsumerWidget {
  const WaterScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(profileProvider).value;
    final goal = profile?.waterGlasses ?? 6;
    final ml = profile?.glassMl ?? 250;
    final hist = ref.watch(_waterWeekProvider).value ?? {};
    final today = AppDatabase.dayOf(DateTime.now());
    final glasses = hist[today] ?? 0;
    final remindersOn = ref.watch(waterRemindersProvider).value ?? true;
    final db = ref.read(databaseProvider);
    final s = streak(today, (d) => (hist[d] ?? 0) >= goal);

    Future<void> set(int n) async {
      await db.setWater(today, n.clamp(0, 20));
      bump(ref);
    }

    return Scaffold(
      appBar: AppBar(title: const Text('Suv')),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 24), children: [
        AppCard(child: Column(children: [
          Text('$glasses / $goal', style: const TextStyle(fontSize: 40, fontWeight: FontWeight.w800, color: AppColors.blue)),
          Muted('stakan · ${n0(glasses * ml)} / ${n0(goal * ml)} ml', size: 14),
          const SizedBox(height: 16),
          Wrap(alignment: WrapAlignment.center, spacing: 12, runSpacing: 12, children: [
            for (var i = 0; i < goal; i++)
              _Glass(full: i < glasses, onTap: () => set(i < glasses && i == glasses - 1 ? i : i + 1), index: i + 1),
          ]),
          const SizedBox(height: 16),
          Row(children: [
            Expanded(child: OutlinedButton.icon(onPressed: glasses == 0 ? null : () => set(glasses - 1),
                icon: const Icon(Icons.remove), label: const Text('Bittasini olish'))),
            const SizedBox(width: 10),
            Expanded(child: FilledButton.icon(onPressed: () => set(glasses + 1),
                style: FilledButton.styleFrom(backgroundColor: AppColors.blue),
                icon: const Icon(Icons.add), label: Text('+1 stakan ($ml ml)'))),
          ]),
          if (glasses >= goal) const Padding(padding: EdgeInsets.only(top: 12),
              child: Text('Bugungi maqsad bajarildi!', style: TextStyle(fontWeight: FontWeight.w700, color: AppColors.green))),
        ])),
        const SizedBox(height: 12),
        AppCard(child: Row(children: [
          const Icon(Icons.local_fire_department, color: AppColors.orange, size: 32),
          const SizedBox(width: 10),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('$s kun ketma-ket', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
            const Muted('maqsad to‘liq bajarilgan kunlar'),
          ])),
        ])),
        const SizedBox(height: 12),
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const CardTitle('Oxirgi 7 kun'),
          const SizedBox(height: 12),
          SizedBox(height: 120, child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
            for (var k = 6; k >= 0; k--) _day(today.subtract(Duration(days: k)), hist, goal),
          ])),
        ])),
        const SizedBox(height: 12),
        AppCard(padding: const EdgeInsets.fromLTRB(16, 4, 8, 4), child: SwitchListTile(
          contentPadding: EdgeInsets.zero,
          value: remindersOn,
          title: const Text('Eslatmalar', style: TextStyle(fontWeight: FontWeight.w700)),
          subtitle: const Text('09:00 dan 21:00 gacha har 2 soatda'),
          onChanged: (v) async {
            await db.setValue('water_reminders', v ? '1' : '0');
            if (v) await Reminders.instance.requestPermission();
            await Reminders.instance.scheduleWater(on: v);
            bump(ref);
          },
        )),
      ]),
    );
  }

  Widget _day(DateTime d, Map<DateTime, int> hist, int goal) {
    final n = hist[d] ?? 0;
    final h = goal == 0 ? 0.0 : (n / goal).clamp(0.0, 1.0);
    return Expanded(child: Column(mainAxisAlignment: MainAxisAlignment.end, children: [
      Muted('$n', size: 11),
      const SizedBox(height: 2),
      Container(height: 4 + 70 * h, margin: const EdgeInsets.symmetric(horizontal: 6),
          decoration: BoxDecoration(color: n >= goal ? AppColors.blue : AppColors.blueSoft, borderRadius: BorderRadius.circular(6))),
      const SizedBox(height: 4),
      Muted(weekdaysShort[d.weekday - 1], size: 12),
    ]));
  }
}

class _Glass extends StatelessWidget {
  const _Glass({required this.full, required this.onTap, required this.index});
  final bool full;
  final VoidCallback onTap;
  final int index;
  @override
  Widget build(BuildContext context) => Semantics(
        button: true,
        label: '$index-stakan${full ? ', ichilgan' : ''}',
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(12),
          child: Container(
            width: 56, height: 72,
            decoration: BoxDecoration(
              color: full ? AppColors.blue : Colors.white,
              border: Border.all(color: AppColors.blue, width: 2),
              borderRadius: const BorderRadius.vertical(top: Radius.circular(6), bottom: Radius.circular(14)),
            ),
            child: Icon(full ? Icons.water_drop : Icons.add, color: full ? Colors.white : AppColors.blue),
          ),
        ),
      );
}
