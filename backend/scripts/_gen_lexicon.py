"""One-off generator for data/lexicon.json (kept for review/edits). Language data only, no nutrient values."""
import json, sys
# match prefix (lowercase USDA description start) | key | uz | ru | en | extra synonyms (uz;ru;en) | canonical USDA description prefix
ROWS = r"""
apples|apple|Olma|Яблоко|Apple|olmalar;яблоки;apples|Apples, raw, with skin
bananas|banana|Banan|Банан|Banana|;бананы;bananas|Bananas, raw
apricots|apricot|O‘rik|Абрикос|Apricot|;абрикосы,урюк,курага;apricots|Apricots, raw
peaches|peach|Shaftoli|Персик|Peach|;персики;peaches|Peaches, yellow, raw
pears|pear|Nok|Груша|Pear|noklar;груши;pears|Pears, raw
plums|plum|Olxo‘ri|Слива|Plum|;сливы;plums|Plums, raw
cherries, sweet|cherry_sweet|Gilos|Черешня|Sweet cherry|;;cherries|Cherries, sweet, raw
cherries, sour|cherry_sour|Olcha|Вишня|Sour cherry|;;sour cherries|Cherries, sour, red, raw
grapes|grape|Uzum|Виноград|Grapes|;;grape|Grapes, red or green
raisins|raisin|Mayiz|Изюм|Raisins|;кишмиш;raisin|Raisins, dark, seedless
melons, cantaloupe|melon_cantaloupe|Qovun (kantalupa)|Дыня (канталупа)|Cantaloupe melon|qovun;дыня;melon|Melons, cantaloupe, raw
melons, honeydew|melon_honeydew|Qovun|Дыня|Honeydew melon|;дыня;melon|Melons, honeydew, raw
watermelon|watermelon|Tarvuz|Арбуз|Watermelon|;;|Watermelon, raw
pomegranates|pomegranate|Anor|Гранат|Pomegranate|;;pomegranates|Pomegranates, raw
persimmons|persimmon|Xurmo|Хурма|Persimmon|;;persimmons|Persimmons, japanese, raw
figs|fig|Anjir|Инжир|Fig|;;figs|Figs, raw
quinces|quince|Behi|Айва|Quince|;;quinces|Quinces, raw
lemons|lemon|Limon|Лимон|Lemon|;лимоны;lemons|Lemons, raw, without peel
oranges|orange|Apelsin|Апельсин|Orange|;апельсины;oranges|Oranges, raw, all commercial varieties
tangerines|tangerine|Mandarin|Мандарин|Tangerine|;мандарины;mandarin|Tangerines, (mandarin oranges), raw
kiwifruit|kiwi|Kivi|Киви|Kiwi|;;kiwifruit|Kiwifruit, green, raw
strawberries|strawberry|Qulupnay|Клубника|Strawberry|;земляника;strawberries|Strawberries, raw
raspberries|raspberry|Malina|Малина|Raspberry|;;raspberries|Raspberries, raw
blueberries|blueberry|Chernika|Черника|Blueberry|;голубика;blueberries|Blueberries, raw
mulberries|mulberry|Tut|Шелковица|Mulberry|;тутовник;mulberries|Mulberries, raw
dates|date|Xurmo (finik)|Финики|Dates|;финик;date|Dates, medjool
pineapple|pineapple|Ananas|Ананас|Pineapple|;;|Pineapple, raw, all varieties
avocados|avocado|Avokado|Авокадо|Avocado|;;avocados|Avocados, raw, all commercial varieties
potatoes|potato|Kartoshka|Картофель|Potato|kartofel;картошка;potatoes|Potatoes, flesh and skin, raw
sweet potato|sweet_potato|Batat|Батат|Sweet potato|;сладкий картофель;yam|Sweet potato, raw, unprepared
tomatoes|tomato|Pomidor|Помидор|Tomato|;томат,помидоры;tomatoes|Tomatoes, red, ripe, raw, year round average
cucumber|cucumber|Bodring|Огурец|Cucumber|;огурцы;cucumbers|Cucumber, with peel, raw
onions, spring|onion_green|Ko‘k piyoz|Зелёный лук|Green onion|;;scallions,spring onion|Onions, spring or scallions (includes tops and bulb), raw
onions|onion|Piyoz|Лук репчатый|Onion|;лук;onions|Onions, raw
carrots|carrot|Sabzi|Морковь|Carrot|;морковка;carrots|Carrots, raw
cabbage|cabbage|Karam|Капуста|Cabbage|;;|Cabbage, raw
cauliflower|cauliflower|Gulkaram|Цветная капуста|Cauliflower|;;|Cauliflower, raw
broccoli|broccoli|Brokkoli|Брокколи|Broccoli|;;|Broccoli, raw
eggplant|eggplant|Baqlajon|Баклажан|Eggplant|;баклажаны;aubergine|Eggplant, raw
squash, summer|zucchini|Qovoqcha (kabachok)|Кабачок|Zucchini|kabachok;цуккини;courgette|Squash, summer, zucchini, includes skin, raw
pumpkin|pumpkin|Qovoq|Тыква|Pumpkin|;;|Pumpkin, raw
peppers, sweet, red|bell_pepper_red|Bolg‘ar qalampiri (qizil)|Перец сладкий красный|Red bell pepper|bolgar qalampir;болгарский перец;bell pepper|Peppers, sweet, red, raw
peppers, sweet, green|bell_pepper_green|Bolg‘ar qalampiri (yashil)|Перец сладкий зелёный|Green bell pepper|bolgar qalampir;болгарский перец;bell pepper|Peppers, sweet, green, raw
peppers, hot chili|chili_pepper|Achchiq qalampir|Острый перец|Chili pepper|;перец чили;chili|Peppers, hot chili, red, raw
garlic|garlic|Sarimsoq|Чеснок|Garlic|sarimsoqpiyoz;;|Garlic, raw
radishes|radish|Rediska|Редис|Radish|turp;редиска,редька;radishes|Radishes, raw
turnips|turnip|Sholg‘om|Репа|Turnip|;;turnips|Turnips, raw
beets|beet|Lavlagi|Свёкла|Beetroot|qizilcha;свекла;beets|Beets, raw
spinach|spinach|Ismaloq|Шпинат|Spinach|;;|Spinach, raw
lettuce|lettuce|Salat bargi|Салат листовой|Lettuce|;;|Lettuce, green leaf, raw
dill weed|dill|Shivit|Укроп|Dill|ukrop;;|Dill weed, fresh
parsley|parsley|Petrushka|Петрушка|Parsley|;;|Parsley, fresh
coriander (cilantro) leaves|coriander_leaves|Kashnich|Кинза|Cilantro|kinza;кориандр;coriander|Coriander (cilantro) leaves, raw
mushrooms|mushroom|Qo‘ziqorin|Грибы|Mushrooms|;шампиньоны;mushroom|Mushrooms, white, raw
corn, sweet|corn_sweet|Makkajo‘xori|Кукуруза|Sweet corn|;;corn|Corn, sweet, yellow, raw
peas, green|peas_green|Ko‘k no‘xat|Зелёный горошек|Green peas|;горошек;peas|Peas, green, raw
beef|beef|Mol go‘shti|Говядина|Beef|;;|Beef, ground, 80% lean meat / 20% fat, raw
lamb|lamb|Qo‘y go‘shti|Баранина|Lamb|;;mutton|Lamb, ground, raw
veal|veal|Buzoq go‘shti|Телятина|Veal|;;|Veal, composite of trimmed retail cuts, separable lean and fat, raw
pork|pork|Cho‘chqa go‘shti|Свинина|Pork|;;|Pork, fresh, composite of trimmed retail cuts (leg, loin, shoulder, and spareribs), separable lean and fat, raw
game meat, horse|horse|Ot go‘shti|Конина|Horse meat|qazi;;|Game meat, horse, raw
chicken|chicken|Tovuq go‘shti|Курица|Chicken|tovuq;курятина;|Chicken, broilers or fryers, meat and skin, raw
turkey|turkey|Kurka go‘shti|Индейка|Turkey|;;|Turkey, whole, meat and skin, raw
duck|duck|O‘rdak go‘shti|Утка|Duck|;;|Duck, domesticated, meat and skin, raw
fish, salmon|salmon|Losos|Лосось|Salmon|qizil baliq;сёмга,семга;|Fish, salmon, Atlantic, farmed, raw
fish, carp|carp|Zog‘ora baliq|Карп|Carp|sazan;сазан;|Fish, carp, raw
fish, catfish|catfish|Laqqa baliq|Сом|Catfish|;;|Fish, catfish, channel, wild, raw
fish, pike|pike|Cho‘rtan baliq|Щука|Pike|;;|Fish, pike, northern, raw
fish, trout|trout|Gulmohi (forel)|Форель|Trout|forel;;|Fish, trout, rainbow, farmed, raw
fish, tuna|tuna|Tunes|Тунец|Tuna|;;|Fish, tuna, fresh, yellowfin, raw
fish, mackerel|mackerel|Skumbriya|Скумбрия|Mackerel|;;|Fish, mackerel, Atlantic, raw
fish, herring|herring|Seld|Сельдь|Herring|;селёдка;|Fish, herring, Atlantic, raw
fish, cod|cod|Treska|Треска|Cod|;;|Fish, cod, Atlantic, raw
crustaceans, shrimp|shrimp|Krevetka|Креветки|Shrimp|;креветка;prawn|Crustaceans, shrimp, raw
mollusks, squid|squid|Kalmar|Кальмар|Squid|;;calamari|Mollusks, squid, mixed species, raw
milk|milk|Sut|Молоко|Milk|;;|Milk, whole, 3.25% milkfat, with added vitamin D
yogurt|yogurt|Qatiq (yogurt)|Йогурт (катык)|Yogurt|qatiq,yogurt;катык;yoghurt|Yogurt, plain, whole milk
yogurt, greek, plain, whole milk|suzma|Suzma (yunoncha yogurt)|Сюзьма (греческий йогурт)|Suzma (Greek-style strained yogurt)|suzma,yunon yogurti;сузьма,сузма,греческий йогурт;greek yogurt,strained yogurt|Yogurt, Greek, plain, whole milk
kefir|kefir|Kefir|Кефир|Kefir|;;|Kefir, lowfat, plain
cheese, cottage|cottage_cheese|Tvorog|Творог|Cottage cheese|;творог;|Cheese, cottage, creamed, large or small curd
cheese, feta|feta|Brinza (feta)|Брынза (фета)|Feta cheese|brinza;брынза;|Cheese, feta
cheese, cheddar|cheddar|Pishloq (chedder)|Сыр чеддер|Cheddar cheese|pishloq;сыр;cheese|Cheese, cheddar
cheese, mozzarella|mozzarella|Pishloq (motsarella)|Сыр моцарелла|Mozzarella|pishloq;сыр;cheese|Cheese, mozzarella, whole milk
cream, sour|sour_cream|Smetana|Сметана|Sour cream|;;|Cream, sour, cultured
cream|cream|Qaymoq|Сливки|Cream|;;|Cream, fluid, heavy whipping
butter|butter|Sariyog‘|Сливочное масло|Butter|saryog;масло;|Butter, salted
egg, whole|egg|Tuxum|Яйцо|Egg|;яйца;eggs|Egg, whole, raw, fresh
egg, white|egg_white|Tuxum oqi|Яичный белок|Egg white|;белок;|Egg, white, raw, fresh
egg, yolk|egg_yolk|Tuxum sarig‘i|Яичный желток|Egg yolk|;желток;|Egg, yolk, raw, fresh
egg, quail|egg_quail|Bedana tuxumi|Перепелиное яйцо|Quail egg|;;|Egg, quail, whole, fresh, raw
rice, white|rice_white|Guruch (oq)|Рис белый|White rice|guruch;рис;rice|Rice, white, long-grain, regular, raw, enriched
rice, brown|rice_brown|Guruch (qo‘ng‘ir)|Рис бурый|Brown rice|guruch;рис;rice|Rice, brown, long-grain, raw
buckwheat|buckwheat|Grechka|Гречка|Buckwheat|;гречневая крупа;|Buckwheat groats, roasted, dry
buckwheat groats|buckwheat|Grechka|Гречка|Buckwheat|;гречневая крупа;|Buckwheat groats, roasted, dry
oats|oats|Suli|Овёс|Oats|;овсянка,геркулес;oatmeal|Oats
cereals, oats|oatmeal|Suli bo‘tqasi|Овсяная каша|Oatmeal|;овсянка;porridge|
bulgur|bulgur|Bulg‘ur|Булгур|Bulgur|;;|Bulgur, dry
millet|millet|Tariq|Пшено|Millet|;;|Millet, raw
barley, pearled|barley|Arpa (perlovka)|Перловка|Pearl barley|arpa;ячмень;barley|Barley, pearled, raw
semolina|semolina|Manniy yormasi|Манка|Semolina|;манная крупа;|Semolina, enriched
wheat flour, white|flour_wheat|Bug‘doy uni|Пшеничная мука|Wheat flour|un;мука;flour|Wheat flour, white, all-purpose, enriched, bleached
wheat flour, whole-grain|flour_wholewheat|Kepakli un|Мука цельнозерновая|Whole-wheat flour|;;|Wheat flour, whole-grain
pasta|pasta|Makaron|Макароны|Pasta|;паста;|Pasta, dry, enriched
noodles, egg|noodles_egg|Lag‘mon ugrasi (tuxumli)|Лапша яичная|Egg noodles|ugra;лапша;noodles|Noodles, egg, dry, enriched
bread, white|bread_white|Oq non|Белый хлеб|White bread|non;хлеб,батон;bread|Bread, white, commercially prepared
bread, whole-wheat|bread_wholewheat|Kepakli non|Хлеб цельнозерновой|Whole-wheat bread|;;|Bread, whole-wheat, commercially prepared
bread, rye|bread_rye|Javdar non|Ржаной хлеб|Rye bread|qora non;чёрный хлеб;|Bread, rye
bread, pita|bread_pita|Pita non|Лаваш (пита)|Pita bread|lavash;лаваш;|Bread, pita, white, enriched
chickpeas|chickpea|No‘xat|Нут|Chickpeas|;;garbanzo|Chickpeas (garbanzo beans, bengal gram), mature seeds, raw
mung beans|mung_bean|Mosh|Маш|Mung beans|;;mung|Mung beans, mature seeds, raw
lentils|lentil|Yasmiq|Чечевица|Lentils|;;|Lentils, raw
beans, kidney|kidney_bean|Loviya|Фасоль|Kidney beans|;;beans|Beans, kidney, all types, mature seeds, raw
soybeans|soybean|Soya|Соя|Soybeans|;;|Soybeans, mature seeds, raw
peas, split|peas_split|Quruq no‘xat|Горох|Split peas|;;|
nuts, walnuts|walnut|Yong‘oq|Грецкий орех|Walnut|;орех;walnuts|Nuts, walnuts, english
nuts, almonds|almond|Bodom|Миндаль|Almonds|;;almond|Nuts, almonds
nuts, pistachio|pistachio|Pista|Фисташки|Pistachio|;фисташка;pistachios|Nuts, pistachio nuts, raw
nuts, hazelnuts|hazelnut|O‘rmon yong‘og‘i (funduk)|Фундук|Hazelnut|funduk;лесной орех;|Nuts, hazelnuts or filberts
nuts, cashew|cashew|Keshyu|Кешью|Cashew|;;|Nuts, cashew nuts, raw
peanuts|peanut|Yer yong‘oq|Арахис|Peanuts|;;peanut|Peanuts, all types, raw
seeds, sunflower|sunflower_seeds|Kungaboqar pistasi|Семечки подсолнуха|Sunflower seeds|pista;семечки;|Seeds, sunflower seed kernels, dried
seeds, sesame|sesame|Kunjut|Кунжут|Sesame|;;|Seeds, sesame seeds, whole, dried
seeds, pumpkin|pumpkin_seeds|Qovoq urug‘i|Тыквенные семечки|Pumpkin seeds|;;|Seeds, pumpkin and squash seed kernels, dried
oil, cottonseed|oil_cottonseed|Paxta yog‘i|Хлопковое масло|Cottonseed oil|;;|Oil, cottonseed, salad or cooking
oil, sunflower|oil_sunflower|Kungaboqar yog‘i|Подсолнечное масло|Sunflower oil|;;|Oil, sunflower, linoleic, (approx. 65%)
oil, olive|oil_olive|Zaytun yog‘i|Оливковое масло|Olive oil|;;|Oil, olive, salad or cooking
oil, corn|oil_corn|Makkajo‘xori yog‘i|Кукурузное масло|Corn oil|;;|Oil, corn, industrial and retail, all purpose salad or cooking
lard|lard|Cho‘chqa yog‘i|Свиной жир (лярд)|Lard|;сало;|Lard
lamb, australian, imported, fresh, separable fat|lamb_tallow|Qo‘y yog‘i (dumba)|Бараний жир (курдюк)|Lamb fat|dumba;курдюк;mutton fat|Lamb, Australian, imported, fresh, separable fat, raw
beef, variety meats and by-products, liver|beef_liver|Mol jigari|Говяжья печень|Beef liver|jigar;печень;liver|Beef, variety meats and by-products, liver, raw
sugars, granulated|sugar|Shakar|Сахар|Sugar|;;|Sugars, granulated
honey|honey|Asal|Мёд|Honey|;мед;|Honey
jams and preserves|jam|Murabbo|Варенье|Jam|;джем;|Jams and preserves
candies, milk chocolate|chocolate_milk|Shokolad (sutli)|Молочный шоколад|Milk chocolate|shokolad;шоколад;chocolate|Candies, milk chocolate
chocolate, dark|chocolate_dark|Qora shokolad|Тёмный шоколад|Dark chocolate|shokolad;шоколад;chocolate|Chocolate, dark, 70-85% cacao solids
halvah|halva|Holva|Халва|Halva|;;halva|
ice creams|ice_cream|Muzqaymoq|Мороженое|Ice cream|;;|Ice creams, vanilla
beverages, tea, black|tea_black|Qora choy|Чёрный чай|Black tea|choy;чай;tea|Beverages, tea, black, brewed, prepared with tap water
beverages, tea, green|tea_green|Ko‘k choy|Зелёный чай|Green tea|choy;чай;tea|Beverages, tea, green, brewed, regular
beverages, coffee|coffee|Qahva|Кофе|Coffee|kofe;;|Beverages, coffee, brewed, prepared with tap water
beverages, carbonated, cola|cola|Kola|Кола|Cola|;;soda|Beverages, carbonated, cola, regular
beverages, water, tap|water|Suv|Вода|Water|;;|Beverages, water, tap, drinking
grape leaves|grape_leaves|Uzum bargi|Виноградные листья|Grape leaves|;;vine leaves|Grape leaves, raw
leavening agents, yeast|yeast|Xamirturush|Дрожжи|Yeast|;;|Leavening agents, yeast, baker's, active dry
wheat, hard red winter|wheat_grain|Bug‘doy (don)|Пшеница (зерно)|Wheat grain|bug‘doy;пшеница;wheat|Wheat, hard red winter
salt, table|salt|Tuz|Соль|Salt|;;|Salt, table
spices, cumin seed|cumin|Zira|Зира (кумин)|Cumin|;кумин;|Spices, cumin seed
spices, coriander seed|coriander_seed|Kashnich urug‘i|Кориандр (семена)|Coriander seed|;;|Spices, coriander seed
spices, pepper, black|black_pepper|Qora murch|Чёрный перец|Black pepper|murch;перец;pepper|Spices, pepper, black
spices, pepper, red or cayenne|red_pepper|Qizil qalampir (kukun)|Красный перец|Red pepper|;;cayenne|Spices, pepper, red or cayenne
spices, paprika|paprika|Paprika|Паприка|Paprika|;;|Spices, paprika
spices, turmeric|turmeric|Zarchava|Куркума|Turmeric|;;|Spices, turmeric, ground
vinegar|vinegar|Sirka|Уксус|Vinegar|;;|Vinegar, distilled
mayonnaise|mayonnaise|Mayonez|Майонез|Mayonnaise|;;mayo|
catsup|ketchup|Ketchup|Кетчуп|Ketchup|;;catsup|Catsup
tomato products, canned, paste|tomato_paste|Tomat pastasi|Томатная паста|Tomato paste|;;|Tomato products, canned, paste, without salt added
"""
foods = []
for line in ROWS.strip().splitlines():
    p = line.split("|")
    if len(p) != 7:
        sys.exit(f"bad row: {line}")
    match, key, uz, ru, en, syn, canonical = p
    su, sr, se = (syn.split(";") + ["", "", ""])[:3]
    sp = lambda s: [x.strip() for x in s.split(",") if x.strip()]
    foods.append({"match": match, "key": key, "uz": uz, "ru": ru, "en": en,
                  "synonyms": {"uz": sp(su), "ru": sp(sr), "en": sp(se)},
                  "canonical": canonical or None})
