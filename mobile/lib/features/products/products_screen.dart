import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../data/models.dart';
import '../../providers.dart';
import '../food/food_detail_screen.dart';
import '../ui.dart';

/// Section 2 — Mahsulotlar: search in 3 languages, favourites, recent, categories, own foods.
class ProductsScreen extends ConsumerStatefulWidget {
  const ProductsScreen({super.key});
  @override
  ConsumerState<ProductsScreen> createState() => _ProductsScreenState();
}

class _ProductsScreenState extends ConsumerState<ProductsScreen> {
  final _q = TextEditingController();
  Timer? _debounce;
  String _tab = 'all'; // all | fav | recent | mine
  List<FoodSummary>? _results;
  bool _loading = false;

  void _onChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 250), _run);
  }

  Future<void> _run() async {
    final q = _q.text.trim();
    if (q.isEmpty) return setState(() => _results = null);
    setState(() => _loading = true);
    final r = await ref.read(repoProvider).search(q);
    if (mounted) setState(() { _results = r; _loading = false; });
  }

  @override
  void dispose() {
    _debounce?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    ref.watch(tickProvider);
    final repo = ref.read(repoProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Mahsulotlar')),
      floatingActionButton: FloatingActionButton.extended(
        icon: const Icon(Icons.add), label: const Text('O‘z mahsulotim'),
        onPressed: () => showModalBottomSheet(context: context, isScrollControlled: true, showDragHandle: true,
            builder: (_) => const _OwnFoodSheet()),
      ),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 96), children: [
        TextField(controller: _q, onChanged: _onChanged,
            decoration: InputDecoration(prefixIcon: const Icon(Icons.search), hintText: 'olma / яблоко / apple',
                suffixIcon: _q.text.isEmpty ? null : IconButton(icon: const Icon(Icons.close), tooltip: 'Tozalash',
                    onPressed: () { _q.clear(); setState(() => _results = null); }))),
        const SizedBox(height: 10),
        if (_results == null) ...[
          Wrap(spacing: 8, runSpacing: 8, children: [
            Pill('Kategoriyalar', selected: _tab == 'all', onTap: () => setState(() => _tab = 'all')),
            Pill('Sevimlilar', selected: _tab == 'fav', onTap: () => setState(() => _tab = 'fav')),
            Pill('Oxirgilar', selected: _tab == 'recent', onTap: () => setState(() => _tab = 'recent')),
            Pill('Meniki', selected: _tab == 'mine', onTap: () => setState(() => _tab = 'mine')),
          ]),
          const SizedBox(height: 12),
          if (_tab == 'all')
            const _CategoryGrid()
          else
            _FutureList(
              key: ValueKey('$_tab${ref.watch(tickProvider)}'),
              load: switch (_tab) { 'fav' => repo.favorites, 'recent' => repo.recent, _ => repo.userFoods },
              empty: switch (_tab) {
                'fav' => 'Mahsulot sahifasidagi ♡ ni bosing — shu yerda chiqadi.',
                'recent' => 'Kundalikka qo‘shgan mahsulotlaringiz shu yerda chiqadi.',
                _ => 'O‘zingiz qo‘shgan mahsulotlar shu yerda. Pastdagi tugmani bosing.',
              },
            ),
        ] else ...[
          if (_loading) const LinearProgressIndicator(),
          if (!_loading && _results!.isEmpty)
            const Padding(padding: EdgeInsets.all(16), child: Muted('Topilmadi. Boshqacha yozib ko‘ring yoki o‘zingiz qo‘shing.', size: 14)),
          for (final f in _results!) FoodTile(f),
        ],
      ]),
    );
  }
}

class FoodTile extends StatelessWidget {
  const FoodTile(this.f, {super.key});
  final FoodSummary f;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Material(
          color: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14), side: const BorderSide(color: AppColors.line)),
          child: InkWell(
            borderRadius: BorderRadius.circular(14),
            onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => FoodDetailScreen(foodId: f.id))),
            child: Padding(padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12), child: Row(children: [
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(f.displayName('uz'), style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
                if (f.nameRu != null) Muted(f.nameRu!, size: 12),
              ])),
              Muted(f.caloriesKcal == null ? '—' : '${n0(f.caloriesKcal!)} kkal', size: 14),
              const Icon(Icons.chevron_right, color: AppColors.muted),
            ])),
          ),
        ),
      );
}

class _FutureList extends StatelessWidget {
  const _FutureList({super.key, required this.load, required this.empty});
  final Future<List<FoodSummary>> Function() load;
  final String empty;
  @override
  Widget build(BuildContext context) => FutureBuilder(
        future: load(),
        builder: (_, s) {
          if (!s.hasData) return const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()));
          if (s.data!.isEmpty) return Padding(padding: const EdgeInsets.all(16), child: Muted(empty, size: 14));
          return Column(children: [for (final f in s.data!) FoodTile(f)]);
        },
      );
}

const _catIcons = <String, IconData>{
  'fruits': Icons.apple, 'vegetables': Icons.eco, 'meat': Icons.set_meal, 'poultry': Icons.egg_alt,
  'fish': Icons.phishing, 'seafood': Icons.set_meal, 'dairy': Icons.local_drink, 'eggs': Icons.egg,
  'grains': Icons.grass, 'bread': Icons.bakery_dining, 'legumes': Icons.spa, 'nuts': Icons.park,
  'oils': Icons.water_drop, 'drinks': Icons.local_cafe, 'sweets': Icons.cake, 'spices': Icons.local_florist,
  'uzbek_foods': Icons.ramen_dining, 'international_foods': Icons.public, 'packaged_products': Icons.inventory_2,
  'fast_food': Icons.fastfood,
};

