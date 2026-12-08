import 'package:material_ui/material_ui.dart';

/// Colours and building blocks agreed in the design mock-up.
class AppColors {
  static const green = Color(0xFF17803F);
  static const greenSoft = Color(0xFFE3F1E7);
  static const ink = Color(0xFF15211A);
  static const muted = Color(0xFF56655C);
  static const bg = Color(0xFFF4F7F3);
  static const line = Color(0xFFE1E8E2);
  static const blue = Color(0xFF1F6FC4);
  static const blueSoft = Color(0xFF9FC3EA);
  static const orange = Color(0xFFB8560F);
  static const orangeSoft = Color(0xFFFFF4EA);
  static const track = Color(0xFFE3EBE5);
}

ThemeData appTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: AppColors.green, primary: AppColors.green, surface: Colors.white);
  return ThemeData(
    colorScheme: scheme,
    scaffoldBackgroundColor: AppColors.bg,
    appBarTheme: const AppBarTheme(backgroundColor: AppColors.bg, foregroundColor: AppColors.ink, elevation: 0,
        scrolledUnderElevation: 0, titleTextStyle: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: AppColors.ink)),
    inputDecorationTheme: InputDecorationTheme(
      filled: true, fillColor: Colors.white,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppColors.line)),
      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppColors.line)),
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
    ),
    filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(
        minimumSize: const Size(48, 50), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15))),
    navigationBarTheme: const NavigationBarThemeData(backgroundColor: Colors.white, indicatorColor: AppColors.greenSoft),
  );
}

class AppCard extends StatelessWidget {
  const AppCard({super.key, required this.child, this.color = Colors.white, this.padding = const EdgeInsets.all(16), this.border});
  final Widget child;
  final Color color;
  final EdgeInsets padding;
  final Color? border;
  @override
  Widget build(BuildContext context) => Material(
        color: color,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20),
            side: BorderSide(color: border ?? AppColors.line, width: border == null ? 1 : 2)),
        clipBehavior: Clip.antiAlias,
        child: Padding(padding: padding, child: child),
      );
}

class CardTitle extends StatelessWidget {
  const CardTitle(this.text, {super.key, this.trailing});
  final String text;
  final Widget? trailing;
  @override
  Widget build(BuildContext context) => Row(children: [
        Expanded(child: Text(text, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: AppColors.ink))),
        ?trailing,
      ]);
}

class Bar extends StatelessWidget {
  const Bar(this.value, {super.key, this.color = AppColors.green, this.height = 8});
  final double value;
  final Color color;
  final double height;
  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(height),
        child: LinearProgressIndicator(value: value.clamp(0, 1).toDouble(), minHeight: height,
            backgroundColor: AppColors.track, color: color),
      );
}

class Muted extends StatelessWidget {
  const Muted(this.text, {super.key, this.size = 13});
  final String text;
  final double size;
  @override
  Widget build(BuildContext context) => Text(text, style: TextStyle(fontSize: size, color: AppColors.muted));
}

/// "1 234" style numbers.
String n0(num v) {
  final s = v.round().abs().toString();
  final b = StringBuffer(v < 0 ? '−' : '');
  for (var i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 == 0) b.write(' ');
    b.write(s[i]);
  }
  return b.toString();
}

String n1(num v) => (v * 10).round() % 10 == 0 ? v.round().toString() : v.toStringAsFixed(1).replaceAll('.', ',');

class Pill extends StatelessWidget {
  const Pill(this.label, {super.key, required this.selected, required this.onTap});
  final String label;
  final bool selected;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) => ChoiceChip(
        label: Text(label, style: TextStyle(fontWeight: FontWeight.w600, color: selected ? Colors.white : AppColors.ink)),
        selected: selected,
        onSelected: (_) => onTap(),
        selectedColor: AppColors.green,
        backgroundColor: Colors.white,
        showCheckmark: false,
        side: BorderSide(color: selected ? AppColors.green : AppColors.line),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(22)),
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
      );
}
