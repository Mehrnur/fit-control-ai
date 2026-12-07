import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../providers.dart';
import '../common.dart';

/// Food details: nutrients per 100 g, quantity + measure picker, add to diary, favourite.
class FoodDetailScreen extends ConsumerStatefulWidget {
  const FoodDetailScreen({super.key, required this.foodId});
  final String foodId;
  @override
  ConsumerState<FoodDetailScreen> createState() => _FoodDetailScreenState();
}

class _FoodDetailScreenState extends ConsumerState<FoodDetailScreen> {
  Map<String, dynamic>? _food;
  List<Portion> _portions = [];
  String _measure = 'g'; // 'g' or a portion id
  final _qty = TextEditingController(text: '100');
  bool _fav = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final f = await ref.read(repoProvider).detail(widget.foodId);
      final ps = [for (final p in (f['portions'] as List? ?? [])) Portion.fromJson(Map<String, dynamic>.from(p as Map))];
      final def = ps.where((p) => p.isDefault).firstOrNull;
      setState(() {
        _food = f;
        _portions = ps;
        if (def != null) { _measure = def.id; _qty.text = '1'; }
      });
    } catch (e) {
      setState(() => _error = '$e');
    }
  }

  double? get _grams {
    final q = double.tryParse(_qty.text.replaceAll(',', '.'));
    if (q == null || q <= 0) return null;
    try {
      return _measure == 'g' ? q : gramsFor(q, '', _portions, portionId: _measure);
    } on PortionException {
      return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final lang = ref.watch(langProvider);
    if (_error != null) return Scaffold(appBar: AppBar(), body: Center(child: Text(_error!)));
    if (_food == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    final f = FoodSummary.fromJson(_food!);
    final grams = _grams;
    final n = grams == null ? null : scaleNutrients(f, grams);
    final sel = _portions.where((p) => p.id == _measure).firstOrNull;
    return Scaffold(
      appBar: AppBar(title: Text(f.displayName(lang)), actions: [
        IconButton(
          icon: Icon(_fav ? Icons.favorite : Icons.favorite_border),
          onPressed: () async { setState(() => _fav = !_fav); await ref.read(repoProvider).toggleFavorite(_food!, _fav); },
        ),
      ]),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Row(children: [
          QualityBadge(f.dataQuality),
          const SizedBox(width: 8),
          Expanded(child: Text('Manba: ${_food!['source_name'] ?? f.source ?? '—'}', style: Theme.of(context).textTheme.bodySmall)),
        ]),
        if (_food!['offline'] == true) const Text('Offline rejim: lokal ma’lumot', style: TextStyle(color: Colors.orange)),
        const SizedBox(height: 12),
        Text('100 ${f.isLiquid ? 'ml' : 'g'} uchun', style: Theme.of(context).textTheme.titleMedium),
        _row('Kaloriya', fmt(f.caloriesKcal, digits: 0, unit: ' kkal')),
        _row('Oqsil', fmt(f.proteinG, unit: ' g')),
        _row('Yog‘', fmt(f.fatG, unit: ' g')),
        _row('Uglevod', fmt(f.carbohydrateG, unit: ' g')),
        _row('Kletchatka', fmt(f.fiberG, unit: ' g')),
        const Divider(height: 32),
        Row(children: [
          SizedBox(width: 90, child: TextField(controller: _qty, keyboardType: const TextInputType.numberWithOptions(decimal: true),
              onChanged: (_) => setState(() {}), decoration: const InputDecoration(labelText: 'Miqdor'))),
          const SizedBox(width: 12),
          Expanded(
            child: DropdownButton<String>(
              isExpanded: true,
              value: _measure,
              items: [
                const DropdownMenuItem(value: 'g', child: Text('gramm')),
                for (final p in _portions)
                  DropdownMenuItem(value: p.id, child: Text('${p.label(lang)} — ${p.gramsPerOne.toStringAsFixed(0)} g${p.isEstimated ? ' (taxminiy)' : ''}')),
              ],
              onChanged: (v) => setState(() => _measure = v ?? 'g'),
            ),
          ),
        ]),
        const SizedBox(height: 8),
        if (n != null) ...[
          Text('${grams!.toStringAsFixed(0)} g: ${fmt(n['calories_kcal'], digits: 0)} kkal · '
              'O ${fmt(n['protein_g'])} g · Y ${fmt(n['fat_g'])} g · U ${fmt(n['carbohydrate_g'])} g'),
          if (sel?.isEstimated == true) const Text('O‘lchov og‘irligi taxminiy', style: TextStyle(color: Colors.orange)),
        ],
        const SizedBox(height: 16),
        FilledButton.icon(
          icon: const Icon(Icons.add),
          label: const Text('Kundalikka qo‘shish'),
          onPressed: grams == null
              ? null
              : () async {
                  await ref.read(repoProvider).addToDiary(
                      food: _food!, quantity: double.parse(_qty.text.replaceAll(',', '.')),
                      unit: sel?.unit ?? 'g', grams: grams, portionId: sel?.id);
                  if (context.mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Kundalikka qo‘shildi')));
                  }
                },
        ),
        if ((_food!['preparation_variants'] as List?)?.isNotEmpty == true) ...[
          const Divider(height: 32),
          Text('Boshqa tayyorlanish holatlari', style: Theme.of(context).textTheme.titleMedium),
          for (final v in _food!['preparation_variants'] as List)
            ListTile(
              dense: true,
              title: Text((v['name_uz'] ?? v['name_en']) as String),
              trailing: Text('${fmt((v['calories_kcal'] as num?)?.toDouble(), digits: 0)} kkal'),
              onTap: () => Navigator.pushReplacement(context,
                  MaterialPageRoute(builder: (_) => FoodDetailScreen(foodId: v['id'] as String))),
            ),
        ],
      ]),
    );
  }

  Widget _row(String k, String v) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 2),
        child: Row(children: [Expanded(child: Text(k)), Text(v)]),
      );
}
