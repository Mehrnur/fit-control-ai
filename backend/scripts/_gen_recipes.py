"""Generator for data/uzbek_recipes.json — DRAFT recipe proportions (culinary quantities, not nutrient data).
Nutrients are always calculated from official ingredient records. Every recipe is quality C,
is_estimated=true, until its final weight is measured by weighing a real batch."""
import json, sys
# ingredient tuple: (key, grams, name_uz, state|None, retention)
def I(key, g, uz, state=None, ret=1.0): return {"key": key, "g": g, "name_uz": uz, "state": state, "retention": ret}
DOUGH = lambda flour, water, salt=6: [I("flour_wheat", flour, "Un"), I("water", water, "Suv"), I("salt", salt, "Tuz")]
R = []
def add(dish, code, uz, ru, en, var_uz, var_ru, var_en, method_uz, method_ru, method_en, ings, yield_factor,
        serving_g, region=None, piece_g=None):
    R.append(dict(dish_key=dish, code=code, name_uz=uz, name_ru=ru, name_en=en, variant_uz=var_uz,
                  variant_ru=var_ru, variant_en=var_en, region=region, cooking_method_uz=method_uz,
                  cooking_method_ru=method_ru, cooking_method_en=method_en, ingredients=ings,
                  yield_factor_estimate=yield_factor, serving_weight_g=serving_g, piece_weight_g=piece_g))

OSH_M = ("Go‘sht va piyoz yog‘da qovuriladi, sabzi qo‘shib zirvak tayyorlanadi, guruch solinib dimlanadi.",
         "Мясо и лук обжариваются в масле, добавляется морковь (зирвак), затем рис, блюдо доводится под крышкой.",
         "Meat and onion fried in oil, carrots added (zirvak), rice layered on top and steamed under a lid.")
def osh(code, var, ru, en, meat_key, meat_uz, meat_g, oil_g, extra=(), chickpea=True, region=None, onion=300):
    ings = [I("rice_white", 1000, "Guruch", "raw"), I(meat_key, meat_g, meat_uz, "raw"),
            I("carrot", 1000, "Sabzi", "raw"), I("onion", onion, "Piyoz", "raw"),
            I("oil_cottonseed", oil_g, "Paxta yog‘i"), *extra,
            I("garlic", 100, "Sarimsoq", "raw"), I("cumin", 5, "Zira"), I("salt", 25, "Tuz"),
            I("water", 1500, "Suv")]
    if chickpea:
        ings.insert(5, I("chickpea", 150, "No‘xat (quruq)", "raw"))
    add("osh", code, "Osh", "Плов", "Plov (osh)", var, ru, en, *OSH_M, ings, 0.9, 350, region)

osh("osh_toshkent", "Toshkentcha", "Ташкентский", "Tashkent style", "lamb", "Qo‘y go‘shti", 800, 300, region="Toshkent")
osh("osh_samarqand", "Samarqandcha", "Самаркандский", "Samarkand style", "lamb", "Qo‘y go‘shti", 1000, 250, chickpea=False, region="Samarqand", onion=200)
osh("osh_low_fat", "Yog‘i kam", "Низкожирный", "Low-fat", "beef", "Mol go‘shti", 700, 120)
osh("osh_high_fat", "Yog‘i ko‘p", "Жирный", "High-fat", "lamb", "Qo‘y go‘shti", 800, 400, extra=[I("lamb_tallow", 150, "Dumba yog‘i")])
osh("osh_beef", "Mol go‘shtli", "С говядиной", "With beef", "beef", "Mol go‘shti", 800, 300)
osh("osh_lamb", "Qo‘y go‘shtli", "С бараниной", "With lamb", "lamb", "Qo‘y go‘shti", 800, 300)

