import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../core/energy.dart';
import '../../core/reminders.dart';
import '../../data/local/database.dart';
import '../../providers.dart';
import '../ui.dart';

class _HabitDays {
  _HabitDays(this.today, this.counts);
  final Set<String> today;
  final Map<DateTime, int> counts;
}

final _habitDaysProvider = FutureProvider<_HabitDays>((ref) async {
  ref.watch(tickProvider);
  final db = ref.watch(databaseProvider);
  final now = DateTime.now();
  return _HabitDays(await db.habitsFor(now), await db.habitCounts(now.subtract(const Duration(days: 400)), now));
});

final habitRemindersProvider = FutureProvider<bool>((ref) async {
  ref.watch(tickProvider);
  return await ref.watch(databaseProvider).getValue('habit_reminders') != '0';
});

/// Re-plan habit reminders from the current settings.
Future<void> rescheduleHabits(AppDatabase db, HabitBook book) async {
  final on = await db.getValue('habit_reminders') != '0';
  final raw = await db.getValue('habits_enabled');
  final enabled = raw == null ? null : (jsonDecode(raw) as List).cast<String>().toSet();
  await Reminders.instance.scheduleHabits([
    if (on)
      for (final h in book.daily)
        if (h.time != null && (enabled == null || enabled.contains(h.id))) (id: h.id, name: h.name, time: h.time!)
  ]);
}

/// Section 4 — Sport va odatlar.
class SportScreen extends ConsumerStatefulWidget {
  const SportScreen({super.key});
  @override
  ConsumerState<SportScreen> createState() => _SportScreenState();
}

class _SportScreenState extends ConsumerState<SportScreen> {
  int _target = 150;
  final _custom = TextEditingController();

