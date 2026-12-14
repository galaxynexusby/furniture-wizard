# Interview Question Templates (`furniture-wizard`)

Use these Russian `ask_question` cards during Stage 1. Always adapt `(Recommended)` to the
actual attached sketch and **omit** any question already answered by the user or clearly
inapplicable (e.g., omit facade questions for an open shelf or simple desk).

Note: `ask_question` automatically adds numbering and an `Other` free-text option — NEVER
include `"Другое"` or manual numbers in `options`.

---

## Round 1 — Deliverables, Materials & Facade Style

### Q1. Режим выпуска
- **question**: `Что нужно получить на выходе по этому эскизу?`
- **options**:
  - `(Recommended) Полный комплект: 3D-модель SketchUp (OpenCutList) + все документы (PROraspil XLSX, БАЗИС XML, CSV, карты раскроя + бирки)`
  - `Только документы, раскрой и смета (быстро, без запуска SketchUp, с проверкой 3D-коллизий)`
  - `Только 3D-модель SketchUp под OpenCutList (без генерации раскроя и бланков)`

### Q2. Материал корпуса (ЛДСП Egger 18 мм)
- **question**: `Какой основной декор ЛДСП Egger 18 мм выбрать для корпуса?`
- **options** *(re-order to put best sketch match first with `(Recommended)`)*:
  - `(Recommended) Дуб Бардолино натуральный — H1145 ST10 (30 BYN/м², текстура дерева)`
  - `Дуб Гамильтон натуральный — H3303 ST10 (37.5 BYN/м², тёплый дуб)`
  - `Орех Дижон натуральный — H3734 ST9 (30 BYN/м², тёмное дерево)`
  - `Белый премиум — W1000 ST9 (30 BYN/м², гладкий белый)`
  - `Кашемир серый — U702 ST9 (31 BYN/м², тёплый серый)`
  - `Бетон Чикаго светло-серый — F186 ST9 (36 BYN/м², лофт)`

*(All 21 PROraspil.by Egger decors are supported in `tools/furniture_bom/catalog.py`; if the user types any code in "Other", map directly to its `egger_*_18` ID.)*

### Q3. Материал фасадов *(skip if no doors/drawers on sketch)*
- **question**: `Из какого материала сделать фасады (ящики / дверцы)?`
- **options**:
  - `(Recommended) Белый премиум — W1000 ST9 18 мм (контрастные светлые фасады)`
  - `В цвет корпуса (тот же декор ЛДСП 18 мм)`
  - `Светло-серый — U708 ST9 18 мм`
  - `Кашемир серый — U702 ST9 18 мм`
  - `Чёрный — U999 ST2 18 мм`

### Q4. Посадка фасадов и кромка видимых торцов
- **question**: `Какой тип фасадов и толщину кромки ПВХ использовать?`
- **options**:
  - `(Recommended) Вкладные фасады (зазоры 2/4 мм) + кромка ПВХ 2 мм на видимых торцах, 1 мм на тыльных`
  - `Накладные фасады (зазор 3 мм) + кромка ПВХ 2 мм на видимых торцах, 1 мм на тыльных`
  - `Вкладные фасады + экономичная кромка ПВХ 1 мм по всем видимым торцам`
  - `Накладные фасады + экономичная кромка ПВХ 1 мм по всем видимым торцам`

---

## Round 2 — Construction, Hardware, Base & Workshop Rules

### Q5. Толстые элементы (36 мм) и задняя стенка ХДФ
- **question**: `Как выполнить утолщённые детали (если есть) и заднюю стенку ХДФ 4 мм?`
- **options**:
  - `(Recommended) Склейка 18+18=36 мм (кромка 2/42) + вкладная ХДФ 4 мм за закрытыми секциями (открытые ниши сквозные)`
  - `Склейка 18+18=36 мм + накладная ХДФ 4 мм сзади на гвозди/саморезы (проще собирать дома)`
  - `Всё строго из 18 мм без склейки 36 мм + накладная ХДФ 4 мм за закрытыми секциями`
  - `Закрыть задней стенкой ХДФ 4 мм всё изделие целиком (включая открытые ниши)`

### Q6. Фурнитура и способ сборки
- **question**: `Какой вариант фурнитуры и крепежа заложить в спецификацию?`
- **options**:
  - `(Recommended) Шариковые направляющие полного выдвижения / петли стандарт + скрытые стяжки Minifix на видимых крышках`
  - `Домашняя сборка без фрезы Ø15: конфирматы 7×50 + скрытые уголки изнутри + шариковые направляющие`
  - `Комфорт (soft-close): направляющие и петли с доводчиком + скрытые стяжки Minifix`

