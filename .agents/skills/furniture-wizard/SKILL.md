---
name: furniture-wizard
description: >-
  Interactive furniture design and cut-list intake wizard for SketchUp + PROraspil.by +
  OpenCutList + BAZIS-Raskroy. Activate whenever the user invokes "furniture-wizard",
  "/furniture-wizard", "мастер мебели", "опроси меня по эскизу", or attaches a furniture
  sketch/photo asking to be guided interactively through materials, construction choices,
  and full production package generation.
---

# Furniture Interactive Wizard (`furniture-wizard`)

Guides the user from a raw furniture sketch/photo to a verified OpenCutList SketchUp `.skp`
model and complete manufacturing package (`PROraspil.by` `.xlsx`, `БАЗИС-Раскрой` XML,
`OpenCutList` CSV, SVG/HTML cutting maps + labels, hardware BOM, assembly instructions)
through a **fast, visual, clickable interview** using `ask_question`.

## Core Principles

1. **Inspect first, ask second.** ALWAYS analyze any attached sketch/file BEFORE asking a
   single question. Never ask for numbers clearly readable on the sketch or already stated
   by the user.
2. **Clickable choices, minimal typing.** Use the native `ask_question` tool with smart
   `(Recommended)` defaults tailored to what you actually see on the sketch. Keep the
   interview to **at most 2 short question rounds** plus **1 final confirmation card**.
3. **Zero surprises before building.** Show a compact Confirmation Summary (dimensions,
   decor codes, edge banding, hardware, folder path, deliverables) and wait for explicit
   approval before creating files or writing to SketchUp.
4. **Delegate execution cleanly.** Once approved, follow the full technical pipeline in
   [furniture-sketchup-bom](../furniture-sketchup-bom/SKILL.md).

---

## Step-by-Step Interactive Procedure

### Stage 0 — Check Input File & Analyze Sketch
1. Check whether the user attached a file (`.jpg`, `.png`, `.webp`, `.pdf`, `.skp`, or `model_spec.json`).
   - **If NO file is attached**: reply in Russian asking the user to attach their sketch/photo
     (or type rough dimensions `Ш × Г × В` мм and layout) and stop cleanly.
   - **If an image/sketch IS attached**:
     - Read every written dimension, panel thickness (e.g., `18` vs `36` mm), bay layout,
       openings, drawers, doors, shelves, handles, and visual texture cues (wood grain vs
       glossy/solid fronts).
     - If labels are small or dense, crop zoomed views into `<Artifact Directory>/scratch/`
       and inspect them via `read_file` before proceeding.
     - Identify any **missing** (e.g., depth, thickness) or **ambiguous** handwritten numbers.
2. Write a short Russian summary **«Что я считал с эскиза»** (5–8 bullets separating
   *точные размеры с эскиза* from *что нужно уточнить*) right before calling `ask_question`.

### Stage 1 — Interactive Interview (`ask_question`)
Load [interview-questions.md](./references/interview-questions.md) for the exact Russian
question cards, Egger decor catalog options, and adaptive rules.

- **Round 1 (up to 4 cards in one `ask_question` call)**:
  1. Output mode (`Полный пакет: SketchUp + документы` / `Только документы без SketchUp` / `Только SketchUp .skp`).
  2. Main carcass decor (Egger 18 mm — pre-select `(Recommended)` to match sketch texture).
  3. Facade decor (skip if sketch has no doors/drawers!).
  4. Facade mounting (`Вкладные` vs `Накладные`) & visible edge banding (`2 мм` vs `1 мм`).
