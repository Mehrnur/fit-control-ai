import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../data/models.dart';
import '../../providers.dart';
import '../common.dart';
import '../search/search_screen.dart';

/// Build your own recipe: ingredients (weight as used), final cooked weight, servings.
/// Calculation happens on the server (POST /api/recipes/calculate) from official ingredient data.
class RecipeBuilderScreen extends ConsumerStatefulWidget {
  const RecipeBuilderScreen({super.key});
  @override
  ConsumerState<RecipeBuilderScreen> createState() => _RecipeBuilderScreenState();
}

class _Ing {
  _Ing(this.food);
  final FoodSummary food;
  final grams = TextEditingController(text: '100');
  double retention = 1.0;
}

class _RecipeBuilderScreenState extends ConsumerState<RecipeBuilderScreen> {
  final _name = TextEditingController();
  final _finalWeight = TextEditingController();
  final _servings = TextEditingController(text: '4');
  final _ings = <_Ing>[];
  Map<String, dynamic>? _result;
  String? _error;

  Map<String, dynamic> _body() => {
        'name_uz': _name.text.isEmpty ? 'Mening retseptim' : _name.text,
        'ingredients': [
          for (final i in _ings)
            {'food_id': i.food.id, 'weight_g': double.tryParse(i.grams.text) ?? 0, 'retention_factor': i.retention}
        ],
        'final_weight_g': double.tryParse(_finalWeight.text),
        'servings': double.tryParse(_servings.text),
      };

  Future<void> _calc({bool save = false}) async {
    setState(() => _error = null);
    try {
      final api = ref.read(apiProvider);
      final r = save ? (await api.post('/api/recipes', _body()))['result'] : await api.post('/api/recipes/calculate', _body());
      setState(() => _result = Map<String, dynamic>.from(r as Map));
      if (save && mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Retsept saqlandi')));
    } catch (e) {
      setState(() => _error = '$e');
    }
  }

  @override
  Widget build(BuildContext context) {
    final per100 = _result?['per_100g'] as Map?;
    final perServing = _result?['per_serving'] as Map?;
    return Scaffold(
      appBar: AppBar(title: const Text('Retsept yaratish')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        TextField(controller: _name, decoration: const InputDecoration(labelText: 'Taom nomi')),
        const SizedBox(height: 12),
        for (final i in _ings)
          Row(children: [
            Expanded(child: Text(i.food.displayName('uz'))),
            SizedBox(width: 80, child: TextField(controller: i.grams, keyboardType: TextInputType.number,
                decoration: const InputDecoration(suffixText: 'g'))),
            if (i.food.category == 'oils')
              Tooltip(
                message: 'Yog‘ning qancha qismi taomda qoladi',
                child: DropdownButton<double>(value: i.retention, items: const [
                  DropdownMenuItem(value: 1.0, child: Text('100%')),
                  DropdownMenuItem(value: 0.8, child: Text('80%')),
                  DropdownMenuItem(value: 0.6, child: Text('60%')),
                  DropdownMenuItem(value: 0.4, child: Text('40%')),
                ], onChanged: (v) => setState(() => i.retention = v ?? 1)),
              ),
            IconButton(icon: const Icon(Icons.close), onPressed: () => setState(() => _ings.remove(i))),
          ]),
        TextButton.icon(
          icon: const Icon(Icons.add),
          label: const Text('Ingredient qo‘shish'),
          onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (ctx) => SearchScreen(onPick: (f) {
                setState(() => _ings.add(_Ing(f)));
                Navigator.pop(ctx);
              }))),
        ),
        TextField(controller: _finalWeight, keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: 'Tayyor taom vazni (g) — tarozida tortib kiriting')),
        TextField(controller: _servings, keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: 'Porsiyalar soni')),
        const SizedBox(height: 12),
        Row(children: [
          OutlinedButton(onPressed: _ings.isEmpty ? null : _calc, child: const Text('Hisoblash')),
          const SizedBox(width: 12),
          FilledButton(onPressed: _ings.isEmpty ? null : () => _calc(save: true), child: const Text('Saqlash')),
        ]),
        if (_error != null) Text(_error!, style: const TextStyle(color: Colors.red)),
        if (per100 != null) ...[
          const Divider(height: 32),
          Text('100 g: ${fmt((per100['calories_kcal'] as num?)?.toDouble(), digits: 0)} kkal · '
              'O ${fmt((per100['protein_g'] as num?)?.toDouble())} · Y ${fmt((per100['fat_g'] as num?)?.toDouble())} · '
              'U ${fmt((per100['carbohydrate_g'] as num?)?.toDouble())}'),
          if (perServing != null)
            Text('1 porsiya (${_result!['serving_weight_g']} g): ${fmt((perServing['calories_kcal'] as num?)?.toDouble(), digits: 0)} kkal'),
          if (_result!['is_estimated'] == true) const Text('Natija taxminiy', style: TextStyle(color: Colors.orange)),
          for (final w in (_result!['warnings'] as List? ?? [])) Text('• $w', style: Theme.of(context).textTheme.bodySmall),
        ],
      ]),
    );
  }
}
