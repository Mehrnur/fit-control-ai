import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'app_state.dart';
import 'core/config.dart';
import 'core/reminders.dart';
import 'features/ai/ai_camera_screen.dart';
import 'features/auth/login_screen.dart';
import 'features/products/products_screen.dart';
import 'features/profile/profile_screen.dart';
import 'features/sport/sport_screen.dart';
import 'features/today/today_screen.dart';
import 'features/ui.dart';
import 'features/water/water_screen.dart';
import 'providers.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (!AppConfig.offlineOnly) {
    await Supabase.initialize(url: AppConfig.supabaseUrl, publishableKey: AppConfig.supabaseAnonKey);
  }
  runApp(const ProviderScope(child: FitControlApp()));
}

class FitControlApp extends StatelessWidget {
  const FitControlApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Fit Control AI',
        debugShowCheckedModeBanner: false,
        theme: appTheme(),
        home: AppConfig.offlineOnly ? const StartGate() : StreamBuilder<AuthState>(
          stream: Supabase.instance.client.auth.onAuthStateChange,
          builder: (_, _) =>
              Supabase.instance.client.auth.currentSession == null ? const LoginScreen() : const StartGate(),
        ),
      );
}

/// First launch → profile (height, weight, goal); afterwards → the 5 sections.
class StartGate extends ConsumerWidget {
  const StartGate({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) => ref.watch(profileProvider).when(
        loading: () => const Scaffold(body: Center(child: CircularProgressIndicator())),
        error: (e, _) => Scaffold(body: Center(child: Text('Xatolik: $e'))),
        data: (p) => p == null ? const ProfileScreen(firstRun: true) : const HomeShell(),
      );
}

class HomeShell extends ConsumerStatefulWidget {
  const HomeShell({super.key});
  @override
  ConsumerState<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends ConsumerState<HomeShell> {
  @override
  void initState() {
    super.initState();
    Future.microtask(() async {
      final repo = ref.read(repoProvider);
      final db = ref.read(databaseProvider);
      try { await repo.loadBundledPackIfEmpty(); } catch (_) {}
      bump(ref);
      // reminders: ask once, then (re)plan from saved settings
      try {
        await Reminders.instance.init();
        if (await db.getValue('notif_asked') == null) {
          await Reminders.instance.requestPermission();
          await db.setValue('notif_asked', '1');
        }
        await Reminders.instance.scheduleWater(on: await db.getValue('water_reminders') != '0');
        await rescheduleHabits(db, await ref.read(habitBookProvider.future));
      } catch (_) {}
      if (AppConfig.offlineOnly) return;
      try { await repo.syncOfflinePack(); } catch (_) {}
      try { await repo.syncDiary(); } catch (_) {}
    });
  }

  static const _pages = [TodayScreen(), ProductsScreen(), WaterScreen(), SportScreen(), AiCameraScreen()];

  @override
  Widget build(BuildContext context) {
    final tab = ref.watch(tabProvider);
    return Scaffold(
      body: IndexedStack(index: tab, children: _pages),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (i) => ref.read(tabProvider.notifier).state = i,
        destinations: const [
          NavigationDestination(icon: Icon(Icons.local_fire_department_outlined), selectedIcon: Icon(Icons.local_fire_department), label: 'Kkal'),
          NavigationDestination(icon: Icon(Icons.search), label: 'Mahsulot'),
          NavigationDestination(icon: Icon(Icons.water_drop_outlined), selectedIcon: Icon(Icons.water_drop), label: 'Suv'),
          NavigationDestination(icon: Icon(Icons.directions_run), label: 'Sport'),
          NavigationDestination(icon: Icon(Icons.photo_camera_outlined), selectedIcon: Icon(Icons.photo_camera), label: 'Kamera'),
        ],
      ),
    );
  }
}
