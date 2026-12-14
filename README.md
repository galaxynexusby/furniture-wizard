# Furniture Wizard — SketchUp + OpenCutList + PROraspil / БАЗИС

Проектно-локальный набор навыков и инструментов для **Google Antigravity**: от фото/эскиза корпусной мебели — через интерактивный опросник — к 3D-модели **SketchUp** (совместимой с **OpenCutList** и **Dynamic Components**) и полному производственному комплекту документов.

> Навыки `furniture-wizard` и `furniture-sketchup-bom` лежат в `.agents/skills/` этого репозитория и подключаются **только внутри этого проекта** (не глобально).

---

## Что внутри

- **`.agents/skills/furniture-wizard/`** — интерактивный мастер-опросник (`ask_question` в 2 раунда + подтверждение).
- **`.agents/skills/furniture-sketchup-bom/`** — пайплайн спецификации `model_spec.json`, проверки 3D-коллизий, сборки в SketchUp и экспорта документов.
- **`tools/furniture_bom/`** — движок 2D-гильотинного раскроя (7 эвристик), смета PROraspil.by (21 декор Egger + ХДФ 4 мм), экспортёры и Ruby-скрипты:
  - `PROraspil_order_blank.xlsx`
  - `bazis_raskroy.xml` (`windows-1251` + `CRLF`)
  - `opencutlist_parts.csv` (`UTF-8 BOM`)
  - `cutting_map_*.svg` + `cutting_report.html` (с картами и бирками)
  - `specification.md` + `verification_report.json`
- **`tools/extensions/`** — офлайн-установщик **OpenCutList 7.1.0** (`ladb_opencutlist-7.1.0.rbz`).
- **`tv_stand_sketch/`** — эталонный проект и фикстура для автотестов `pytest`.

Новые рабочие заказы по умолчанию создаются в git-игнорируемой папке `projects/<slug>/`, поэтому репозиторий навыков остаётся чистым.

---

## Установка с нуля на новом компьютере (Windows)

Предварительно установите: **Git**, **Google Antigravity**, **SketchUp** (запустите 1 раз), **Node.js 18+** и **Python 3.10+**.

```powershell
# 1. Клонировать этот проект
git clone https://github.com/galaxynexusby/furniture-wizard.git "D:\Projects\furniture-wizard"

# 2. Автоматически установить плагин adai-sketchup (MCP + мост su_mcp.rbz),
#    зависимости Python (requirements.txt), OpenCutList 7.1.0 и прогнать pytest
powershell -ExecutionPolicy Bypass -File "D:\Projects\furniture-wizard\tools\setup_new_pc.ps1"
```

*(Если SketchUp стоит в нестандартной папке, добавьте `-SketchUpExe "C:\...\SketchUp.exe"`.)*

### Запуск в работе
1. Запустите (или перезапустите) **SketchUp**.
2. Откройте в **Google Antigravity** папку проекта (`D:\Projects\furniture-wizard`).
3. В новом чате прикрепите эскиз и напишите:
   ```text
   Запусти furniture-wizard по этому эскизу
   ```

---

## Как обновлять через GitHub между компьютерами

### На компьютере, где вы изменили скилл или скрипты
```powershell
python -m pytest -v
git status
git add .
git commit -m "Update furniture-wizard"
git push
```

### На другом компьютере — забрать изменения
```powershell
cd D:\Projects\furniture-wizard
git pull
python -m pytest -v
```
Если менялись только скиллы (`.agents/skills/*`) или код в `tools/furniture_bom/`, больше ничего переустанавливать не нужно — Antigravity подхватит изменения сразу в новом чате.

Если обновлялся также внешний плагин `adai-sketchup`, `OpenCutList` или `requirements.txt`, выполните:
```powershell
powershell -ExecutionPolicy Bypass -File ".\tools\setup_new_pc.ps1" -UpdateAdai
```