add("manti", "manti_lamb", "Manti", "Манты", "Manti", "Qo‘y go‘shtli", "С бараниной", "With lamb",
    "Yupqa xamirga qiyma-piyoz solinib, mantiqasqonda bug‘da pishiriladi.", "Тонкое тесто с фаршем и луком, готовятся на пару в мантоварке.", "Thin dough parcels with minced meat and onion, steamed.",
    DOUGH(500, 220, 6) + [I("egg", 50, "Tuxum", "raw"), I("lamb", 700, "Qo‘y go‘shti", "raw"), I("onion", 700, "Piyoz", "raw"),
    I("lamb_tallow", 100, "Dumba yog‘i"), I("salt", 15, "Tuz"), I("black_pepper", 3, "Qora murch"), I("cumin", 3, "Zira")], 0.85, 250, piece_g=50)
add("manti", "manti_pumpkin", "Manti", "Манты", "Manti", "Qovoqli", "С тыквой", "With pumpkin",
    "Qovoq va piyoz to‘ldirilgan manti, bug‘da pishiriladi.", "Манты с тыквой и луком, на пару.", "Pumpkin and onion manti, steamed.",
    DOUGH(500, 220, 6) + [I("pumpkin", 900, "Qovoq", "raw"), I("onion", 300, "Piyoz", "raw"),
    I("lamb_tallow", 80, "Dumba yog‘i"), I("salt", 12, "Tuz"), I("black_pepper", 3, "Qora murch")], 0.85, 250, piece_g=50)
add("somsa", "somsa_tandir", "Somsa", "Самса", "Samsa", "Tandir somsa (go‘shtli)", "Тандырная (с мясом)", "Tandoor, meat",
    "Qatlamali xamirga go‘sht-piyoz solinib, tandirda yopiladi.", "Слоёное тесто с мясом и луком, выпекается в тандыре.", "Layered dough with meat and onion, baked in a tandoor.",
    DOUGH(500, 250, 8) + [I("butter", 100, "Sariyog‘"), I("lamb", 500, "Qo‘y go‘shti", "raw"), I("onion", 400, "Piyoz", "raw"),
    I("lamb_tallow", 100, "Dumba yog‘i"), I("salt", 10, "Tuz"), I("black_pepper", 3, "Qora murch"), I("cumin", 3, "Zira"),
    I("egg_yolk", 20, "Tuxum sarig‘i", "raw")], 0.8, 120, piece_g=120)
add("lagmon", "lagmon_classic", "Lag‘mon", "Лагман", "Lagman", "Klassik (cho‘zma)", "Классический", "Classic pulled noodles",
    "Cho‘zma ugra qaynatiladi; go‘sht va sabzavotlardan vaja tayyorlanib ustiga quyiladi.", "Тянутая лапша отваривается, сверху соус-ваджа из мяса и овощей.", "Hand-pulled noodles boiled and topped with meat-vegetable sauce (vaja).",
    DOUGH(500, 220, 8) + [I("beef", 500, "Mol go‘shti", "raw"), I("oil_cottonseed", 100, "Paxta yog‘i"), I("onion", 200, "Piyoz", "raw"),
    I("bell_pepper_red", 200, "Bolg‘ar qalampiri", "raw"), I("tomato", 300, "Pomidor", "raw"), I("carrot", 150, "Sabzi", "raw"),
    I("radish", 150, "Turp", "raw"), I("garlic", 30, "Sarimsoq", "raw"), I("tomato_paste", 30, "Tomat pastasi"),
    I("water", 1000, "Suv"), I("salt", 12, "Tuz")], 0.85, 450)
add("shorva", "shorva_lamb", "Sho‘rva", "Шурпа", "Shurpa", "Qo‘y go‘shtli (qaynatma)", "Из баранины (отварная)", "Boiled lamb",
    "Go‘sht va sabzavotlar suvda sekin qaynatiladi.", "Мясо и овощи медленно варятся в воде.", "Meat and vegetables simmered slowly in water.",
    [I("lamb", 600, "Qo‘y go‘shti", "raw"), I("potato", 600, "Kartoshka", "raw"), I("carrot", 300, "Sabzi", "raw"),
     I("onion", 200, "Piyoz", "raw"), I("tomato", 200, "Pomidor", "raw"), I("bell_pepper_red", 150, "Bolg‘ar qalampiri", "raw"),
     I("chickpea", 100, "No‘xat (quruq)", "raw"), I("water", 3000, "Suv"), I("salt", 20, "Tuz")], 0.8, 450)