prep = {
 "raw": ["xom", "в сыром виде"], "boiled": ["qaynatilgan", "в варёном виде"], "steamed": ["bug‘da pishirilgan", "на пару"],
 "baked": ["pechda pishirilgan", "в запечённом виде"], "roasted": ["qovurilgan (pechda)", "в жареном виде (духовка)"],
 "fried": ["yog‘da qovurilgan", "в жареном виде"], "deep_fried": ["ko‘p yog‘da qovurilgan", "во фритюре"],
 "grilled": ["grilda pishirilgan", "на гриле"], "broiled": ["grilda pishirilgan", "на гриле"],
 "stewed": ["dimlangan", "в тушёном виде"], "braised": ["dimlangan", "в тушёном виде"], "poached": ["suvda pishirilgan", "в припущенном виде"],
 "scrambled": ["quymoq (skrembl)", "болтунья"], "microwaved": ["mikroto‘lqinda pishirilgan", "в микроволновке"],
 "dried": ["quritilgan", "в сушёном виде"], "canned": ["konservalangan", "консервы"], "frozen": ["muzlatilgan", "в замороженном виде"],
 "smoked": ["dudlangan", "в копчёном виде"], "cooked": ["pishirilgan", "в приготовленном виде"], "prepared": ["tayyorlangan", "в готовом виде"],
}
json.dump({"prep_states": {k: {"uz": v[0], "ru": v[1]} for k, v in prep.items()}, "foods": foods},
          open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(foods), "foods")
