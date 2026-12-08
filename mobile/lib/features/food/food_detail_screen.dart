import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../data/models.dart';
import '../../providers.dart';
import '../common.dart';
import '../ui.dart';
import 'portion_picker.dart';

/// Food page: values per 100 g, favourite, other cooking states, and amount → add to a meal.
class FoodDetailScreen extends ConsumerStatefulWidget {
  const FoodDetailScreen({super.key, required this.foodId});
  final String foodId;
  @override
  ConsumerState<FoodDetailScreen> createState() => _FoodDetailScreenState();
}

class _FoodDetailScreenState extends ConsumerState<FoodDetailScreen> {
  Map<String, dynamic>? _food;
  bool _fav = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final repo = ref.read(repoProvider);
      final f = await repo.detail(widget.foodId);
      final fav = await repo.isFavorite(widget.foodId);
      if (mounted) setState(() { _food = f; _fav = fav; });
    } catch (_) {
      if (mounted) setState(() => _error = 'Mahsulotni ochib bo‘lmadi');
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return Scaffold(appBar: AppBar(), body: Center(child: Text(_error!)));
    if (_food == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    final f = FoodSummary.fromJson(_food!);
    final per = f.isLiquid ? '100 ml' : '100 g';
    final variants = [
      ...?(_food!['variants'] as List?),
      ...?(_food!['preparation_variants'] as List?),
    ].cast<Map>().where((v) => v['id'] != f.id).toList();
    return Scaffold(
      appBar: AppBar(title: const Text('Mahsulot'), actions: [
        IconButton(
          tooltip: _fav ? 'Sevimlilardan olib tashlash' : 'Sevimlilarga qo‘shish',
          icon: Icon(_fav ? Icons.favorite : Icons.favorite_border, color: _fav ? Colors.red : null),
          onPressed: () async {
            setState(() => _fav = !_fav);
            await ref.read(repoProvider).toggleFavorite(_food!, _fav);
            bump(ref);
          },
        ),
      ]),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 32), children: [
        Text(f.displayName('uz'), style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
        if (f.nameRu != null || f.nameEn != f.nameUz) Muted([?f.nameRu, f.nameEn].join(' · ')),
        const SizedBox(height: 8),
        Row(children: [
          QualityBadge(f.dataQuality),
          const SizedBox(width: 8),
          Expanded(child: Muted('Manba: ${_food!['source_name'] ?? f.source ?? '—'}', size: 12)),
        ]),
        const SizedBox(height: 12),
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Muted('$per uchun'),
          const SizedBox(height: 8),
          Row(children: [
            _v(fmt(f.caloriesKcal, digits: 0), 'kkal', AppColors.green),
            _v(fmt(f.proteinG), 'oqsil, g', AppColors.ink),
            _v(fmt(f.fatG), 'yog‘, g', AppColors.ink),
            _v(fmt(f.carbohydrateG), 'uglevod, g', AppColors.ink),
          ]),
          if (f.fiberG != null) Padding(padding: const EdgeInsets.only(top: 8), child: Muted('Kletchatka: ${fmt(f.fiberG)} g')),
        ])),
        const SizedBox(height: 12),
        PortionPicker(foodId: f.id, onAdded: () {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Kundalikka qo‘shildi')));
        }),
        if (variants.isNotEmpty) ...[
          const SizedBox(height: 16),
          const CardTitle('Boshqa turlari'),
          const SizedBox(height: 6),
          for (final v in variants)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text((v['name_uz'] ?? v['name_en']) as String),
              trailing: Text('${fmt((v['calories_kcal'] as num?)?.toDouble(), digits: 0)} kkal'),
              onTap: () => Navigator.pushReplacement(context,
                  MaterialPageRoute(builder: (_) => FoodDetailScreen(foodId: v['id'] as String))),
            ),
        ],
      ]),
    );
  }

  Widget _v(String v, String label, Color c) => Expanded(child: Column(children: [
        Text(v, style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800, color: c)),
        Muted(label, size: 12),
      ]));
}