add("shorva", "shorva_qovurma", "Sho‘rva", "Шурпа", "Shurpa", "Qovurma sho‘rva", "Жареная шурпа", "Fried-base shurpa",
    "Go‘sht va piyoz avval yog‘da qovuriladi, so‘ng suv va sabzavotlar qo‘shib qaynatiladi.", "Мясо и лук сначала обжариваются, затем варятся с водой и овощами.", "Meat and onion fried first, then simmered with water and vegetables.",
    [I("lamb", 600, "Qo‘y go‘shti", "raw"), I("oil_cottonseed", 80, "Paxta yog‘i"), I("potato", 600, "Kartoshka", "raw"),
     I("carrot", 300, "Sabzi", "raw"), I("onion", 250, "Piyoz", "raw"), I("tomato", 250, "Pomidor", "raw"),
     I("water", 2800, "Suv"), I("salt", 20, "Tuz")], 0.8, 450)
add("mastava", "mastava_classic", "Mastava", "Мастава", "Mastava", "Klassik", "Классическая", "Classic",
    "Go‘sht va sabzavotlar qovurilib, guruch va suv qo‘shib qaynatiladi; qatiq bilan tortiladi.", "Мясо и овощи обжариваются, затем варятся с рисом; подаётся с катыком.", "Meat and vegetables fried, then simmered with rice; served with yogurt.",
    [I("rice_white", 200, "Guruch", "raw"), I("beef", 400, "Mol go‘shti", "raw"), I("oil_cottonseed", 80, "Paxta yog‘i"),
     I("onion", 150, "Piyoz", "raw"), I("carrot", 200, "Sabzi", "raw"), I("potato", 300, "Kartoshka", "raw"),
     I("tomato", 200, "Pomidor", "raw"), I("water", 2500, "Suv"), I("salt", 18, "Tuz"), I("yogurt", 150, "Qatiq")], 0.85, 450)
add("norin", "norin_horse", "Norin", "Нарын", "Naryn", "Ot go‘shtli", "С кониной", "With horse meat",
    "Qaynatilgan go‘sht va qaynatilgan xamir mayda to‘g‘ralib, piyoz va murch bilan aralashtiriladi.", "Отварное мясо и отварное тесто мелко нарезаются, смешиваются с луком и перцем.", "Boiled meat and boiled dough finely cut, mixed with onion and pepper.",
    DOUGH(500, 180, 6) + [I("egg", 50, "Tuxum", "raw"), I("horse", 700, "Ot go‘shti", "raw"), I("onion", 150, "Piyoz", "raw"),
    I("black_pepper", 3, "Qora murch"), I("salt", 10, "Tuz")], 0.75, 250)
add("norin", "norin_beef", "Norin", "Нарын", "Naryn", "Mol go‘shtli", "С говядиной", "With beef",
    "Qaynatilgan go‘sht va xamir mayda to‘g‘ralib aralashtiriladi.", "Отварное мясо и тесто мелко нарезаются.", "Boiled meat and dough finely cut and mixed.",
    DOUGH(500, 180, 6) + [I("egg", 50, "Tuxum", "raw"), I("beef", 700, "Mol go‘shti", "raw"), I("onion", 150, "Piyoz", "raw"),
    I("black_pepper", 3, "Qora murch"), I("salt", 10, "Tuz")], 0.75, 250)
SH_M = ("Go‘sht piyoz, tuz va ziravorlarda marinadlanib, ko‘mirda pishiriladi.", "Мясо маринуется с луком и специями, жарится на углях.", "Meat marinated with onion and spices, grilled over charcoal.")
add("shashlik", "shashlik_lamb", "Shashlik", "Шашлык", "Shashlik", "Qo‘y go‘shtli", "Из баранины", "Lamb", *SH_M,
    [I("lamb", 1000, "Qo‘y go‘shti", "raw"), I("lamb_tallow", 150, "Dumba yog‘i", None, 0.6), I("onion", 300, "Piyoz (marinad)", "raw", 0.3),
     I("vinegar", 30, "Sirka", None, 0.3), I("salt", 20, "Tuz", None, 0.7), I("black_pepper", 5, "Qora murch"), I("cumin", 5, "Zira")], 0.65, 200, piece_g=50)