- **Round 2 (up to 4 cards in one `ask_question` call — adapt to sketch!)**:
  1. Thick `36 mm` gluing (`18+18` + `2/42` vs all `18 mm`) & back HDF type (`вкладная`, `накладная сзади`, `сплошная`, `без ХДФ`).
  2. Hardware & joinery tier (drawer slides / hinges + `Minifix + шканты` vs `конфирматы + уголки` vs `soft-close`).
  3. Base / feet (`подпятники 2–5 мм` / `ножки 100 мм` / `цоколь ЛДСП` / `подвесной монтаж`).
  4. Workshop cutting settings (`PROraspil.by полосами, пропил 4 мм, опиловка 10 мм, автовычет кромки` vs `целыми листами` vs `без автовычета`).
  5. *(Conditional — skip if Q1 is docs-only or sketch has no doors/drawers)* Dynamic Components (`Да — открывание дверей 90° и выдвижение ящиков по клику` vs `Статичная модель`).
  - *If any critical dimension on the sketch was missing or ambiguous*, replace or add a
    targeted confirmation question for those dimensions (e.g., depth `400 / 450 / 500 мм`).

### Stage 2 — Pre-Build Confirmation Card
After receiving Round 1 & Round 2 answers:
1. Propose a clean order subfolder inside `<workspace_root>\projects\` (e.g., `<workspace_root>\projects\<slug>\`, gitignored so customer jobs never pollute the skill repo).
2. Present a concise Russian **«Итоговая конфигурация перед запуском»** summary table:
   - Габариты корпуса (`Ш × Г × В` мм) и ключевые узлы;
   - Декоры ЛДСП Egger (с кодами `H1145 ST10` и др.), кромка, склейка `36` мм, ХДФ;
   - Тип фасадов, направляющие/петли, стяжки, опоры, ручки, динамика в SketchUp (`Dynamic Components` / статичная модель);
   - Режим раскроя (`полосами` / `листами`, `kerf`, `trim`, автовычет кромки);
   - Какие файлы будут созданы (`.skp`, `PROraspil_order_blank.xlsx`, `bazis_raskroy.xml`, `opencutlist_parts.csv`, `cutting_report.html` + SVG + бирки, `specification.md`).
3. Call `ask_question` with **1 confirmation card**:
   - `(Recommended) Подтверждаю — запускай сборку и выпуск комплекта`
   - `Нужно поправить параметры (напишу в чате)`
   - `Сначала собери только документы и раскрой без SketchUp`

If the user chooses revisions, apply their changes and re-confirm.

### Stage 3 — Full Execution (via `furniture-sketchup-bom`)
Once confirmed, read and strictly execute [furniture-sketchup-bom](../furniture-sketchup-bom/SKILL.md):
1. Generate `<project_dir>/model_spec.json` (verifying every Egger `material_id` exists in `tools/furniture_bom/catalog.py`).
2. Run pre-flight 3D collision & guillotine cutting check:
   ```powershell
   python -m tools.furniture_bom.generate_production_pack "<project_dir>\model_spec.json" --out "<project_dir>\production"
   ```
   Fix any collision or overflow before opening SketchUp.
3. **If SketchUp `.skp` is in scope**:
   - Call `sketchup_runtime(action="startup")` and `sketchup_ping`.
   - If SketchUp is **not running**, tell the user clearly to launch SketchUp (or offer to deliver the verified `production/` documents right away).
   - Build the OpenCutList-ready `.skp` via `adai-sketchup_sketchup` MCP using `tools/furniture_bom/sketchup_ruby/furniture_spec_builder.rb`, visually review every phase, run `FurnitureBOMExtractor` in `finish`, and save `<project_dir>\<slug>_ocl.skp`.
   - If Dynamic Components were requested, apply the `su_dynamiccomponents` + OpenCutList wrapping and `openness` formula conventions from `furniture-sketchup-bom/references/opencutlist-conventions.md` (Section 6).
   - Re-run `generate_production_pack` with `--audit` and `--evidence` for 1:1 cross-verification.
4. Run `python -m pytest tools/furniture_bom/tests/ -v` to ensure zero regressions.
5. Deliver a clean Russian summary with clickable `file:///` links to every generated file, total estimated BYN cost, sheet efficiency, and separate honest verification statuses.
