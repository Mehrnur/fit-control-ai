"""data/lexicon_heads.json — UZ/RU names for the first segment of USDA descriptions ("Fish", "Soup", "Cheese"...).
Used when no exact lexicon entry matches: name becomes "<head_uz> (<rest in English>)", status 'auto'.
Language data only."""
import json, sys
ROWS = r"""
toddler formula|Bolalar suti aralashmasi (1–3 yosh)|Смесь для малышей
pizza with pepperoni|Pitsa (pepperoni)|Пицца с пепперони
breadsticks|Non tayoqchalari|Хлебные палочки
grits|Makka yormasi bo‘tqasi|Кукурузная каша (гритс)
danish pastry|Daniya pishiriqi|Датская выпечка
apple juice|Olma sharbati|Яблочный сок
energy drink|Energetik ichimlik|Энергетический напиток
burrito bowl|Burrito (kosada)|Буррито-боул
pork sausage|Cho‘chqa kolbasasi|Свиная колбаса
vegetables|Sabzavotlar|Овощи
wheat|Bug‘doy|Пшеница
tuna salad|Tunes salati|Салат с тунцом
fruit juice smoothie|Mevali smuzi|Фруктовый смузи
french toast|Fransuzcha tost|Французский тост
quesadilla|Kesadilya|Кесадилья
doughnuts|Ponchik|Пончики
peas|No‘xat (ko‘k)|Горох
taro|Taro|Таро
double hamburger|Gamburger (ikki kotletli)|Двойной гамбургер
applesauce|Olma pyuresi|Яблочное пюре
macaroni or noodles with cheese|Pishloqli makaron|Макароны с сыром
refried beans|Qovurilgan loviya pyuresi|Пюре из жареной фасоли
sugar substitute|Shakar o‘rnini bosuvchi|Сахарозаменитель
plantains|Plantan (sabzavot banan)|Плантаны
macaroni or pasta salad|Makaron salati|Салат с макаронами
shrimp|Krevetka|Креветки
chicken or turkey salad|Tovuq salati|Салат с курицей
fish sandwich|Baliqli sendvich|Сэндвич с рыбой
egg salad|Tuxum salati|Яичный салат
tomato products|Pomidor mahsuloti|Томатный продукт
double cheeseburger|Chizburger (ikki kotletli)|Двойной чизбургер
biscuits|Pechenye-bulochka (biscuit)|Бисквитные булочки
biscuit|Pechenye-bulochka (biscuit)|Бисквитная булочка
celery|Selderey|Сельдерей
olives|Zaytun|Оливки
peanut butter and jelly sandwich|Yeryong‘oq pastasi va jemli sendvich|Сэндвич с арахисовой пастой и джемом
garlic bread|Sarimsoqli non|Чесночный хлеб
lemonade|Limonad|Лимонад
almonds|Bodom|Миндаль
white pizza|Pitsa (oq sousli)|Белая пицца
bratwurst|Bratvurst kolbasasi|Братвурст
sweeteners|Shirinlashtiruvchi|Подсластитель
cheese spread|Pishloq pastasi|Плавленый сыр-паста
soymilk|Soya suti|Соевое молоко
soy milk|Soya suti|Соевое молоко
soymilk (all flavors)|Soya suti|Соевое молоко
tortilla|Tortilya|Тортилья
tortillas|Tortilya|Тортильи
wine|Vino|Вино
mixed nuts|Aralash yong‘oqlar|Ореховая смесь
fruit smoothie|Mevali smuzi|Фруктовый смузи
fruit juice drink|Mevali sharbat ichimlik|Фруктовый сокосодержащий напиток
sour cream|Smetana|Сметана
corn flour|Makka uni|Кукурузная мука
milk shake|Sutli kokteyl|Молочный коктейль
cheese sandwich|Pishloqli sendvich|Сэндвич с сыром
pizza with meat other than pepperoni|Pitsa (go‘shtli)|Пицца с мясом
pizza with meat and vegetables|Pitsa (go‘sht va sabzavotli)|Пицца с мясом и овощами
pizza with extra meat|Pitsa (ko‘p go‘shtli)|Пицца с двойным мясом
empanada|Empanada (pirojki)|Эмпанада
desserts|Desert|Десерт
pinto beans|Loviya (pinto)|Фасоль пинто
artichokes|Artishok|Артишоки
pear|Nok|Груша
kidney beans|Loviya (qizil)|Красная фасоль
black beans|Loviya (qora)|Чёрная фасоль
white beans|Loviya (oq)|Белая фасоль
cream substitute|Qaymoq o‘rnini bosuvchi|Заменитель сливок
nachos|Nachos|Начос
egg white omelet|Tuxum oqi omleti|Омлет из белков
egg white|Tuxum oqi|Яичный белок
quinoa|Kinoa|Киноа
sushi|Sushi|Суши
grilled cheese sandwich|Qizdirilgan pishloqli sendvich|Горячий сэндвич с сыром
turnover or hot pocket|Pirojki (turnover)|Пирожок
turnover|Pirojki (turnover)|Пирожок
potato tots|Kartoshka kroketlari|Картофельные крокеты
baby toddler juice|Bolalar sharbati|Детский сок
grape juice|Uzum sharbati|Виноградный сок
waffles|Vafli|Вафли
blackberries|Maymunjon|Ежевика
almond milk|Bodom suti|Миндальное молоко
mango|Mango|Манго
gelatin desserts|Jele|Желе
gelatin dessert|Jele|Желе
cream puff|Ekler (pirojniy)|Заварное пирожное
gourd|Qovoq (gourd)|Тыква-горлянка
clams|Midiya (clam)|Моллюски (клемы)
strudel|Shtrudel|Штрудель
goose|G‘oz go‘shti|Гусь
light ice cream|Muzqaymoq (yengil)|Мороженое лёгкое
cranberries|Klyukva|Клюква
pan dulce|Shirin bulochka|Сладкая булочка
chicken nuggets|Tovuq nagetslari|Куриные наггетсы
rhubarb|Ravoch|Ревень
macaroni and cheese|Pishloqli makaron|Макароны с сыром
hot dog|Hot-dog|Хот-дог
snowpeas|Ko‘k no‘xat qo‘zoqlari|Сахарный горох
leeks|Porey piyozi|Лук-порей
tomato|Pomidor|Помидор
tamale|Tamale|Тамале
cherries|Gilos|Вишня/черешня
strawberry milk|Qulupnayli sut|Клубничное молоко
lo mein|Lo-meyn ugrasi|Лапша ло-мейн
egg|Tuxum|Яйцо
eggs|Tuxum|Яйца
pineapple juice|Ananas sharbati|Ананасовый сок
topping|Ustki qoplama (topping)|Топпинг
toppings|Ustki qoplama (topping)|Топпинг
greens|Ko‘katlar|Зелень
cashews|Keshyu|Кешью
stuffed shells|To‘ldirilgan makaron|Фаршированные ракушки
pheasant|Qirg‘ovul go‘shti|Фазан
scallops|Grebeshok (dengiz)|Морские гребешки
meatballs|Tefteli|Тефтели
lasagna|Lazanya|Лазанья
lasagna with meat|Lazanya (go‘shtli)|Лазанья с мясом
luncheon meat|Kolbasa mahsuloti|Мясной продукт (ланчен)
lunchmeat|Kolbasa mahsuloti|Мясная нарезка
chicken tenders or strips|Tovuq bo‘laklari (strips)|Куриные стрипсы
cowpeas (blackeyes)|Lobiyo (qora ko‘zli)|Вигна (чёрный глаз)
blackeyed peas|Lobiyo (qora ko‘zli)|Вигна (чёрный глаз)
fish oil|Baliq moyi|Рыбий жир
sugar|Shakar|Сахар
sugars|Shakar|Сахар
spaghetti|Spagetti|Спагетти
tomato juice|Pomidor sharbati|Томатный сок
toddler meal|Bolalar taomi|Детское блюдо
chow mein or chop suey|Chou-meyn|Чоу-мейн
frozen yogurt|Muzlatilgan yogurt|Замороженный йогурт
frozen yogurts|Muzlatilgan yogurt|Замороженный йогурт
kohlrabi|Kolrabi|Кольраби
hummus|Xumus|Хумус
congee|Guruch bo‘tqasi (kongi)|Рисовая каша (конджи)
syrup|Sirop|Сироп
chicken "wings"|Tovuq qanotlari|Куриные крылышки
pecans|Pekan yong‘og‘i|Пекан
sweet potato fries|Batat fri|Батат фри
parsnips|Pasternak|Пастернак
bamboo shoots|Bambuk novdalari|Побеги бамбука
sports drink|Sport ichimligi|Спортивный напиток
peanut butter sandwich|Yeryong‘oq pastali sendvich|Сэндвич с арахисовой пастой
sorghum|Jo‘xori|Сорго
cream of wheat|Manniy bo‘tqa|Манная каша
corn chips|Makka chipslari|Кукурузные чипсы
dip|Sous (dip)|Соус-дип
quail|Bedana go‘shti|Перепёлка
fajita|Faxita|Фахита
plantain|Plantan (sabzavot banan)|Плантан
juice|Sharbat|Сок
pepperoni|Pepperoni|Пепперони
crepe|Quymoq (krep)|Блин (креп)
cream cheese|Qaymoqli pishloq|Сливочный сыр
ice cream sandwich|Muzqaymoq-sendvich|Мороженое-сэндвич
ice cream bar|Muzqaymoq (eskimo)|Эскимо
enchilada|Enchilada|Энчилада
baking chocolate|Pishiriq shokoladi|Шоколад для выпечки
chard|Mangold|Мангольд
lime juice|Laym sharbati|Сок лайма
lemon juice|Limon sharbati|Лимонный сок
oysters|Ustritsa|Устрицы
whey|Zardob|Сыворотка
snack|Gazak|Снек
croissant|Kruassan|Круассан
croissants|Kruassan|Круассаны
apricot|O‘rik|Абрикос
currants|Smorodina|Смородина
pate|Pashtet|Паштет
crab|Qisqichbaqa (krab)|Краб
breakfast bar|Nonushta batonchigi|Батончик для завтрака
spanish rice|Ispancha guruch|Рис по-испански
pork bacon|Bekon|Бекон
edamame|Edamame (soya)|Эдамаме
baked beans|Pishirilgan loviya|Печёная фасоль
cobbler|Kobler (mevali pirog)|Коблер
elk|Bug‘u go‘shti|Лось (вапити)
lotus root|Lotus ildizi|Корень лотоса
chewing gum|Saqich|Жевательная резинка
salsa|Salsa sousi|Сальса
sweet rolls|Shirin bulochka|Сладкие булочки
pistachio nuts|Pista|Фисташки
egg roll|Ruletli pirojki (egg roll)|Яичный ролл
egg rolls|Ruletli pirojki (egg roll)|Яичные роллы
pie fillings|Pirog ichligi|Начинка для пирога
ham or pork|Cho‘chqa go‘shti|Свинина
venison or deer|Kiyik go‘shti|Оленина
egg burrito|Tuxumli burrito|Буррито с яйцом
taquito|Takito|Такито
whipped topping|Ko‘pirtirilgan krem|Взбитый топпинг
cocoa|Kakao|Какао
beer|Pivo|Пиво
fat|Yog‘|Жир
soy flour|Soya uni|Соевая мука
orange|Apelsin|Апельсин
coffee cake|Qahvaga keks|Кекс к кофе
cheese food|Pishloq mahsuloti|Сырный продукт
ice cream sundae|Muzqaymoq (sandey)|Мороженое сандей
bison|Bizon go‘shti|Бизон
papaya|Papayya|Папайя
pastrami|Pastrami|Пастрома
cranberry sauce|Klyukva sousi|Клюквенный соус
chicken patty|Tovuq kotleti|Куриная котлета
jam or jelly|Murabbo|Джем / варенье
kielbasa|Kolbasa (kilbasa)|Колбаса
sunflower seeds|Kungaboqar pistasi|Семечки подсолнечника
chili|Chili (go‘shtli loviya)|Чили
chili with meat|Chili (go‘shtli)|Чили с мясом
liver|Jigar|Печень
apple|Olma|Яблоко
graham crackers|Kraker (graham)|Крекер грэм
english muffins|Ingliz bulochkasi|Английские маффины
broadbeans (fava beans)|Dukkakli loviya (bob)|Бобы
broadbeans|Dukkakli loviya (bob)|Бобы
flan|Flan (karamel krem)|Флан
cornish game hen|Jo‘ja go‘shti|Цыплёнок корниш
cranberry juice cocktail|Klyukva sharbati ichimligi|Клюквенный морс
cranberry juice|Klyukva sharbati|Клюквенный сок
carbonated beverage|Gazli ichimlik|Газированный напиток
cheese sauce|Pishloq sousi|Сырный соус
prunes|Olxo‘ri qoqi|Чернослив
soybean curd|Tofu|Тофу
pumpkin seeds|Qovoq pistasi|Тыквенные семечки
eggnog|Egnog|Эггног
meat loaf made with beef|Go‘sht rulet (mol)|Мясной рулет
beans and rice|Loviya va guruch|Фасоль с рисом
yam|Yams|Ямс
italian dressing|Italyancha salat sousi|Итальянская заправка
ranch dressing|Ranch sousi|Соус ранч
croutons|Suxarik|Сухарики
pot pie|Pirog (go‘shtli)|Пирог в горшочке
brown rice|Qo‘ng‘ir guruch|Бурый рис
wild rice|Yovvoyi guruch|Дикий рис
shallots|Shalot piyozi|Лук-шалот
coleslaw|Karam salati|Салат коулслоу
cheesecake|Chizkeyk|Чизкейк
popsicle|Muzqaymoq (meva muzi)|Фруктовый лёд
sweet potatoes|Batat|Батат
onion rings|Piyoz halqalari|Луковые кольца
spaghetti sauce|Spagetti sousi|Соус для спагетти
rutabagas|Bryukva|Брюква
rutabaga|Bryukva|Брюква
wonton|Vonton (chuchvara)|Вонтоны
stuffed pepper|To‘ldirilgan qalampir (do‘lma)|Фаршированный перец
plum|Olxo‘ri|Слива
turkey breast|Kurka to‘shi|Грудка индейки
rice noodles|Guruch ugrasi|Рисовая лапша
avocado|Avokado|Авокадо
salmon|Losos|Лосось
soy sauce|Soya sousi|Соевый соус
ketchup|Ketchup|Кетчуп
turnip|Sholg‘om|Репа
mustard|Xantal|Горчица
lamb or mutton|Qo‘y go‘shti|Баранина
couscous|Kuskus|Кускус
ginger root|Zanjabil ildizi|Корень имбиря
winter squash|Qovoq|Тыква
chives|Ko‘k piyoz|Шнитт-лук
yellow rice|Sariq guruch|Жёлтый рис
iced coffee|Muzli qahva|Холодный кофе
fruit|Meva|Фрукты
fig|Anjir|Инжир
watercress|Suv qalampiri|Кресс водяной
cress|Kress-salat|Кресс-салат
celeriac|Selderey ildizi|Сельдерей корневой
canadian bacon|Bekon (kanadcha)|Канадский бекон
almond butter|Bodom pastasi|Миндальная паста
cactus|Kaktus|Кактус
rye flour|Javdar uni|Ржаная мука
sorghum flour|Jo‘xori uni|Мука сорго
hominy|Makka (hominy)|Кукуруза (хомини)
vanilla extract|Vanil ekstrakti|Ванильный экстракт
seasoning mix|Ziravor aralashmasi|Смесь приправ
pickle relish|Tuzlangan bodring sousi|Огуречный релиш
potato skins|Kartoshka po‘chog‘i|Картофельные шкурки
spinach dip|Ismaloqli sous|Соус со шпинатом
turkey from whole|Kurka go‘shti|Индейка
poultry|Parranda go‘shti|Птица
leavening agents|Xamir ko‘pirtiruvchi|Разрыхлитель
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