  @override
  Widget build(BuildContext context) {
    final profile = ref.watch(profileProvider).value;
    final kg = profile?.weightKg ?? 70;
    final acts = ref.watch(activitiesProvider).value ?? [];
    final book = ref.watch(habitBookProvider).value;
    final enabled = ref.watch(enabledHabitsProvider).value;
    final days = ref.watch(_habitDaysProvider).value;
    final today = ref.watch(todayProvider).value;
    final habits = [for (final h in book?.daily ?? <Habit>[]) if (enabled == null || enabled.contains(h.id)) h];
    final doneToday = days?.today ?? {};
    final doneCount = habits.where((h) => doneToday.contains(h.id)).length;
    final need = (habits.length / 2).ceil();
    final s = days == null ? 0 : streak(DateTime.now(), (d) => (days.counts[d] ?? 0) >= need && need > 0);
    final db = ref.read(databaseProvider);
    final options = (acts.where((a) => a.met >= 3).toList()..sort((a, b) => a.met.compareTo(b.met)));

    return Scaffold(
      appBar: AppBar(title: const Text('Sport va odatlar')),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 24), children: [
        // ---------------------------------------------------------------- habits
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          CardTitle('Bugungi odatlar', trailing: IconButton(
            tooltip: 'Odatlar sozlamalari', icon: const Icon(Icons.tune),
            onPressed: book == null ? null : () => showModalBottomSheet(context: context, isScrollControlled: true,
                showDragHandle: true, builder: (_) => _HabitSettings(book: book)),
          )),
          Row(children: [
            Text('$doneCount / ${habits.length}', style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: AppColors.green)),
            const SizedBox(width: 10),
            Expanded(child: Bar(habits.isEmpty ? 0 : doneCount / habits.length)),
            const SizedBox(width: 10),
            const Icon(Icons.local_fire_department, color: AppColors.orange, size: 20),
            Text(' $s kun', style: const TextStyle(fontWeight: FontWeight.w700)),
          ]),
          const SizedBox(height: 4),
          for (final h in habits)
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              value: doneToday.contains(h.id),
              onChanged: (v) async {
                await db.setHabit(DateTime.now(), h.id, v ?? false);
                bump(ref);
              },
              title: Text(h.name, style: TextStyle(fontSize: 14,
                  decoration: doneToday.contains(h.id) ? TextDecoration.lineThrough : null,
                  color: doneToday.contains(h.id) ? AppColors.muted : AppColors.ink)),
              secondary: h.time == null ? null : Muted(h.time!),
            ),
          if (book != null) Muted(book.source, size: 11),
        ])),
        const SizedBox(height: 12),
        // ---------------------------------------------------------------- burn target
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const CardTitle('Necha kkal yoqmoqchisiz?'),
          const Muted('Bankka qo‘shimcha defitsit sifatida tushadi'),
          const SizedBox(height: 10),
          Wrap(spacing: 8, runSpacing: 8, crossAxisAlignment: WrapCrossAlignment.center, children: [
            for (final k in [100, 150, 200, 300])
              Pill('$k', selected: _target == k && _custom.text.isEmpty, onTap: () => setState(() { _target = k; _custom.clear(); })),
            SizedBox(width: 110, child: TextField(controller: _custom, keyboardType: TextInputType.number,
                decoration: const InputDecoration(hintText: 'boshqa', isDense: true),
                onChanged: (v) => setState(() => _target = int.tryParse(v) ?? _target))),
          ]),
          const SizedBox(height: 8),
          for (final a in options.take(10))
            _activityRow(a, minutesForNet(_target.toDouble(), a.met, kg), kg),
          TextButton(onPressed: () => _pickActivity(context, options, kg), child: Text('Barcha ${options.length} ta faoliyat')),
        ])),
        const SizedBox(height: 12),
        // ---------------------------------------------------------------- today's sport
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          CardTitle('Bugungi sport', trailing: FilledButton.tonalIcon(
              onPressed: () => _logDialog(context, options.isEmpty ? null : options.first, 30, kg, options),
              icon: const Icon(Icons.add), label: const Text('Qo‘shish'))),
          if (today == null || today.exercises.isEmpty)
            const Padding(padding: EdgeInsets.only(top: 8), child: Muted('Hali sport qo‘shilmagan'))
          else
            for (final e in today.exercises)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(e.name, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                subtitle: Text('${n0(e.minutes)} daq · ${n0(e.kcalGross)} kkal yoqildi · bankka +${n0(e.kcalNet)}'),
                trailing: IconButton(tooltip: 'O‘chirish', icon: const Icon(Icons.close), onPressed: () async {
                  await deleteExercise(db, e.id);
                  bump(ref);
                }),
              ),
          const SizedBox(height: 4),
          const Muted('Formula: MET × vazn × daqiqa × 0,0166. Bankka tinch holatdagi sarf ayirilib tushadi.', size: 11),
        ])),
        if (book != null) ...[
          const SizedBox(height: 12),
          AppCard(color: AppColors.orangeSoft, border: AppColors.orangeSoft, child: Column(
            crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Ovqatdan keyin', style: TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF5A2C07))),
              const SizedBox(height: 4),
              for (final t in book.afterMeal) Text('• $t', style: const TextStyle(color: Color(0xFF5A2C07), height: 1.4)),
            ])),
        ],
      ]),
    );
  }

  Widget _activityRow(Activity a, int minutes, double kg) => InkWell(
        onTap: () => _logDialog(context, a, minutes, kg, null),
        borderRadius: BorderRadius.circular(10),
        child: Padding(padding: const EdgeInsets.symmetric(vertical: 8), child: Row(children: [
          Expanded(child: Text(a.name, style: const TextStyle(fontSize: 14))),
          const SizedBox(width: 8),
          Text('$minutes daq', style: const TextStyle(fontWeight: FontWeight.w800, color: AppColors.green)),
        ])),
      );

  void _pickActivity(BuildContext context, List<Activity> all, double kg) => showModalBottomSheet(
        context: context, isScrollControlled: true, showDragHandle: true,
        builder: (c) => DraggableScrollableSheet(expand: false, initialChildSize: 0.8, builder: (_, sc) => ListView(
          controller: sc, padding: const EdgeInsets.symmetric(horizontal: 16),
          children: [
            Text('$_target kkal uchun', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
            for (final a in all)
              ListTile(contentPadding: EdgeInsets.zero, title: Text(a.name), subtitle: Text('MET ${n1(a.met)}'),
                  trailing: Text('${minutesForNet(_target.toDouble(), a.met, kg)} daq',
                      style: const TextStyle(fontWeight: FontWeight.w800, color: AppColors.green)),
                  onTap: () { Navigator.pop(c); _logDialog(context, a, minutesForNet(_target.toDouble(), a.met, kg), kg, null); }),
          ],
        )),
      );

  Future<void> _logDialog(BuildContext context, Activity? initial, int minutes, double kg, List<Activity>? choose) async {
    if (initial == null) return;
    var act = initial;
    final ctrl = TextEditingController(text: '$minutes');
    final ok = await showDialog<bool>(context: context, builder: (c) => StatefulBuilder(builder: (c, set) {
      final m = double.tryParse(ctrl.text.replaceAll(',', '.')) ?? 0;
      return AlertDialog(
        title: const Text('Sportni qo‘shish'),
        content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (choose != null)
            DropdownButton<Activity>(isExpanded: true, value: act,
                items: [for (final a in choose) DropdownMenuItem(value: a, child: Text(a.name, overflow: TextOverflow.ellipsis))],
                onChanged: (a) => set(() => act = a ?? act))
          else
            Text(act.name, style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          TextField(controller: ctrl, keyboardType: TextInputType.number, onChanged: (_) => set(() {}),
              decoration: const InputDecoration(labelText: 'Daqiqa')),
          const SizedBox(height: 10),
          Text('${n0(exerciseGross(act.met, kg, m))} kkal yoqiladi', style: const TextStyle(fontWeight: FontWeight.w800)),
          Muted('Bankka: +${n0(exerciseNet(act.met, kg, m))} kkal', size: 13),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Bekor')),
          FilledButton(onPressed: m <= 0 || m > 600 ? null : () => Navigator.pop(c, true), child: const Text('Bajardim')),
        ],
      );
    }));
    final m = double.tryParse(ctrl.text.replaceAll(',', '.')) ?? 0;
    if (ok == true && m > 0) {
      await logExercise(ref.read(databaseProvider), act, m, kg);
      bump(ref);
    }
  }
}

