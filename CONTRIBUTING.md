# Contributing

Документ описывает рабочий процесс с этим монорепозиторием:
правила веток, коммитов, локальную разработку компонентов.

## Workflow (trunk-based)

- `main` — единственная долгоживущая ветка. Всегда содержит рабочий код.
- Любая работа идёт в короткоживущей ветке от `main`.
- Ветка живёт от часов до недели максимум, не дольше.
- После merge ветка удаляется.

## Branch naming

Формат `<type>/<short-kebab-description>`. Типы:

| Тип         | Когда использовать                              |
|-------------|--------------------------------------------------|
| `feature/`  | Новая функциональность                           |
| `fix/`      | Исправление бага                                 |
| `chore/`    | Рутинные изменения (зависимости, конфиги, инфра) |
| `refactor/` | Переработка кода без изменения поведения         |
| `docs/`     | Только документация                              |
| `test/`     | Только тесты                                     |

Примеры:

```
feature/yookassa-payment-flow
fix/cvat-zip-corruption
chore/bump-react-19
refactor/segmentation-runtime
docs/backend-readme
```

Имя отражает **задачу**, а не компонент: одна ветка может затрагивать
несколько подпапок (`backend/`, `frontend/` и т.д.) — это нормально
для атомарных cross-component изменений.

## Commits

- Только английский, imperative mood: `add`, `fix`, `update`, `remove`,
  `bump`, `rename` — не `added` / `adding`.
- Subject ≤ 72 символов, lowercase, без точки в конце.
- Conventional Commits допустимы: `feat:`, `fix:`, `chore:`, `docs:`,
  `refactor:`, `test:`.
- Один коммит — одно логическое изменение.

Примеры хороших сообщений:

```
init repo with readme and gitignore
add yookassa payment provider
fix cvat zip header corruption on large batches
bump react to 19.1
```

## Pull Requests

- Один PR = одна задача.
- В описании PR — что меняется, зачем, какие компоненты затронуты.
- Перед merge ветка должна быть актуальной к `main` (rebase или merge `main` в неё).
- После merge ветка удаляется.

## Локальная разработка

В каждой подпапке монорепо лежит собственный README с инструкциями:

| Компонент    | Папка                              |
|--------------|------------------------------------|
| Frontend     | [`frontend/`](./frontend)          |
| Backend      | [`backend/`](./backend)            |
| ML pipeline  | [`ml-pipeline/`](./ml-pipeline)    |
| CVAT tools   | [`cvat-tools/`](./cvat-tools)      |

Каждый компонент запускается независимо и имеет свои зависимости
(`requirements.txt` или `package.json`).