add("shashlik", "shashlik_beef", "Shashlik", "Шашлык", "Shashlik", "Mol go‘shtli", "Из говядины", "Beef", *SH_M,
    [I("beef", 1000, "Mol go‘shti", "raw"), I("onion", 300, "Piyoz (marinad)", "raw", 0.3), I("vinegar", 30, "Sirka", None, 0.3),
     I("salt", 20, "Tuz", None, 0.7), I("black_pepper", 5, "Qora murch"), I("cumin", 5, "Zira")], 0.65, 200, piece_g=50)
add("chuchvara", "chuchvara_boiled", "Chuchvara", "Чучвара", "Chuchvara", "Qaynatilgan", "Отварная", "Boiled",
    "Mayda go‘shtli chuchvara suvda qaynatiladi.", "Мелкие пельмени с мясом отвариваются в воде.", "Small meat dumplings boiled in water.",
    DOUGH(400, 150, 6) + [I("egg", 50, "Tuxum", "raw"), I("beef", 500, "Mol go‘shti", "raw"), I("onion", 300, "Piyoz", "raw"),
    I("salt", 10, "Tuz"), I("black_pepper", 3, "Qora murch")], 1.05, 300, piece_g=10)
add("dimlama", "dimlama_classic", "Dimlama", "Димляма", "Dimlama", "Klassik", "Классическая", "Classic",
    "Go‘sht va sabzavotlar qatlam-qatlam qilib, o‘z sharbatida dimlanadi.", "Мясо и овощи укладываются слоями и тушатся в собственном соку.", "Meat and vegetables layered and braised in their own juices.",
    [I("lamb", 700, "Qo‘y go‘shti", "raw"), I("potato", 800, "Kartoshka", "raw"), I("carrot", 400, "Sabzi", "raw"),
     I("onion", 300, "Piyoz", "raw"), I("cabbage", 800, "Karam", "raw"), I("tomato", 300, "Pomidor", "raw"),
     I("bell_pepper_red", 300, "Bolg‘ar qalampiri", "raw"), I("eggplant", 300, "Baqlajon", "raw"),
     I("oil_cottonseed", 60, "Paxta yog‘i"), I("garlic", 40, "Sarimsoq", "raw"), I("salt", 25, "Tuz")], 0.85, 400)
add("qozon_kabob", "qozon_kabob_lamb", "Qozon kabob", "Казан-кабоб", "Kazan kabob", "Qo‘y go‘shti va kartoshka", "Баранина с картофелем", "Lamb with potatoes",
    "Go‘sht qozonda qovurilib, kartoshka alohida yog‘da qovurilib qo‘shiladi.", "Мясо обжаривается в казане, картофель жарится отдельно и добавляется.", "Meat fried in a kazan, potatoes fried separately and combined.",
    [I("lamb", 1000, "Qo‘y go‘shti", "raw"), I("potato", 1000, "Kartoshka", "raw"), I("oil_cottonseed", 250, "Paxta yog‘i", None, 0.6),
     I("onion", 200, "Piyoz", "raw"), I("salt", 20, "Tuz"), I("cumin", 5, "Zira")], 0.7, 350)
add("dolma", "dolma_grape_leaves", "Do‘lma", "Долма", "Dolma", "Uzum bargida", "В виноградных листьях", "In grape leaves",
    "Uzum bargiga qiyma va guruch o‘ralib, suvda dimlanadi.", "Фарш с рисом заворачивается в виноградные листья и тушится.", "Minced meat and rice wrapped in grape leaves and braised.",
    [I("grape_leaves", 250, "Uzum bargi", "raw"), I("beef", 500, "Mol go‘shti", "raw"), I("rice_white", 150, "Guruch", "raw"),
     I("onion", 200, "Piyoz", "raw"), I("tomato_paste", 30, "Tomat pastasi"), I("oil_cottonseed", 40, "Paxta yog‘i"),
     I("salt", 12, "Tuz"), I("black_pepper", 3, "Qora murch"), I("water", 600, "Suv")], 0.75, 250, piece_g=35)
