import 'package:material_ui/material_ui.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../ui.dart';

/// Supabase Auth: e-mail + password (sign in / sign up). Messages in Uzbek.
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});
  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _signUp = false;
  String? _error, _info;

  static String _uz(String m) {
    final s = m.toLowerCase();
    if (s.contains('invalid login')) return 'Email yoki parol noto‘g‘ri.';
    if (s.contains('not confirmed')) return 'Email tasdiqlanmagan. Pochtangizdagi xatdagi havolani bosing.';
    if (s.contains('already registered')) return 'Bu email allaqachon ro‘yxatdan o‘tgan. "Kirish" ni bosing.';
    if (s.contains('password')) return 'Parol kamida 6 ta belgidan iborat bo‘lsin.';
    if (s.contains('rate limit')) return 'Juda ko‘p urinish. Bir necha daqiqadan keyin qayta urinib ko‘ring.';
    return m;
  }

  Future<void> _run() async {
    final email = _email.text.trim(), pass = _password.text;
    if (!email.contains('@') || !email.contains('.')) return setState(() => _error = 'Emailni to‘g‘ri yozing.');
    if (pass.length < 6) return setState(() => _error = 'Parol kamida 6 ta belgidan iborat bo‘lsin.');
    setState(() { _busy = true; _error = null; _info = null; });
    try {
      final auth = Supabase.instance.client.auth;
      if (_signUp) {
        final r = await auth.signUp(email: email, password: pass);
        if (r.session == null) {
          setState(() { _info = 'Pochtangizga ($email) tasdiqlash xati yuborildi. Xatdagi havolani bosing, keyin shu yerda "Kirish" ni bosing.'; _signUp = false; });
        }
      } else {
        await auth.signInWithPassword(email: email, password: pass);
      }
    } on AuthException catch (e) {
      setState(() => _error = _uz(e.message));
    } catch (_) {
      setState(() => _error = 'Internetga ulanib bo‘lmadi.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(child: Center(child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            const Icon(Icons.local_fire_department, size: 56, color: AppColors.green),
            const Text('Fit Control AI', textAlign: TextAlign.center, style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
            const SizedBox(height: 6),
            Text(_signUp ? 'Yangi hisob ochish' : 'Hisobingizga kiring', textAlign: TextAlign.center,
                style: const TextStyle(color: AppColors.muted)),
            const SizedBox(height: 24),
            TextField(controller: _email, keyboardType: TextInputType.emailAddress, autofillHints: const [AutofillHints.email],
                decoration: const InputDecoration(labelText: 'Email', prefixIcon: Icon(Icons.mail_outline))),
            const SizedBox(height: 12),
            TextField(controller: _password, obscureText: true,
                decoration: const InputDecoration(labelText: 'Parol (kamida 6 belgi)', prefixIcon: Icon(Icons.lock_outline))),
            const SizedBox(height: 12),
            if (_error != null) Text(_error!, style: const TextStyle(color: Colors.red)),
            if (_info != null) Text(_info!, style: const TextStyle(color: AppColors.green, fontWeight: FontWeight.w600)),
            const SizedBox(height: 12),
            FilledButton(onPressed: _busy ? null : _run,
                child: _busy ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
                    : Text(_signUp ? 'Ro‘yxatdan o‘tish' : 'Kirish')),
            TextButton(onPressed: _busy ? null : () => setState(() { _signUp = !_signUp; _error = null; }),
                child: Text(_signUp ? 'Hisobim bor — Kirish' : 'Hisobim yo‘q — Ro‘yxatdan o‘tish')),
          ]),
        ))),
      );
}
