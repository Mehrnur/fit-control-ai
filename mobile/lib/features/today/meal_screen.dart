import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../data/models.dart';
import '../../providers.dart';
import '../ai/ai_camera_screen.dart';
import '../food/portion_picker.dart';
import '../ui.dart';

/// One meal: what's been added today, search by name, pick amount → kcal is calculated.
class MealScreen extends ConsumerStatefulWidget {
  const MealScreen({super.key, required this.meal});
  final String meal;
  @override
  ConsumerState<MealScreen> createState() => _MealScreenState();
}

class _MealScreenState extends ConsumerState<MealScreen> {
  final _q = TextEditingController();
  Timer? _debounce;
  List<FoodSummary> _results = [];
  String? _picked;
  bool _searching = false;

  void _onChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 250), _run);
  }

  Future<void> _run() async {
    final q = _q.text.trim();
    if (q.isEmpty) return setState(() => _results = []);
    setState(() => _searching = true);
    final r = await ref.read(repoProvider).search(q);
    if (mounted) setState(() { _results = r.take(8).toList(); _searching = false; });
  }

  @override
  void dispose() {
    _debounce?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final today = ref.watch(todayProvider).value;
    final entries = today?.byMeal[widget.meal] ?? [];
    final total = entries.fold<double>(0, (a, e) => a + (e.caloriesKcal ?? 0));
    final book = ref.watch(habitBookProvider).value;
    return Scaffold(
      appBar: AppBar(title: Text(meals[widget.meal]!), actions: [
        Padding(padding: const EdgeInsets.only(right: 8), child: IconButton.filled(
          tooltip: 'Rasmga olib qo‘shish', icon: const Icon(Icons.photo_camera_outlined),
          onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => AiCameraScreen(meal: widget.meal))),
        )),
      ]),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 32), children: [
        Muted('Jami: ${n0(total)} kkal', size: 14),
        const SizedBox(height: 12),
        if (entries.isNotEmpty) ...[
          AppCard(padding: const EdgeInsets.fromLTRB(16, 12, 4, 4), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Muted('Qo‘shilganlar'),
            for (final e in entries)
              Row(children: [
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(e.foodName, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
                  Muted(e.unit == 'g' ? '${n0(e.grams)} g' : '${n1(e.quantity)} × ${e.unit} · ${n0(e.grams)} g', size: 12),
                ])),
                Text('${n0(e.caloriesKcal ?? 0)} kkal', style: const TextStyle(fontWeight: FontWeight.w700)),
                IconButton(tooltip: 'O‘chirish', icon: const Icon(Icons.close, size: 20, color: AppColors.muted), onPressed: () async {
                  await ref.read(repoProvider).deleteDiary(e.id);
                  bump(ref);
                }),
              ]),
          ])),
          const SizedBox(height: 12),
        ],
        AppCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Muted('Mahsulot nomini yozing'),
          const SizedBox(height: 6),
          TextField(controller: _q, onChanged: _onChanged, autofocus: entries.isEmpty,
              decoration: const InputDecoration(prefixIcon: Icon(Icons.search), hintText: 'masalan: olma, tuxum, non')),
          if (_searching) const Padding(padding: EdgeInsets.only(top: 8), child: LinearProgressIndicator()),
          for (final f in _results)
            Padding(padding: const EdgeInsets.only(top: 8), child: Material(
              color: f.id == _picked ? AppColors.greenSoft : Colors.white,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12),
                  side: BorderSide(color: f.id == _picked ? AppColors.green : AppColors.line, width: f.id == _picked ? 2 : 1)),
              child: InkWell(borderRadius: BorderRadius.circular(12), onTap: () => setState(() => _picked = f.id),
                child: ConstrainedBox(constraints: const BoxConstraints(minHeight: 48), child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                  child: Row(children: [
                    Expanded(child: Text(f.displayName('uz'), style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600))),
                    Muted(f.caloriesKcal == null ? '—' : '${n1(f.caloriesKcal!)} kkal / 100 g'),
                  ]),
                ))),
            )),
          if (!_searching && _q.text.trim().isNotEmpty && _results.isEmpty)
            const Padding(padding: EdgeInsets.only(top: 8), child: Muted('Topilmadi. Boshqacha yozib ko‘ring.', size: 14)),
        ])),
        if (_picked != null) ...[
          const SizedBox(height: 12),
          PortionPicker(foodId: _picked!, meal: widget.meal, onAdded: () {
            setState(() { _picked = null; _results = []; _q.clear(); });
            ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('${mealsTo[widget.meal]} qo‘shildi')));
          }),
        ],
        if (book != null) ...[
          const SizedBox(height: 12),
          AppCard(color: AppColors.orangeSoft, border: AppColors.orangeSoft, child: Column(
            crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Ovqatdan oldin', style: TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF5A2C07))),
              const SizedBox(height: 4),
              for (final t in book.beforeMeal.take(4)) Text('• $t', style: const TextStyle(color: Color(0xFF5A2C07), height: 1.4)),
              const SizedBox(height: 8),
              const Text('Ovqat vaqtida', style: TextStyle(fontWeight: FontWeight.w700, color: Color(0xFF5A2C07))),
              const SizedBox(height: 4),
              for (final t in book.duringMeal.take(3)) Text('• $t', style: const TextStyle(color: Color(0xFF5A2C07), height: 1.4)),
              const SizedBox(height: 6),
              Text(book.source, style: const TextStyle(fontSize: 11, color: Color(0xFF7A4A22))),
            ])),
        ],
      ]),
    );
  }
}
