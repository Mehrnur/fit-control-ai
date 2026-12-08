import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../data/models.dart';
import '../../providers.dart';
import '../ui.dart';

/// Choose an amount (grams or one of the food's own measures) and add it to a meal.
/// Never assumes 100 g for a measure the food doesn't define.
class PortionPicker extends ConsumerStatefulWidget {
  const PortionPicker({super.key, required this.foodId, this.meal, this.onAdded});
  final String foodId;

  /// Fixed meal (meal screen) or null to show a meal chooser (food page).
  final String? meal;
  final VoidCallback? onAdded;
  @override
  ConsumerState<PortionPicker> createState() => _PortionPickerState();
}

class _PortionPickerState extends ConsumerState<PortionPicker> {
  Map<String, dynamic>? _food;
  List<Portion> _portions = [];
  String _measure = 'g';
  final _qty = TextEditingController(text: '100');
  late String _meal = widget.meal ?? _mealByHour();
  String? _error;

  static String _mealByHour() {
    final h = DateTime.now().hour;
    return h < 11 ? 'breakfast' : h < 16 ? 'lunch' : h < 21 ? 'dinner' : 'snack';
  }

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(PortionPicker old) {
    super.didUpdateWidget(old);
    if (old.foodId != widget.foodId) _load();
  }

  Future<void> _load() async {
    setState(() { _food = null; _error = null; });
    try {
      final f = await ref.read(repoProvider).detail(widget.foodId);
      final ps = [for (final p in (f['portions'] as List? ?? [])) Portion.fromJson(Map<String, dynamic>.from(p as Map))]
        ..removeWhere((p) => p.unit == 'g');
      // household measures first: dona, piyola, kosa, qoshiq...
      ps.sort((a, b) => (b.isDefault ? 1 : 0) - (a.isDefault ? 1 : 0));
      final first = ps.where((p) => p.unit == 'piece' || p.isDefault).firstOrNull;
      if (!mounted) return;
      setState(() {
        _food = f;
        _portions = ps.take(6).toList();
        _measure = first?.id ?? 'g';
        _qty.text = first == null ? '100' : '1';
      });
    } catch (e) {
      if (mounted) setState(() => _error = 'Mahsulotni ochib bo‘lmadi');
    }
  }

  double? get _amount {
    final q = double.tryParse(_qty.text.replaceAll(',', '.').trim());
    return q == null || q <= 0 || q > 5000 ? null : q;
  }

  double? get _grams {
    final q = _amount;
    if (q == null) return null;
    if (_measure == 'g') return q;
    final p = _portions.where((p) => p.id == _measure).firstOrNull;
    return p == null ? null : p.gramsPerOne * q;
  }

  Future<void> _add() async {
    final g = _grams, q = _amount;
    if (g == null || q == null || _food == null) return;
    final sel = _portions.where((p) => p.id == _measure).firstOrNull;
    await ref.read(repoProvider).addToDiary(food: _food!, quantity: q, unit: sel?.unit ?? 'g', grams: g,
        meal: _meal, portionId: sel?.id);
    bump(ref);
    widget.onAdded?.call();
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return AppCard(child: Text(_error!));
    if (_food == null) return const AppCard(child: Center(child: CircularProgressIndicator()));
    final f = FoodSummary.fromJson(_food!);
    final g = _grams;
    final n = g == null ? null : scaleNutrients(f, g);
    String v(String k, {bool zeroDigits = false}) {
      final x = n?[k];
      return x == null ? '—' : (zeroDigits ? n0(x) : n1(x));
    }
    final sel = _portions.where((p) => p.id == _measure).firstOrNull;
    return AppCard(border: AppColors.green, child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Muted('Miqdorini kiriting'),
      const SizedBox(height: 4),
      Text(f.displayName('uz'), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
      const SizedBox(height: 10),
      Wrap(spacing: 8, runSpacing: 8, children: [
        Pill('Gramm', selected: _measure == 'g', onTap: () => setState(() { _measure = 'g'; _qty.text = '100'; })),
        for (final p in _portions)
          Pill('${p.label('uz')} (${n0(p.gramsPerOne)} g)', selected: _measure == p.id,
              onTap: () => setState(() { _measure = p.id; _qty.text = '1'; })),
      ]),
      const SizedBox(height: 12),
      Row(children: [
        SizedBox(width: 120, child: TextField(controller: _qty, onChanged: (_) => setState(() {}),
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700))),
        const SizedBox(width: 12),
        Expanded(child: Muted(_measure == 'g' ? 'gramm' : '× ${sel?.label('uz') ?? ''} = ${g == null ? '—' : n0(g)} g', size: 15)),
      ]),
      if (sel?.isEstimated == true) const Padding(padding: EdgeInsets.only(top: 4),
          child: Text('Bu o‘lchov og‘irligi taxminiy', style: TextStyle(color: AppColors.orange, fontSize: 13))),
      const SizedBox(height: 12),
      Container(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 6),
        decoration: BoxDecoration(color: AppColors.bg, borderRadius: BorderRadius.circular(14)),
        child: Row(children: [
          _nut(v('calories_kcal', zeroDigits: true), 'kkal', AppColors.green),
          _nut(v('protein_g'), 'oqsil, g', AppColors.ink),
          _nut(v('fat_g'), 'yog‘, g', AppColors.ink),
          _nut(v('carbohydrate_g'), 'uglevod, g', AppColors.ink),
        ]),
      ),
      if (widget.meal == null) ...[
        const SizedBox(height: 12),
        Wrap(spacing: 8, runSpacing: 8, children: [
          for (final m in meals.entries) Pill(m.value, selected: _meal == m.key, onTap: () => setState(() => _meal = m.key)),
        ]),
      ],
      const SizedBox(height: 12),
      SizedBox(width: double.infinity, child: FilledButton(
          onPressed: g == null ? null : _add, child: Text('${mealsTo[_meal]} qo‘shish'))),
    ]));
  }

  Widget _nut(String v, String label, Color c) => Expanded(child: Column(children: [
        Text(v, style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800, color: c)),
        Muted(label, size: 12),
      ]));
}
