import 'package:fit_control/data/models.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final apple = FoodSummary(id: 'a', nameEn: 'Apple', caloriesKcal: 52, proteinG: 0.26, fatG: 0.17, carbohydrateG: 13.8);
  final portions = [
    Portion(id: 'p1', unit: 'piece', size: 'medium', gramWeight: 182, isDefault: true),
    Portion(id: 'p2', unit: 'cup', amount: 0.5, gramWeight: 55),
  ];

  test('100 g and 200 g', () {
    expect(scaleNutrients(apple, gramsFor(100, 'g', portions))['calories_kcal'], 52);
    expect(scaleNutrients(apple, gramsFor(200, 'g', portions))['calories_kcal'], 104);
  });

  test('piece uses the food-specific weight, not 100 g', () {
    expect(gramsFor(1, 'piece', portions), 182);
    expect(gramsFor(1, 'cup', portions), 110);
  });

  test('undefined measure is an error', () {
    expect(() => gramsFor(1, 'kosa', portions), throwsA(isA<PortionException>()));
  });

  test('unknown nutrient stays null', () {
    expect(scaleNutrients(apple, 150)['fiber_g'], isNull);
  });
}
