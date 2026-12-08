import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../../app_state.dart';
import '../../core/config.dart';
import '../../providers.dart';
import '../common.dart';
import '../ui.dart';

/// Section 5 — AI kamera. Photo → AI names the foods → matched to our database →
/// the user checks grams → only then saved to the chosen meal.
class AiCameraScreen extends ConsumerStatefulWidget {
  const AiCameraScreen({super.key, this.meal});
  final String? meal;
  @override
  ConsumerState<AiCameraScreen> createState() => _AiCameraScreenState();
}

class _AiCameraScreenState extends ConsumerState<AiCameraScreen> {
  Map<String, dynamic>? _analysis;
  final _selected = <int>{};
  final _grams = <int, TextEditingController>{};
  late String _meal = widget.meal ?? _byHour();
  bool _busy = false;
  String? _error;

  static String _byHour() {
    final h = DateTime.now().hour;
    return h < 11 ? 'breakfast' : h < 16 ? 'lunch' : h < 21 ? 'dinner' : 'snack';
  }

  Future<void> _pick(ImageSource src) async {
    final img = await ImagePicker().pickImage(source: src, maxWidth: 1600, imageQuality: 85);
    if (img == null) return;
    setState(() { _busy = true; _error = null; _analysis = null; });
    try {
      final r = await ref.read(apiProvider).uploadImage('/api/foods/ai-recognition', await img.readAsBytes(), img.name,
          img.mimeType ?? 'image/jpeg');
      final items = (r['items'] as List);
      setState(() {
        _analysis = Map<String, dynamic>.from(r as Map);
        _selected..clear()..addAll(List.generate(items.length, (i) => i));
        _grams..clear()..addAll({for (var i = 0; i < items.length; i++) i: TextEditingController(text: '${items[i]['grams_best']}')});
      });
    } catch (e) {
      setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _confirm() async {
    setState(() => _busy = true);
    try {
      final id = _analysis!['analysis_id'];
      final r = await ref.read(apiProvider).post('/api/foods/ai-recognition/$id/confirm', {
        'meal': _meal,
        'selections': [for (final i in _selected) {'index': i, 'grams': double.tryParse(_grams[i]!.text)}],
      });
      final saved = [for (final e in (r['saved'] as List? ?? [])) Map<String, dynamic>.from(e as Map)];
      await ref.read(repoProvider).mirrorServerEntries(saved, _meal);
      bump(ref);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('${mealsTo[_meal]} qo‘shildi')));
      setState(() => _analysis = null);
      if (widget.meal != null) Navigator.pop(context);
    } catch (e) {
      setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = (_analysis?['items'] as List?) ?? [];
    final body = ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 24), children: [
      if (AppConfig.offlineOnly)
        AppCard(color: AppColors.orangeSoft, border: AppColors.orangeSoft, child: const Text(
            'AI kamera server ulangandan keyin ishlaydi. Hozircha ovqatni nomini yozib qo‘shing.',
            style: TextStyle(color: Color(0xFF5A2C07)))),
      if (AppConfig.offlineOnly) const SizedBox(height: 12),
      AppCard(child: Column(children: [
        const Icon(Icons.photo_camera_outlined, size: 56, color: AppColors.green),
        const SizedBox(height: 8),
        const Text('Taomni suratga oling', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
        const Muted('AI taomni taniydi, siz grammini tekshirasiz'),
        const SizedBox(height: 14),
        Row(children: [
          Expanded(child: FilledButton.icon(icon: const Icon(Icons.photo_camera), label: const Text('Suratga olish'),
              onPressed: _busy || AppConfig.offlineOnly ? null : () => _pick(ImageSource.camera))),
          const SizedBox(width: 10),
          Expanded(child: OutlinedButton.icon(icon: const Icon(Icons.photo), label: const Text('Galereya'),
              style: OutlinedButton.styleFrom(minimumSize: const Size(48, 50)),
              onPressed: _busy || AppConfig.offlineOnly ? null : () => _pick(ImageSource.gallery))),
        ]),
      ])),
      if (_busy) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
      if (_error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_error!, style: const TextStyle(color: Colors.red))),
      for (var i = 0; i < items.length; i++) _itemCard(i, Map<String, dynamic>.from(items[i] as Map)),
      if (items.isNotEmpty) ...[
        const SizedBox(height: 8),
        if (widget.meal == null) Wrap(spacing: 8, runSpacing: 8, children: [
          for (final m in meals.entries) Pill(m.value, selected: _meal == m.key, onTap: () => setState(() => _meal = m.key)),
        ]),
        const SizedBox(height: 8),
        const Muted('AI natijasi taxminiy. Saqlashdan oldin grammini tekshiring.'),
        const SizedBox(height: 8),
        FilledButton(onPressed: _selected.isEmpty || _busy ? null : _confirm, child: Text('${mealsTo[_meal]} qo‘shish')),
      ],
    ]);
    if (widget.meal == null) return Scaffold(appBar: AppBar(title: const Text('AI kamera')), body: body);
    return Scaffold(appBar: AppBar(title: Text('AI kamera · ${meals[widget.meal]}')), body: body);
  }

  Widget _itemCard(int i, Map<String, dynamic> it) => Padding(
        padding: const EdgeInsets.only(top: 10),
        child: AppCard(padding: const EdgeInsets.fromLTRB(4, 8, 12, 8), child: CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          controlAffinity: ListTileControlAffinity.leading,
          value: _selected.contains(i),
          onChanged: (v) => setState(() => v == true ? _selected.add(i) : _selected.remove(i)),
          title: Text((it['matched_name'] ?? it['label_uz'] ?? it['label_en']) as String,
              style: const TextStyle(fontWeight: FontWeight.w700)),
          subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${it['kcal_min']}–${it['kcal_max']} kkal · ishonch ${((it['confidence'] as num) * 100).round()}%'),
            if (it['is_ai_estimate'] == true)
              const Text('Bazada topilmadi — AI taxmini (D)', style: TextStyle(color: AppColors.orange))
            else
              Row(children: [const Text('Bazadan: '), QualityBadge(it['data_quality'] as String?)]),
            const SizedBox(height: 4),
            SizedBox(width: 120, child: TextField(controller: _grams[i], keyboardType: TextInputType.number,
                decoration: const InputDecoration(suffixText: 'g', isDense: true))),
          ]),
        )),
      );
}