class _CategoryGrid extends ConsumerWidget {
  const _CategoryGrid();
  @override
  Widget build(BuildContext context, WidgetRef ref) => FutureBuilder(
        future: ref.read(repoProvider).categories(),
        builder: (context, s) {
          if (s.hasError) return const Muted('Kategoriyalarni yuklab bo‘lmadi');
          if (!s.hasData) return const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()));
          final cats = s.data!;
          return GridView.count(
            crossAxisCount: 2, shrinkWrap: true, physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 10, crossAxisSpacing: 10, childAspectRatio: 2.3,
            children: [
              for (final c in cats)
                Material(
                  color: Colors.white,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: const BorderSide(color: AppColors.line)),
                  child: InkWell(
                    borderRadius: BorderRadius.circular(16),
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => _CategoryScreen(
                        code: c['code'] as String, title: (c['name_uz'] ?? c['name_en']) as String))),
                    child: Padding(padding: const EdgeInsets.all(12), child: Row(children: [
                      Icon(_catIcons[c['code']] ?? Icons.restaurant, color: AppColors.green),
                      const SizedBox(width: 10),
                      Expanded(child: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text((c['name_uz'] ?? c['name_en']) as String, maxLines: 1, overflow: TextOverflow.ellipsis,
                            style: const TextStyle(fontWeight: FontWeight.w700)),
                        Muted('${c['food_count'] ?? ''} ta', size: 12),
                      ])),
                    ])),
                  ),
                ),
            ],
          );
        },
      );
}

class _CategoryScreen extends ConsumerWidget {
  const _CategoryScreen({required this.code, required this.title});
  final String code, title;
  @override
  Widget build(BuildContext context, WidgetRef ref) => Scaffold(
        appBar: AppBar(title: Text(title)),
        body: FutureBuilder(
          future: ref.read(repoProvider).inCategory(code),
          builder: (_, s) {
            if (!s.hasData) return const Center(child: CircularProgressIndicator());
            if (s.data!.isEmpty) return const Center(child: Muted('Bu kategoriyada hozircha mahsulot yo‘q'));
            return ListView(padding: const EdgeInsets.all(16), children: [for (final f in s.data!) FoodTile(f)]);
          },
        ),
      );
}

/// "O‘z mahsulotim": name + values per 100 g from the label. Stored on this phone only.
class _OwnFoodSheet extends ConsumerStatefulWidget {
  const _OwnFoodSheet();
  @override
  ConsumerState<_OwnFoodSheet> createState() => _OwnFoodSheetState();
}

class _OwnFoodSheetState extends ConsumerState<_OwnFoodSheet> {
  final _name = TextEditingController();
  final _kcal = TextEditingController();
  final _p = TextEditingController();
  final _f = TextEditingController();
  final _c = TextEditingController();
  bool _liquid = false;

  double? _num(TextEditingController c) => double.tryParse(c.text.replaceAll(',', '.').trim());

  @override
  Widget build(BuildContext context) {
    final kcal = _num(_kcal);
    final ok = _name.text.trim().length >= 2 && kcal != null && kcal >= 0 && kcal <= 900;
    Widget field(TextEditingController c, String label) => Expanded(child: TextField(controller: c,
        onChanged: (_) => setState(() {}), keyboardType: const TextInputType.numberWithOptions(decimal: true),
        decoration: InputDecoration(labelText: label)));
    return Padding(
      padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + MediaQuery.of(context).viewInsets.bottom),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('O‘z mahsulotimni qo‘shish', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
        const Muted('Qadoqdagi yorliqdan 100 g (yoki 100 ml) uchun qiymatlarni yozing.'),
        const SizedBox(height: 12),
        TextField(controller: _name, onChanged: (_) => setState(() {}),
            decoration: const InputDecoration(labelText: 'Nomi (masalan: Uy pishiriq)')),
        const SizedBox(height: 10),
        Row(children: [field(_kcal, 'Kkal *'), const SizedBox(width: 8), field(_p, 'Oqsil, g')]),
        const SizedBox(height: 10),
        Row(children: [field(_f, 'Yog‘, g'), const SizedBox(width: 8), field(_c, 'Uglevod, g')]),
        SwitchListTile(contentPadding: EdgeInsets.zero, value: _liquid, onChanged: (v) => setState(() => _liquid = v),
            title: const Text('Ichimlik (100 ml uchun)')),
        SizedBox(width: double.infinity, child: FilledButton(
          onPressed: !ok ? null : () async {
            await ref.read(repoProvider).addUserFood(name: _name.text.trim(), kcal: kcal, protein: _num(_p),
                fat: _num(_f), carbs: _num(_c), liquid: _liquid);
            bump(ref);
            if (context.mounted) {
              Navigator.pop(context);
              ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Mahsulot qo‘shildi ("Meniki" bo‘limida)')));
            }
          },
          child: const Text('Saqlash'),
        )),
      ]),
    );
  }
}
