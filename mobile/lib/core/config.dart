/// Build-time configuration:
///   flutter run --dart-define=SUPABASE_URL=https://xxx.supabase.co \
///               --dart-define=SUPABASE_ANON_KEY=... --dart-define=API_BASE_URL=https://api.example.com
class AppConfig {
  static const supabaseUrl = String.fromEnvironment('SUPABASE_URL');
  static const supabaseAnonKey = String.fromEnvironment('SUPABASE_ANON_KEY');
  static const apiBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000');
  static const offlinePackSize = 3000;

  /// No server configured → the app runs fully offline from the bundled food pack
  /// (search, food details, portions, diary). AI camera and recipe saving need the server.
  static bool get offlineOnly => supabaseUrl.isEmpty;
}
