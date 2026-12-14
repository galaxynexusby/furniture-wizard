# Переносимый комплект: SketchUp + Furniture Wizard + OpenCutList + PROraspil / БАЗИС

Этот архив содержит полный рабочий набор для проектирования корпусной мебели по эскизу в **Google Antigravity** + **SketchUp**:

- **Навыки Antigravity (`SketchUp/.agents/skills/`)**:
  - `furniture-wizard` — интерактивный пошаговый опросник по эскизу (`ask_question`) с выбором декоров Egger, фурнитуры, типа фасадов и режима раскроя.
  - `furniture-sketchup-bom` — генерация единой спецификации `model_spec.json`, 3D-сборка под OpenCutList и выпуск документов.
- **Движок расчёта, раскроя и экспорта (`SketchUp/tools/furniture_bom/`)**:
  - бланк заказа `PROraspil_order_blank.xlsx` (все 21 декор Egger + ХДФ 4 мм),
  - раскрой `bazis_raskroy.xml` (Windows-1251), `opencutlist_parts.csv`, карты раскроя `.svg` / `.html` + бирки, сборочная спецификация `specification.md`,
  - Ruby-библиотека `furniture_spec_builder.rb` и `extract_active_model_bom.rb` + автотесты `pytest`.
- **Расширение OpenCutList 7.1.0 (`SketchUp/tools/extensions/`)**: офлайн `.rbz` + автоустановщик.
- **Плагин MCP (`adai-sketchup/`)**: MCP-сервер `adai-sketchup_sketchup`, навык `professional-sketchup-modeling` и мост `su_mcp.rbz` для SketchUp.
- **Эталонный проект (`SketchUp/tv_stand_sketch/`)**: готовый пример тумбы ТВ для проверки и тестов.

---

## Быстрая установка на новом ПК (Windows 10/11)

### Что должно быть установлено заранее
1. **Google Antigravity**
2. **SketchUp** (например, SketchUp 2022; перед установкой запустите его хотя бы 1 раз, чтобы создалась папка плагинов)
3. **Node.js 18+** (`https://nodejs.org/`)
4. **Python 3.10+** (`https://www.python.org/downloads/`, при установке отметить *Add python.exe to PATH*)

### Установка в 1 команду

1. Распакуйте архив в удобную папку (например, `D:\Projects\`).
2. Откройте PowerShell в распакованной папке и выполните:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_new_pc.ps1
```

> Если SketchUp установлен в нестандартную папку, укажите путь явно:
> ```powershell
> powershell -ExecutionPolicy Bypass -File .\setup_new_pc.ps1 -SketchUpExe "C:\Program Files\SketchUp\SketchUp 2022\SketchUp.exe"
> ```

Скрипт `setup_new_pc.ps1` автоматически:
1. Установит плагин `adai-sketchup` в `%USERPROFILE%\.gemini\config\plugins\adai-sketchup`, мост `su_mcp.rbz` в SketchUp и зависимости `Pillow` + `numpy`.
2. Установит Python-зависимости из `SketchUp\requirements.txt` (`openpyxl`, `PyYAML`, `pytest`).
3. Установит расширение **OpenCutList 7.1.0** во все найденные профили SketchUp.
4. Запустит автотесты `pytest` и подтвердит, что генератор и навыки готовы к работе.

### Первый запуск
1. Запустите (или перезапустите) **SketchUp**.
2. Откройте в **Google Antigravity** папку **`SketchUp`** (ту, где лежит `.agents/`).
3. В новом чате прикрепите фото или чертёж мебели и напишите:
   ```text
   Запусти furniture-wizard по этому эскизу
   ```

---

## Как пересобрать архив после своих изменений

Если вы обновили декоры, навыки или скрипты на текущем ПК, собрать свежий ZIP-архив можно одной командой из папки `SketchUp`:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\pack_portable_kit.ps1
```

Готовый файл `FurnitureSketchUpKit.zip` появится рядом с папкой проекта (или по пути из параметра `-OutputZip`).
