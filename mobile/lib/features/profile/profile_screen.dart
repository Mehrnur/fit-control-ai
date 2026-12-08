import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../core/energy.dart';
import '../../providers.dart';
import '../ui.dart';

/// Body data + monthly goal. The app computes the daily norm from it.
class ProfileScreen extends ConsumerStatefulWidget {
  const ProfileScreen({super.key, this.firstRun = false});
  final bool firstRun;
  @override
  ConsumerState<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends ConsumerState<ProfileScreen> {
  Sex _sex = Sex.male;
  final _age = TextEditingController();
  final _height = TextEditingController();
  final _weight = TextEditingController();
  final _goal = TextEditingController(text: '3');
  String _activity = 'light';
  String _direction = 'lose'; // lose | keep | gain
  int _months = 1;
  int _glasses = 6;
  bool _loaded = false;

  @override
  void initState() {
    super.initState();
    Future.microtask(() async {
      final p = await ref.read(profileProvider.future);
      if (p != null && mounted) {
        setState(() {
          _sex = p.sex;
          _age.text = '${p.age}';
          _height.text = n1(p.heightCm);
          _weight.text = n1(p.weightKg);
          _activity = p.activity;
          _direction = p.goalKg < 0 ? 'lose' : p.goalKg > 0 ? 'gain' : 'keep';
          _goal.text = n1(p.goalKg.abs());
          _months = (p.planDays / 30).round().clamp(1, 6);
          _glasses = p.waterGlasses;
        });
      }
      if (mounted) setState(() => _loaded = true);
    });
  }

  double? _num(TextEditingController c) => double.tryParse(c.text.replaceAll(',', '.').trim());

  Profile? get _draft {
    final age = _num(_age), h = _num(_height), w = _num(_weight), g = _num(_goal) ?? 0;
    if (age == null || h == null || w == null || age < 12 || age > 100 || h < 120 || h > 230 || w < 30 || w > 300) return null;
    final goal = _direction == 'keep' ? 0.0 : (_direction == 'lose' ? -g : g);
    return Profile(sex: _sex, age: age.round(), heightCm: h, weightKg: w, activity: _activity, goalKg: goal,
        planDays: _months * 30, planStart: DateTime.now(), waterGlasses: _glasses);
  }

  Future<void> _save() async {
    final p = _draft;
    if (p == null) return;
    final old = await ref.read(profileProvider.future);
    // keep the plan's start date unless the goal itself changed
    final keepStart = old != null && old.goalKg == p.goalKg && old.planDays == p.planDays;
    final toSave = keepStart
        ? Profile(sex: p.sex, age: p.age, heightCm: p.heightCm, weightKg: p.weightKg, activity: p.activity,
            goalKg: p.goalKg, planDays: p.planDays, planStart: old.planStart, waterGlasses: p.waterGlasses)
        : p;
    await saveProfile(ref.read(databaseProvider), toSave);
    bump(ref);
    if (!widget.firstRun && mounted) Navigator.pop(context);
  }

  Widget _field(String label, TextEditingController c, String suffix) => Expanded(
        child: TextField(controller: c, keyboardType: const TextInputType.numberWithOptions(decimal: true),
            onChanged: (_) => setState(() {}), decoration: InputDecoration(labelText: label, suffixText: suffix)),
      );

  @override
  Widget build(BuildContext context) {
    if (!_loaded) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    final p = _draft;
    return Scaffold(
      appBar: AppBar(title: Text(widget.firstRun ? 'Xush kelibsiz!' : 'Profil va maqsad'),
          automaticallyImplyLeading: !widget.firstRun),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 32), children: [
        if (widget.firstRun) const Padding(padding: EdgeInsets.only(bottom: 12),
            child: Muted('Ma’lumotlaringizni kiriting — kunlik normani ilova o‘zi hisoblaydi.', size: 15)),
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const CardTitle('Siz haqingizda'),
          const SizedBox(height: 12),
          SegmentedButton<Sex>(
            segments: const [ButtonSegment(value: Sex.male, label: Text('Erkak')), ButtonSegment(value: Sex.female, label: Text('Ayol'))],
            selected: {_sex}, onSelectionChanged: (s) => setState(() => _sex = s.first)),
          const SizedBox(height: 12),
          Row(children: [_field('Yosh', _age, 'yosh'), const SizedBox(width: 8), _field('Bo‘y', _height, 'sm'),
            const SizedBox(width: 8), _field('Vazn', _weight, 'kg')]),
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            initialValue: _activity, isExpanded: true,
            decoration: const InputDecoration(labelText: 'Faollik darajasi'),
            items: [for (final e in activityLevels.entries) DropdownMenuItem(value: e.key, child: Text(e.value.$1))],
            onChanged: (v) => setState(() => _activity = v ?? _activity)),
        ])),
        const SizedBox(height: 12),
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const CardTitle('Maqsad'),
          const SizedBox(height: 12),
          SegmentedButton<String>(
            segments: const [ButtonSegment(value: 'lose', label: Text('Ozish')), ButtonSegment(value: 'keep', label: Text('Saqlash')),
              ButtonSegment(value: 'gain', label: Text('Vazn olish'))],
            selected: {_direction}, onSelectionChanged: (s) => setState(() => _direction = s.first)),
          if (_direction != 'keep') ...[
            const SizedBox(height: 12),
            Row(children: [
              _field('Necha kg', _goal, 'kg'),
              const SizedBox(width: 8),
              Expanded(child: DropdownButtonFormField<int>(
                initialValue: _months, decoration: const InputDecoration(labelText: 'Muddat'),
                items: [for (final m in [1, 2, 3, 6]) DropdownMenuItem(value: m, child: Text('$m oy'))],
                onChanged: (v) => setState(() => _months = v ?? 1))),
            ]),
          ],
        ])),
        const SizedBox(height: 12),
        AppCard(child: Row(children: [
          const Expanded(child: Text('Kunlik suv maqsadi', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600))),
          IconButton(onPressed: _glasses > 3 ? () => setState(() => _glasses--) : null, icon: const Icon(Icons.remove_circle_outline)),
          Text('$_glasses stakan', style: const TextStyle(fontWeight: FontWeight.w700)),
          IconButton(onPressed: _glasses < 16 ? () => setState(() => _glasses++) : null, icon: const Icon(Icons.add_circle_outline)),
        ])),
        const SizedBox(height: 12),
        if (p != null) AppCard(color: AppColors.greenSoft, border: AppColors.greenSoft, child: Column(
          crossAxisAlignment: CrossAxisAlignment.start, children: [
            const CardTitle('Hisob-kitob'),
            const SizedBox(height: 8),
            Text('Organizm sarfi: ${n0(p.tdee)} kkal/kun', style: const TextStyle(fontSize: 15)),
            if (p.goalKg != 0) ...[
              Text('Kerakli defitsit: ${n0(p.planDeficit.abs())} kkal (${_months * 30} kun)', style: const TextStyle(fontSize: 15)),
              Text('Haftasiga ${n0(p.weeklyDeficitPlan.abs())} · kuniga ${n0(p.dailyDeficitPlan.abs())} kkal', style: const TextStyle(fontSize: 15)),
            ],
            const SizedBox(height: 6),
            Text('Kunlik norma: ${n0(p.dailyNorm)} kkal',
                style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: AppColors.green)),
            if (p.planTooFast) const Padding(padding: EdgeInsets.only(top: 6), child: Text(
                'Bu maqsad juda tez: xavfsiz minimumdan kam yeyish tavsiya etilmaydi. Muddatni uzaytiring yoki kg ni kamaytiring.',
                style: TextStyle(color: AppColors.orange, fontWeight: FontWeight.w600))),
          ])),
        const SizedBox(height: 16),
        FilledButton(onPressed: p == null ? null : _save, child: Text(widget.firstRun ? 'Boshlash' : 'Saqlash')),
        if (p == null) const Padding(padding: EdgeInsets.only(top: 8), child: Muted('Yosh, bo‘y va vaznni to‘g‘ri kiriting')),
      ]),
    );
  }
}
