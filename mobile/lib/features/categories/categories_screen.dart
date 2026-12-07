import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../providers.dart';
import '../search/search_screen.dart';

class CategoriesScreen extends ConsumerWidget {
  const CategoriesScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = ref.watch(langProvider);
    return FutureBuilder(
      future: ref.read(repoProvider).categories(),
      builder: (context, snap) {
        if (snap.hasError) return const Center(child: Text('Kategoriyalarni yuklab bo‘lmadi (internet?)'));
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        return ListView(children: [
          for (final c in snap.data!)
            ListTile(
              title: Text((c['name_$lang'] ?? c['name_en']) as String),
              trailing: Text('${c['food_count']}'),
              onTap: () => Navigator.push(context,
                  MaterialPageRoute(builder: (_) => SearchScreen(category: c['code'] as String))),
            ),
        ]);
      },
    );
  }
}