add("moshxorda", "moshxorda_classic", "Moshxo‘rda", "Машхурда", "Mashkhurda", "Klassik", "Классическая", "Classic",
    "Mosh, guruch, go‘sht va sabzavotlardan qaynatilgan quyuq sho‘rva.", "Густой суп из маша, риса, мяса и овощей.", "Thick soup of mung beans, rice, meat and vegetables.",
    [I("mung_bean", 250, "Mosh", "raw"), I("rice_white", 150, "Guruch", "raw"), I("beef", 300, "Mol go‘shti", "raw"),
     I("oil_cottonseed", 60, "Paxta yog‘i"), I("onion", 150, "Piyoz", "raw"), I("carrot", 150, "Sabzi", "raw"),
     I("potato", 200, "Kartoshka", "raw"), I("tomato", 150, "Pomidor", "raw"), I("water", 2500, "Suv"), I("salt", 18, "Tuz")], 0.85, 450)
add("gumma", "gumma_liver", "Gumma", "Гумма", "Gumma", "Jigarli, qovurilgan", "С печенью, жареная", "Fried, liver filling",
    "Xamirturushli xamirga jigar-go‘sht solinib, ko‘p yog‘da qovuriladi.", "Дрожжевое тесто с печенью и мясом, жарится во фритюре.", "Yeast dough with liver and meat filling, deep-fried.",
    DOUGH(500, 250, 8) + [I("yeast", 8, "Xamirturush"), I("beef_liver", 300, "Mol jigari", "raw"), I("beef", 200, "Mol go‘shti", "raw"),
    I("onion", 200, "Piyoz", "raw"), I("salt", 8, "Tuz"), I("oil_cottonseed", 300, "Paxta yog‘i (qovurish uchun)", None, 0.2)], 0.9, 200, piece_g=100)
add("beshbarmoq", "beshbarmoq_horse", "Beshbarmoq", "Бешбармак", "Beshbarmak", "Ot go‘shtli", "С кониной", "With horse meat",
    "Qaynatilgan go‘sht va keng to‘rtburchak xamir, piyozli sous bilan.", "Отварное мясо с широкими листами теста и луковым соусом.", "Boiled meat with wide dough sheets and onion sauce.",
    DOUGH(500, 200, 6) + [I("egg", 50, "Tuxum", "raw"), I("horse", 1000, "Ot go‘shti", "raw"), I("onion", 200, "Piyoz", "raw"),
    I("salt", 20, "Tuz"), I("black_pepper", 3, "Qora murch")], 0.8, 350)
add("halim", "halim_classic", "Halim", "Халим", "Halim", "Klassik", "Классический", "Classic",
    "Bug‘doy va go‘sht uzoq qaynatilib, bir xil massa bo‘lguncha eziladi.", "Пшеница и мясо долго варятся и перетираются в однородную массу.", "Wheat and meat simmered for hours and beaten smooth.",
    [I("wheat_grain", 500, "Bug‘doy"), I("lamb", 700, "Qo‘y go‘shti", "raw"), I("water", 3000, "Suv"),
     I("salt", 20, "Tuz"), I("butter", 80, "Sariyog‘")], 0.6, 350)
add("qovurma", "qovurma_lamb", "Qovurma", "Ковурма", "Kovurma", "Qo‘y go‘shtli", "Из баранины", "Lamb",
    "Go‘sht piyoz bilan yog‘da qovuriladi.", "Мясо обжаривается в масле с луком.", "Meat fried in oil with onion.",
    [I("lamb", 1000, "Qo‘y go‘shti", "raw"), I("oil_cottonseed", 150, "Paxta yog‘i"), I("onion", 300, "Piyoz", "raw"),
     I("salt", 15, "Tuz"), I("black_pepper", 3, "Qora murch")], 0.7, 200)
