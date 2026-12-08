import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'core/config.dart';
import 'features/ai/ai_camera_screen.dart';
import 'features/auth/login_screen.dart';
import 'features/categories/categories_screen.dart';
import 'features/diary/diary_screen.dart';
import 'features/recipes/recipe_builder_screen.dart';
import 'features/search/search_screen.dart';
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
        theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: Colors.green)),
        home: AppConfig.offlineOnly ? const HomeScreen() : StreamBuilder<AuthState>(
          stream: Supabase.instance.client.auth.onAuthStateChange,
          builder: (_, _) =>
              Supabase.instance.client.auth.currentSession == null ? const LoginScreen() : const HomeScreen(),
        ),
      );
}

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});
  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  int _tab = 0;

  @override
  void initState() {
    super.initState();
    // refresh offline pack + push unsynced diary entries in the background
    Future.microtask(() async {
      final repo = ref.read(repoProvider);
      try { await repo.loadBundledPackIfEmpty(); } catch (_) {}
      if (AppConfig.offlineOnly) return;
      try { await repo.syncOfflinePack(); } catch (_) {}
      try { await repo.syncDiary(); } catch (_) {}
    });
  }

  @override
  Widget build(BuildContext context) {
    final pages = [const DiaryScreen(), const CategoriesScreen(), const AiCameraScreen()];
    return Scaffold(
      appBar: AppBar(title: const Text('Fit Control AI'), actions: [
        IconButton(icon: const Icon(Icons.search),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SearchScreen()))),
        IconButton(icon: const Icon(Icons.restaurant_menu),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const RecipeBuilderScreen()))),
        PopupMenuButton<String>(
          onSelected: (l) => ref.read(langProvider.notifier).state = l,
          itemBuilder: (_) => const [
            PopupMenuItem(value: 'uz', child: Text('O‘zbekcha')),
            PopupMenuItem(value: 'ru', child: Text('Русский')),
            PopupMenuItem(value: 'en', child: Text('English')),
          ],
        ),
      ]),
      body: pages[_tab],
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) => setState(() => _tab = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.book), label: 'Kundalik'),
          NavigationDestination(icon: Icon(Icons.category), label: 'Kategoriyalar'),
          NavigationDestination(icon: Icon(Icons.camera_alt), label: 'AI kamera'),
        ],
      ),
    );
  }
}
