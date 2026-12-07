import 'package:material_ui/material_ui.dart';

String fmt(double? v, {int digits = 1, String unit = ''}) => v == null ? '—' : '${v.toStringAsFixed(digits)}$unit';

/// A–D data quality badge. D = unverified / AI estimate.
class QualityBadge extends StatelessWidget {
  const QualityBadge(this.quality, {super.key});
  final String? quality;
  @override
  Widget build(BuildContext context) {
    final q = quality ?? '?';
    final color = switch (q) { 'A' => Colors.green, 'B' => Colors.teal, 'C' => Colors.orange, _ => Colors.red };
    return Tooltip(
      message: switch (q) {
        'A' => 'Laboratoriya / rasmiy analitik ma’lumot',
        'B' => 'Rasmiy oziq-ovqat tarkibi bazasi',
        'C' => 'Yorliq yoki hisoblangan retsept',
        _ => 'AI taxmini yoki tasdiqlanmagan ma’lumot',
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
        decoration: BoxDecoration(color: color.withValues(alpha: 0.15), borderRadius: BorderRadius.circular(6)),
        child: Text(q, style: TextStyle(color: color, fontWeight: FontWeight.bold)),
      ),
    );
  }
}

const prepUz = {
  'raw': 'xom', 'boiled': 'qaynatilgan', 'baked': 'pechda', 'fried': 'qovurilgan', 'grilled': 'grilda',
  'steamed': 'bug‘da', 'stewed': 'dimlangan', 'roasted': 'qovurilgan', 'cooked': 'pishirilgan', 'prepared': 'tayyor',
};
