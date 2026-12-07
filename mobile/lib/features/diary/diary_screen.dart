import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../providers.dart';
import '../common.dart';
import '../food/food_detail_screen.dart';

/// Today's diary (works offline), favourites and previously eaten foods for quick re-adding.
class DiaryScreen extends ConsumerStatefulWidget {
  const DiaryScreen({super.key});
  @override
  ConsumerState<DiaryScreen> createState() => _DiaryScreenState();
}

class _DiaryScreenState extends ConsumerState<DiaryScreen> {
  @override
  Widget build(BuildContext context) {
    final db = ref.watch(databaseProvider);
    return DefaultTabController(
      length: 3,
      child: Column(children: [
        const TabBar(tabs: [Tab(text: 'Bugun'), Tab(text: 'Sevimlilar'), Tab(text: 'Oldingilar')]),
        Expanded(
          child: TabBarView(children: [
            FutureBuilder(
              future: db.diaryForDay(DateTime.now()),
              builder: (_, s) {
                final items = s.data ?? [];
                final kcal = items.fold<double>(0, (a, e) => a + (e.caloriesKcal ?? 0));
                return RefreshIndicator(
                  onRefresh: () async { await ref.read(repoProvider).syncDiary(); setState(() {}); },
                  child: ListView(children: [
                    ListTile(title: Text('Jami: ${kcal.toStringAsFixed(0)} kkal')),
                    for (final e in items)
                      ListTile(
                        title: Text(e.foodName),
                        subtitle: Text('${e.quantity} ${e.unit} · ${e.grams.toStringAsFixed(0)} g'),
                        trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                          Text('${fmt(e.caloriesKcal, digits: 0)} kkal'),
                          if (!e.synced) const Icon(Icons.cloud_off, size: 16),
                        ]),
                      ),
                  ]),
                );
              },
            ),
            _foodList(db.favorites()),
            _foodList(db.recent()),
          ]),
        ),
      ]),
    );
  }

  Widget _foodList(Future<List<dynamic>> future) => FutureBuilder(
        future: future,
        builder: (context, s) => ListView(children: [
          for (final f in s.data ?? [])
            ListTile(
              title: Text((f.nameUz ?? f.nameEn) as String),
              trailing: Text('${fmt(f.caloriesKcal as double?, digits: 0)} kkal/100 g'),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => FoodDetailScreen(foodId: f.id as String))),
            ),
        ]),
      );
}
