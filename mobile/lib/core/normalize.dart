import 'dart:math' as math;

/// Same normalisation as the backend (fitfood/food_normalizer.py) so offline search behaves
/// like online search: lower-case, Cyrillic → Uzbek Latin, apostrophes removed, punctuation → space.
const _cyr = {
  'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo', 'ж': 'j', 'з': 'z', 'и': 'i',
  'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't',
  'у': 'u', 'ф': 'f', 'х': 'x', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sh', 'ъ': '', 'ы': 'i', 'ь': '',
  'э': 'e', 'ю': 'yu', 'я': 'ya', 'ў': 'o', 'қ': 'q', 'ғ': 'g', 'ҳ': 'h',
};
const _apostrophes = "'`ʻʼ‘’´ˈ";
const _accents = {'á': 'a', 'à': 'a', 'â': 'a', 'ä': 'a', 'é': 'e', 'è': 'e', 'ê': 'e', 'ë': 'e', 'í': 'i',
  'ï': 'i', 'ó': 'o', 'ö': 'o', 'ô': 'o', 'ú': 'u', 'ü': 'u', 'ç': 'c', 'ñ': 'n'};
final _nonAlnum = RegExp(r'[^0-9a-z]+');

String normalize(String? text) {
  if (text == null || text.isEmpty) return '';
  final sb = StringBuffer();
  for (final rune in text.toLowerCase().runes) {
    final ch = String.fromCharCode(rune);
    if (_apostrophes.contains(ch)) continue;
    sb.write(_cyr[ch] ?? _accents[ch] ?? ch);
  }
  return sb.toString().replaceAll(_nonAlnum, ' ').trim().split(RegExp(r'\s+')).where((s) => s.isNotEmpty).join(' ');
}

/// Levenshtein-based similarity 0..100 (like rapidfuzz.fuzz.ratio).
double ratio(String a, String b) {
  if (a.isEmpty && b.isEmpty) return 100;
  final m = a.length, n = b.length;
  var prev = List<int>.generate(n + 1, (j) => j);
  for (var i = 1; i <= m; i++) {
    final cur = List<int>.filled(n + 1, 0)..[0] = i;
    for (var j = 1; j <= n; j++) {
      final cost = a.codeUnitAt(i - 1) == b.codeUnitAt(j - 1) ? 0 : 1;
      cur[j] = [prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost].reduce((x, y) => x < y ? x : y);
    }
    prev = cur;
  }
  // indel-style ratio: 2*matches / total ≈ 1 - dist/(m+n) scaled
  return (1 - prev[n] / (m > n ? m : n)) * 100;
}

/// Best ratio of the shorter string against any equal-length window of the longer one.
double partialRatio(String q, String s) {
  if (q.length > s.length) return partialRatio(s, q);
  if (q.isEmpty) return 0;
  var best = 0.0;
  for (var i = 0; i + q.length <= s.length; i++) {
    final r = ratio(q, s.substring(i, i + q.length));
    if (r > best) best = r;
    if (best == 100) break;
  }
  return best;
}

/// Offline match score for one alias (mirrors fitfood.food_search.search_offline).
double aliasScore(String q, String aliasNorm, double weight, int popularity) {
  var s = ratio(q, aliasNorm);
  if (q.length >= 3) {
    final p = partialRatio(q, aliasNorm) * 0.9;
    if (p > s) s = p;
  }
  if (aliasNorm == q) {
    s += 40;
  } else if (aliasNorm.startsWith(q)) {
    s += 25;
  }
  return s * weight + _log1p(popularity) / 2;
}

double _log1p(int x) => math.log(1 + x);
