import 'package:fit_control/core/normalize.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('Cyrillic and Latin normalise to the same key (matches backend)', () {
    expect(normalize('помидор'), 'pomidor');
    expect(normalize('Pomidor'), 'pomidor');
    expect(normalize('Go‘sht'), 'gosht');
    expect(normalize("go'sht"), 'gosht');
    expect(normalize('гўшт'), 'gosht');
    expect(normalize('Лаг‘мон'), normalize("Lag'mon"));
  });

  test('typo tolerant scoring prefers the right alias', () {
    final good = aliasScore('pomidr', 'pomidor', 1, 0);
    final bad = aliasScore('pomidr', 'olma', 1, 0);
    expect(good, greaterThan(60));
    expect(bad, lessThan(60));
  });
}
