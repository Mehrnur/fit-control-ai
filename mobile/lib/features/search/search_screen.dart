import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../providers.dart';
import '../common.dart';
import '../food/food_detail_screen.dart';

/// Search in Uzbek, Russian or English (typos and Cyrillic/Latin both work).
class SearchScreen extends ConsumerStatefulWidget {
  const SearchScreen({super.key, this.category, this.onPick});
  final String? category;
  final void Function(FoodSummary food)? onPick; // used by the recipe builder
  @override
  ConsumerState<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends ConsumerState<SearchScreen> {
  final _q = TextEditingController();
  Timer? _debounce;
  String? _state; // raw | cooked
  List<FoodSummary> _items = [];
  bool _loading = false;

  void _onChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 250), _run);
  }

  Future<void> _run() async {
    if (_q.text.trim().isEmpty) return setState(() => _items = []);
    setState(() => _loading = true);
    final r = await ref.read(repoProvider).search(_q.text, category: widget.category, state: _state);
    if (mounted) setState(() { _items = r; _loading = false; });
  }

  @override
  Widget build(BuildContext context) {
    final lang = ref.watch(langProvider);
    return Scaffold(
      appBar: AppBar(title: Text(widget.category == null ? 'Mahsulot qidirish' : 'Kategoriya')),
      body: Column(children: [
        Padding(
          padding: const EdgeInsets.all(12),
          child: TextField(controller: _q, onChanged: _onChanged, autofocus: true,
              decoration: const InputDecoration(prefixIcon: Icon(Icons.search), hintText: 'Olma / яблоко / apple')),
        ),
        Wrap(spacing: 8, children: [
          for (final s in [null, 'raw', 'cooked'])
            ChoiceChip(label: Text(s == null ? 'Hammasi' : s == 'raw' ? 'Xom' : 'Pishirilgan'), selected: _state == s,
                onSelected: (_) { setState(() => _state = s); _run(); }),
        ]),
        if (_loading) const LinearProgressIndicator(),
        Expanded(
          child: ListView.builder(
            itemCount: _items.length,
            itemBuilder: (_, i) {
              final f = _items[i];
              return ListTile(
                title: Text(f.displayName(lang)),
                subtitle: Text([
                  if (f.preparationState != null) prepUz[f.preparationState] ?? f.preparationState!,
                  if (f.brandName != null) f.brandName!,
                  '${fmt(f.caloriesKcal, digits: 0)} kkal / 100 ${f.isLiquid ? 'ml' : 'g'}',
                ].join(' · ')),
                trailing: QualityBadge(f.dataQuality),
                onTap: () => widget.onPick != null
                    ? widget.onPick!(f)
                    : Navigator.push(context, MaterialPageRoute(builder: (_) => FoodDetailScreen(foodId: f.id))),
              );
            },
          ),
        ),
      ]),
    );
  }
}
