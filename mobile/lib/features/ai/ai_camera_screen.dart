import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../../providers.dart';
import '../common.dart';

/// Photo → AI identifies foods → matched to our database → user edits/confirms →
/// only then saved to the diary.
class AiCameraScreen extends ConsumerStatefulWidget {
  const AiCameraScreen({super.key});
  @override
  ConsumerState<AiCameraScreen> createState() => _AiCameraScreenState();
}

class _AiCameraScreenState extends ConsumerState<AiCameraScreen> {
  Map<String, dynamic>? _analysis;
  final _selected = <int>{};
  final _grams = <int, TextEditingController>{};
  bool _busy = false;
  String? _error;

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
    final id = _analysis!['analysis_id'];
    await ref.read(apiProvider).post('/api/foods/ai-recognition/$id/confirm', {
      'selections': [for (final i in _selected) {'index': i, 'grams': double.tryParse(_grams[i]!.text)}],
    });
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Tasdiqlandi va kundalikka saqlandi')));
      setState(() => _analysis = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = (_analysis?['items'] as List?) ?? [];
    return ListView(padding: const EdgeInsets.all(16), children: [
      Row(children: [
        Expanded(child: FilledButton.icon(icon: const Icon(Icons.photo_camera), label: const Text('Suratga olish'),
            onPressed: _busy ? null : () => _pick(ImageSource.camera))),
        const SizedBox(width: 12),
        Expanded(child: OutlinedButton.icon(icon: const Icon(Icons.photo), label: const Text('Galereya'),
            onPressed: _busy ? null : () => _pick(ImageSource.gallery))),
      ]),
      if (_busy) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
      if (_error != null) Text(_error!, style: const TextStyle(color: Colors.red)),
      for (var i = 0; i < items.length; i++) _itemCard(i, Map<String, dynamic>.from(items[i] as Map)),
      if (items.isNotEmpty) ...[
        const Text('AI natijasi taxminiy. Saqlashdan oldin tekshiring.', style: TextStyle(color: Colors.orange)),
        FilledButton(onPressed: _selected.isEmpty ? null : _confirm, child: const Text('Tasdiqlash va saqlash')),
      ],
    ]);
  }

  Widget _itemCard(int i, Map<String, dynamic> it) => Card(
        child: CheckboxListTile(
          value: _selected.contains(i),
          onChanged: (v) => setState(() => v == true ? _selected.add(i) : _selected.remove(i)),
          title: Text((it['matched_name'] ?? it['label_uz'] ?? it['label_en']) as String),
          subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${it['kcal_min']}–${it['kcal_max']} kkal · ishonch ${((it['confidence'] as num) * 100).round()}%'),
            if (it['is_ai_estimate'] == true)
              const Text('Bazada topilmadi — AI taxmini (D)', style: TextStyle(color: Colors.red))
            else
              Row(children: [const Text('Bazadan: '), QualityBadge(it['data_quality'] as String?)]),
            SizedBox(width: 120, child: TextField(controller: _grams[i], keyboardType: TextInputType.number,
                decoration: const InputDecoration(suffixText: 'g', isDense: true))),
          ]),
        ),
      );
}