add("tuxum_barak", "tuxum_barak_classic", "Tuxum barak", "Тухум барак", "Tukhum barak", "Klassik", "Классический", "Classic",
    "Xamir ichiga tuxum-sut aralashmasi quyilib, suvda qaynatiladi; sariyog‘ bilan tortiladi.", "Тесто с начинкой из яиц и молока отваривается; подаётся с маслом.", "Dough parcels filled with egg-milk mixture, boiled, served with butter.",
    DOUGH(300, 130, 4) + [I("egg", 400, "Tuxum", "raw"), I("milk", 150, "Sut"), I("butter", 50, "Sariyog‘"), I("salt", 5, "Tuz")], 1.0, 250, piece_g=40)
add("goshtli_pirog", "goshtli_pirog_baked", "Go‘shtli pirog", "Пирог с мясом", "Meat pie", "Pechda pishirilgan", "Печёный", "Baked",
    "Xamirturushli xamirga qiyma-piyoz solinib, pechda pishiriladi.", "Дрожжевое тесто с мясным фаршем и луком, выпекается в духовке.", "Yeast dough with minced meat and onion, oven-baked.",
    [I("flour_wheat", 500, "Un"), I("milk", 250, "Sut"), I("egg", 50, "Tuxum", "raw"), I("butter", 80, "Sariyog‘"),
     I("sugar", 15, "Shakar"), I("yeast", 8, "Xamirturush"), I("salt", 10, "Tuz"), I("beef", 400, "Mol go‘shti", "raw"),
     I("onion", 200, "Piyoz", "raw"), I("black_pepper", 2, "Qora murch")], 0.85, 150)
add("sutli_botqa", "sutli_botqa_rice", "Sutli bo‘tqa", "Молочная каша", "Milk porridge", "Guruchli", "Рисовая", "Rice",
    "Guruch suv va sutda qaynatiladi, shakar va sariyog‘ qo‘shiladi.", "Рис варится в воде и молоке, добавляются сахар и масло.", "Rice simmered in water and milk, sugar and butter added.",
    [I("rice_white", 200, "Guruch", "raw"), I("milk", 1000, "Sut"), I("water", 400, "Suv"), I("sugar", 40, "Shakar"),
     I("butter", 30, "Sariyog‘"), I("salt", 3, "Tuz")], 0.8, 300)

# --- non, salatlar, ichimliklar, kabob, baliq (DRAFT proportions, quality C, estimated) ---
add("non", "obi_non", "Obi non", "Лепёшка оби-нон", "Obi non (flatbread)", "Tandir non", "Тандырная", "Tandoor",
    "Xamirturushli xamir yumaloq yoyilib, tandirda yopiladi.", "Дрожжевое тесто раскатывается в круглую лепёшку и выпекается в тандыре.", "Yeast dough shaped into a round flatbread and baked in a tandoor.",
    [I("flour_wheat", 1000, "Un"), I("water", 600, "Suv"), I("yeast", 10, "Xamirturush"), I("salt", 18, "Tuz")], 0.82, 100, piece_g=350)
add("non", "patir", "Patir non", "Патир", "Patir", "Sutli-sariyog‘li", "На молоке и масле", "Milk and butter",
    "Sut va sariyog‘ qo‘shilgan xamirdan tandirda yopiladigan qalin non.", "Плотная лепёшка на молоке и масле, выпекается в тандыре.", "Rich flatbread with milk and butter, baked in a tandoor.",
    [I("flour_wheat", 1000, "Un"), I("milk", 300, "Sut"), I("water", 200, "Suv"), I("butter", 200, "Sariyog‘"),
     I("yeast", 8, "Xamirturush"), I("salt", 15, "Tuz")], 0.85, 100, piece_g=400)