### Q7. Основание / опоры
- **question**: `Как изделие будет стоять (опоры / цоколь / подвес)?`
- **options**:
  - `(Recommended) Низкие подпятники 2–5 мм (общая высота строго как на эскизе)`
  - `Цоколь из ЛДСП 80 мм`
  - `Мебельные ножки 100 мм`
  - `Подвесной монтаж на стену (навесы + монтажная шина)`

### Q8. Правила раскроя и расчёта стоимости *(skip if Q1 is SketchUp-only)*
- **question**: `По каким правилам считать раскрой и смету?`
- **options**:
  - `(Recommended) Стандарт PROraspil.by: полосами, пропил 4 мм, опиловка 10 мм, автовычет кромки`
  - `Целыми листами 2800×2070 мм (пропил 4 мм, опиловка 10 мм, автовычет кромки)`
  - `Без вычета кромки из пильного размера (цех делает прифуговку сам)`

### Q9. Динамические компоненты в SketchUp *(skip if Q1 is docs-only OR sketch has no doors/drawers)*
- **question**: `Сделать двери и ящики динамическими компонентами в SketchUp (открывание / выдвижение по клику)?`
- **options**:
  - `(Recommended) Да — открывающиеся двери (90° от петлевой оси) и выдвижные ящики с коробом, совместимые с OpenCutList`
  - `Нет — статичная 3D-модель (без анимации кликом, проще иерархия)`

---

## Optional Q10 — Missing or Ambiguous Dimensions (Only When Needed!)
Include ONLY if the sketch lacks a key dimension (e.g., depth) or has an unclear handwritten digit:
- **question**: `На эскизе не указана глубина изделия — какую принять?` *(adapt wording to the exact missing/unclear measurement)*
- **options**:
  - `(Recommended) 400 мм` *(or sketch-appropriate default)*
  - `450 мм`
  - `500 мм`
  - `600 мм`

---

## Stage 2 — Final Confirmation Card (Single Question)
- **question**: `Проверьте итоговую конфигурацию выше — запускаем?`
- **options**:
  - `(Recommended) Подтверждаю — запускай сборку и выпуск комплекта`
  - `Нужно поправить размеры или материалы (напишу в чате)`
  - `Сначала собери только документы и раскрой без SketchUp`

---

## Catalog ID Quick Reference (for mapping user answers → `model_spec.json`)

| Code | `material_id` | Price (BYN/m²) | Grain |
| :--- | :--- | :---: | :---: |
| `W908 ST2` (Белый базовый) | `egger_w908_18` | 25.0 | No |
| `W1000 ST9` (Белый премиум) | `egger_w1000_18` | 30.0 | No |
| `U708 ST9` (Светло-серый) | `egger_u708_18` | 30.0 | No |
| `U999 ST2` (Чёрный) | `egger_u999_18` | 30.0 | No |
| `H1145 ST10` (Дуб Бардолино) | `egger_h1145_18` | 30.0 | Yes |
| `H3734 ST9` (Орех Дижон) | `egger_h3734_18` | 30.0 | Yes |
| `U732 ST9` (Серый пыльный) | `egger_u732_18` | 31.0 | No |
| `U702 ST9` (Кашемир серый) | `egger_u702_18` | 31.0 | No |
| `H1277 ST9` (Акация светлая) | `egger_h1277_18` | 31.0 | Yes |
| `H3860 ST9` (Клён шампань) | `egger_h3860_18` | 33.0 | Yes |
| `H1487 ST22` (Пихта Брамберг) | `egger_h1487_18` | 33.0 | Yes |
| `H1113 ST10` (Дуб канзас) | `egger_h1113_18` | 33.0 | Yes |
| `H3398 ST12` (Дуб Кендал) | `egger_h3398_18` | 33.0 | Yes |
| `H3433 ST22` (Сосна полярная) | `egger_h3433_18` | 35.5 | Yes |
| `H1401 ST22` (Сосна Касцина) | `egger_h1401_18` | 35.5 | Yes |
| `H3430 ST22` (Сосна белая, 0.5 л.) | `egger_h3430_18` | 35.5 | Yes |
| `H1199 ST12` (Дуб термо) | `egger_h1199_18` | 35.5 | Yes |
| `F186 ST9` (Бетон Чикаго) | `egger_f186_18` | 36.0 | No |
| `H3303 ST10` (Дуб Гамильтон) | `egger_h3303_18` | 37.5 | Yes |
| `H3730 ST10` (Дуб Гикори) | `egger_h3730_18` | 37.5 | Yes |
| `H3331 ST10` (Дуб Небраска) | `egger_h3331_18` | 37.5 | Yes |
| `HDF 4` (ХДФ 4 мм) | `hdf_white_4` | 12.0 | No |
