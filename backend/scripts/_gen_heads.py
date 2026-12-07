"""data/lexicon_heads.json — UZ/RU names for the first segment of USDA descriptions ("Fish", "Soup", "Cheese"...).
Used when no exact lexicon entry matches: name becomes "<head_uz> (<rest in English>)", status 'auto'.
Language data only."""
import json, sys
ROWS = r"""
babyfood|Bolalar ovqati|Детское питание
baby toddler cereal|Bolalar bo‘tqasi|Детская каша
infant formula|Bolalar suti aralashmasi|Детская смесь
beverages|Ichimlik|Напиток
alcoholic beverage|Spirtli ichimlik|Алкогольный напиток
soft drink|Gazli ichimlik|Газированный напиток
fruit flavored drink|Mevali ichimlik|Фруктовый напиток
nutritional drink or shake|Oziqaviy kokteyl|Питательный коктейль
hot chocolate / cocoa|Kakao|Какао
chocolate milk|Shokoladli sut|Шоколадное молоко
coffee|Qahva|Кофе
coffee creamer|Qahva uchun qaymoq|Сливки для кофе
frozen coffee drink|Muzli qahva|Холодный кофе
frozen mocha coffee drink|Muzli mokko|Холодный мокко
tea|Choy|Чай
water|Suv|Вода
orange juice|Apelsin sharbati|Апельсиновый сок
grapefruit juice|Greypfrut sharbati|Грейпфрутовый сок
soup|Sho‘rva|Суп
stew|Dimlama (stew)|Рагу
sauce|Sous|Соус
gravy|Sous (gravy)|Подлива
salad dressing|Salat sousi|Заправка для салата
fish|Baliq|Рыба
mollusks|Mollyuskalar|Моллюски
crustaceans|Qisqichbaqasimonlar|Ракообразные
seaweed|Dengiz o‘ti|Морские водоросли
bread|Non|Хлеб
roll|Bulochka|Булочка
rolls|Bulochka|Булочки
bagel|Baygl|Бублик (бейгл)
bagels|Baygl|Бублик (бейгл)
muffin|Keks (maffin)|Маффин
muffins|Keks (maffin)|Маффины
pancakes|Quymoq|Блины (панкейки)
waffle|Vafli|Вафли
pastry|Pishiriq|Выпечка
doughnut|Ponchik|Пончик
pie|Pirog|Пирог
pie crust|Pirog xamiri|Тесто для пирога
cake|Tort|Торт
cake or cupcake|Tort / keks|Торт / кекс
cookie|Pechenye|Печенье
cookies|Pechenye|Печенье
archway home style cookies|Pechenye (Archway)|Печенье (Archway)
crackers|Kreker|Крекер
pretzels|Pretsel|Крендельки
snacks|Gazak|Снеки
popcorn|Popkorn|Попкорн
potato chips|Kartoshka chipsi|Картофельные чипсы
tortilla chips|Tortilya chipsi|Тортилья-чипсы
candies|Konfet|Конфеты
candy|Konfet|Конфеты
chocolate candy|Shokoladli konfet|Шоколадные конфеты
frostings|Krem (glazur)|Глазурь
syrups|Sirop|Сироп
puddings|Puding|Пудинг
pudding|Puding|Пудинг
ice cream|Muzqaymoq|Мороженое
ice cream cone|Muzqaymoq (vafli)|Мороженое в рожке
frozen novelties|Muzlatilgan shirinlik|Замороженный десерт
formulated bar|Batonchik|Батончик
cereal or granola bar|Granola batonchigi|Батончик гранола
cereals ready-to-eat|Tayyor nonushta donlari|Готовые завтраки
cereals|Bo‘tqa / don|Каша / хлопья
cereal|Bo‘tqa / don|Каша / хлопья
oatmeal|Suli bo‘tqasi|Овсяная каша
cornmeal|Makkajo‘xori uni|Кукурузная мука
flour|Un|Мука
rice|Guruch|Рис
noodles|Ugra|Лапша
pasta with tomato-based sauce|Makaron (tomat sousida)|Паста с томатным соусом
pasta with cream sauce|Makaron (qaymoqli sousda)|Паста со сливочным соусом
ravioli|Ravioli|Равиоли
tortellini|Tortellini|Тортеллини
pizza|Pitsa|Пицца
burrito|Burrito|Буррито
taco|Tako|Тако
hot dog sandwich|Xot-dog|Хот-дог
frankfurter|Sosiska|Сосиска
hamburger|Gamburger|Гамбургер
cheeseburger|Chizburger|Чизбургер
chicken fillet sandwich|Tovuqli sendvich|Сэндвич с курицей
fast foods|Fast food|Фастфуд
fast food|Fast food|Фастфуд
restaurant|Restoran taomi|Ресторанное блюдо
school lunch|Maktab tushligi|Школьный обед
mcdonald's|McDonald's|McDonald's
kfc|KFC|KFC
burger king|Burger King|Burger King
popeyes|Popeyes|Popeyes
wendy's|Wendy's|Wendy's
subway|Subway|Subway
taco bell|Taco Bell|Taco Bell
denny's|Denny's|Denny's
applebee's|Applebee's|Applebee's
cracker barrel|Cracker Barrel|Cracker Barrel
cheese|Pishloq|Сыр
egg omelet or scrambled egg|Omlet / quymoq tuxum|Омлет / яичница
egg substitute|Tuxum o‘rnini bosuvchi|Заменитель яиц
beans|Loviya|Фасоль
lima beans|Lima loviyasi|Фасоль лима
green beans|Ko‘k loviya|Стручковая фасоль
cowpeas|Moshloviya (cowpea)|Вигна
green peas|Ko‘k no‘xat|Зелёный горошек
peas and carrots|No‘xat va sabzi|Горошек с морковью
tofu|Tofu|Тофу
nuts|Yong‘oq|Орехи
seeds|Urug‘|Семена
peanut butter|Yeryong‘oq pastasi|Арахисовая паста
oil|Yog‘ (o‘simlik)|Масло растительное
margarine|Margarin|Маргарин
margarine-like|Margarinsimon yog‘|Спред
shortening|Qandolat yog‘i|Кулинарный жир
spices|Ziravor|Специи
pickles|Tuzlangan bodring|Солёные огурцы
potato|Kartoshka|Картофель
potato salad|Kartoshka salati|Картофельный салат
potato salad with egg|Tuxumli kartoshka salati|Картофельный салат с яйцом
squash|Qovoq|Тыква
summer squash|Kabachok|Кабачок
peppers|Qalampir|Перец
corn|Makkajo‘xori|Кукуруза
asparagus|Sparja|Спаржа
collards|Kollard karami|Листовая капуста (коллард)
kale|Karam bargi (keyl)|Кейл
turnip greens|Sholg‘om bargi|Ботва репы
mustard greens|Xantal bargi|Листья горчицы
brussels sprouts|Bryussel karami|Брюссельская капуста
okra|Bamiya|Бамия
mushroom|Qo‘ziqorin|Гриб
classic mixed vegetables|Aralash sabzavotlar|Овощная смесь
fruit salad|Meva salati|Фруктовый салат
fruit cocktail|Meva kokteyli|Фруктовый коктейль
grapefruit|Greypfrut|Грейпфрут
game meat|Yovvoyi hayvon go‘shti|Дичь
ostrich|Tuyaqush go‘shti|Мясо страуса
emu|Emu go‘shti|Мясо эму
sausage|Kolbasa|Колбаса
salami|Salyami|Салями
bologna|Varyonaya kolbasa|Варёная колбаса
ham|Vetchina|Ветчина
bacon|Bekon|Бекон
chicken or turkey|Tovuq yoki kurka|Курица или индейка
chicken breast|Tovuq to‘shi|Куриная грудка
chicken thigh|Tovuq soni|Куриное бедро
chicken drumstick|Tovuq boldiri|Куриная голень
chicken leg|Tovuq oyog‘i|Куриная ножка
chicken wing|Tovuq qanoti|Куриное крыло
nutritional powder mix|Oziqaviy kukun|Питательная смесь
""".strip().splitlines()
out = {}
for l in ROWS:
    k, uz, ru = l.split("|")
    out[k] = {"uz": uz, "ru": ru}
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "heads")