class _HabitSettings extends ConsumerWidget {
  const _HabitSettings({required this.book});
  final HabitBook book;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final enabled = ref.watch(enabledHabitsProvider).value ?? {for (final h in book.daily) h.id};
    final reminders = ref.watch(habitRemindersProvider).value ?? true;
    final db = ref.read(databaseProvider);
    return DraggableScrollableSheet(expand: false, initialChildSize: 0.85, builder: (_, sc) => ListView(
      controller: sc, padding: const EdgeInsets.symmetric(horizontal: 16),
      children: [
        const Text('Odatlarni tanlang', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
        SwitchListTile(contentPadding: EdgeInsets.zero, value: reminders,
            title: const Text('Vaqti bor odatlarni eslatish'),
            onChanged: (v) async {
              await db.setValue('habit_reminders', v ? '1' : '0');
              if (v) await Reminders.instance.requestPermission();
              await rescheduleHabits(db, book);
              bump(ref);
            }),
        const Divider(),
        for (final h in book.daily)
          CheckboxListTile(contentPadding: EdgeInsets.zero, value: enabled.contains(h.id),
              title: Text(h.name, style: const TextStyle(fontSize: 14)),
              subtitle: h.time == null ? null : Text('eslatma: ${h.time}'),
              onChanged: (v) async {
                final next = {...enabled};
                v == true ? next.add(h.id) : next.remove(h.id);
                await db.setValue('habits_enabled', jsonEncode(next.toList()));
                await rescheduleHabits(db, book);
                bump(ref);
              }),
      ],
    ));
  }
}