add("salat", "achchiq_chuchuk", "Achchiq-chuchuk", "Ачичук", "Achichuk salad", "Klassik", "Классический", "Classic",
    "Pomidor va piyoz yupqa to‘g‘raladi, achchiq qalampir va tuz qo‘shiladi.", "Помидоры и лук тонко нарезаются, добавляются острый перец и соль.", "Thinly sliced tomato and onion with hot pepper and salt.",
    [I("tomato", 500, "Pomidor", "raw"), I("onion", 150, "Piyoz", "raw"), I("chili_pepper", 10, "Achchiq qalampir", "raw"),
     I("salt", 5, "Tuz"), I("black_pepper", 1, "Qora murch")], 1.0, 150)
add("chalop", "chalop_classic", "Chalop", "Чалоп", "Chalop (cold yogurt soup)", "Klassik", "Классический", "Classic",
    "Qatiq suv bilan suyultiriladi, bodring va ko‘katlar qo‘shiladi.", "Катык разбавляется водой, добавляются огурцы и зелень.", "Yogurt thinned with water, with cucumber and herbs.",
    [I("yogurt", 500, "Qatiq"), I("water", 500, "Suv"), I("cucumber", 200, "Bodring", "raw"), I("dill", 10, "Shivit"),
     I("coriander_leaves", 10, "Kashnich", "raw"), I("salt", 5, "Tuz")], 1.0, 300)
add("ayron", "ayron_classic", "Ayron", "Айран", "Ayran", "Klassik", "Классический", "Classic",
    "Qatiq sovuq suv va tuz bilan aralashtiriladi.", "Катык смешивается с холодной водой и солью.", "Yogurt mixed with cold water and salt.",
    [I("yogurt", 500, "Qatiq"), I("water", 500, "Suv"), I("salt", 3, "Tuz")], 1.0, 250)
add("kabob", "lyulya_kabob", "Lyulya kabob", "Люля-кебаб", "Lula kebab", "Qiymali", "Из фарша", "Minced meat",
    "Qiyma piyoz va dumba yog‘i bilan aralashtirilib, sixda cho‘g‘da pishiriladi.", "Фарш с луком и курдючным жиром жарится на шампурах на углях.", "Minced meat with onion and tail fat, grilled on skewers.",
    [I("lamb", 1000, "Qo‘y go‘shti (qiyma)", "raw"), I("onion", 300, "Piyoz", "raw"), I("lamb_tallow", 100, "Dumba yog‘i"),
     I("salt", 15, "Tuz"), I("black_pepper", 3, "Qora murch"), I("cumin", 3, "Zira")], 0.7, 160, piece_g=80)
add("kabob", "tovuq_shashlik", "Tovuq shashlik", "Шашлык из курицы", "Chicken shashlik", "Marinadlangan", "Маринованный", "Marinated",
    "Tovuq go‘shti piyoz va qatiqda marinadlanib, sixda cho‘g‘da pishiriladi.", "Курица маринуется в луке и катыке, жарится на шампурах.", "Chicken marinated in onion and yogurt, grilled on skewers.",
    [I("chicken", 1000, "Tovuq go‘shti", "raw"), I("onion", 200, "Piyoz (marinad)", "raw", 0.3),
     I("yogurt", 100, "Qatiq (marinad)", None, 0.5), I("salt", 15, "Tuz"), I("black_pepper", 3, "Qora murch")], 0.7, 200, piece_g=100)
add("baliq", "baliq_qovurma", "Baliq qovurma", "Жареная рыба", "Fried fish", "Zog‘ora baliq", "Карп", "Carp",
    "Baliq unga belanib, yog‘da qovuriladi.", "Рыба обваливается в муке и жарится в масле.", "Fish dredged in flour and pan-fried.",
    [I("carp", 1000, "Zog‘ora baliq", "raw"), I("flour_wheat", 50, "Un"), I("oil_cottonseed", 150, "Paxta yog‘i (qovurish uchun)", None, 0.3),
     I("salt", 15, "Tuz")], 0.8, 200)
json.dump({"_note": __doc__, "recipes": R}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(R), "recipes,", len({r['dish_key'] for r in R}), "dishes")
