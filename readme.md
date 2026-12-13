# Mars Explorer

![Mars Explorer — маршрут довжиною 9,71 км і профіль висот у кратері Єзеро](docs/jezero.svg)

<p align="center">
  <a href="docs/README.en.md">English</a> ·
  <a href="#запуск">Запуск</a> ·
  <a href="#маршрут-обкладинки">Єзеро</a> ·
  <a href="artifacts/presentation/README.md">Галерея</a>
</p>

**Як перетнути кратер Єзеро, якщо граничний ухил становить 15°?** Виберіть дві точки на Марсі. Mars Explorer прокладе шлях за цифровою моделлю рельєфу й покаже, де доведеться підніматися, скільки висоти ви втратите та як зміниться маршрут за іншого обмеження.

[![Глобус Марса з мозаїкою Viking і панеллю планування](artifacts/presentation/key-views/hero-globe.png)](artifacts/presentation/key-views/hero-globe.png)

<table>
<tr>
<td width="50%"><a href="artifacts/presentation/key-views/atlas.png"><img src="artifacts/presentation/key-views/atlas.png" alt="Геологічний атлас Марса"></a><br><b>Планета</b> · Геологічна карта USGS</td>
<td width="50%"><a href="artifacts/presentation/03-hirise-jezero-detail.png"><img src="artifacts/presentation/03-hirise-jezero-detail.png" alt="Детальний знімок Єзеро з HiRISE"></a><br><b>Єзеро</b> · Орбітальний знімок HiRISE</td>
</tr>
</table>

## Маршрут обкладинки

Між точками A і B **9,56 км** по прямій. З урахуванням рельєфу планувальник проклав **9,71 км**. Фініш приблизно на 115 м нижче за старт, але дорогою треба набрати ще 46 м висоти.

[![Шлях через Єзеро з метриками та профілем усіх 479 точок](artifacts/presentation/key-views/route-profile.png)](artifacts/presentation/key-views/route-profile.png)

| Точка | Довгота E | Широта N | Висота |
|:--|--:|--:|--:|
| A · Старт | 77.3800° | 18.3836° | −2 506,6 м |
| B · Фініш | 77.5500° | 18.3836° | −2 621,3 м |

1. [Запустіть застосунок](#запуск) і введіть координати з таблиці.
2. Виберіть **CTX 20 m · Jezero**, стратегію **Balanced** і максимальний ухил **15°**. Натисніть **Build route**.
3. Змініть стратегію на **Lower elevation changes**. Порівняйте довжину й сумарний підйом. Збережіть маршрут у GeoJSON або звіт у PDF.

<details>
<summary><b>Повторити розрахунок через API</b></summary>

На [сторінці API](http://127.0.0.1:8001/docs) відкрийте `POST /api/expedition`, натисніть **Try it out** і виконайте запит із цим тілом.

```json
{
  "start": { "lon": 77.38, "lat": 18.3836 },
  "end": { "lon": 77.55, "lat": 18.3836 },
  "resolution": "regional",
  "max_grade_deg": 15,
  "slope_weight": 5
}
```

Орієнтири для перевірки — `status = ok`, `metrics.distance_m ≈ 9713.55` і 479 точок у `profile`. Графік на обкладинці побудовано за цими точками. Карту повернуто для композиції.

</details>

## Запуск

Потрібні **Python 3.14**, **Node.js 24** і **Git LFS**. Підготуйте кілька гігабайтів вільного місця. Лише 32 файли MOLA займають близько 3,1 ГБ.

```sh
git lfs install
git clone https://github.com/ScavyXYZ/Nasa-space-app-chalange-hackaton.git
cd Nasa-space-app-chalange-hackaton
git lfs pull
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
python scripts/prepare_runtime_data.py
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

**[Відкрити Mars Explorer](http://127.0.0.1:8001/)** · [Перевірити готовність](http://127.0.0.1:8001/api/ready) · [Документація API](http://127.0.0.1:8001/docs)

Базова мозаїка та моделі висот зберігаються локально. Для детальних знімків поза кешем потрібне з’єднання з мережею.

<details>
<summary><b>Розробка й тести</b></summary>

Інтерфейс побудовано на React, TypeScript, Three.js і Leaflet. FastAPI передає запити до [алгоритмів](algorithms/) на Python. Для розробки інтерфейсу залиште API на порту 8001 і в іншому терміналі запустіть `npm --prefix frontend run dev`.

```sh
python -m unittest discover -s tests
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python tests/smoke_english_workspace.py --url http://127.0.0.1:8001
```

[GitHub Actions](.github/workflows/ci.yml) · [Docker і Render](docs/deployment.md) · [Архів попереднього README та техзавдання](docs/readme-archive.md)

</details>

## Дані

Знімок показує поверхню. Для обчислення ухилу планувальник вибирає одну числову модель висот, яка покриває всі точки маршруту.

| Модель | Крок сітки | Покриття |
|:--|--:|:--|
| [MOLA MEGDR](docs/native_mola_routing.md) | ≈ 463 м | Марс від 88° пд. ш. до 88° пн. ш. |
| [CTX](docs/regional_routing.md) | 20 м | Регіон Єзеро, приблизно 30 × 30 км |
| [HiRISE](docs/nasa_data_report.md) | 1 м | Локальна ділянка в Єзеро |

На глобальній карті MOLA 16 ppd задає коридор пошуку. Кожен перехід перевіряється на сітці 128 ppd. Для ділянок від 1 000 км застосовується зважений A*, для коротших — двобічний пошук. Глобальний маршрут може бути довшим за оптимальний.

> **Межі моделі.** Навіть успішний розрахунок не підтверджує прохідність для марсохода. Між вузлами сітки можуть бути камені й уступи. Модель не визначає зчеплення коліс із ґрунтом.

[Джерела NASA та USGS](docs/nasa_data_report.md) · [Каталог кратерів](https://craters.sjrdesign.net/) · [Геологічна карта Марса](https://doi.org/10.3133/sim3292)

---

**NASA Space Apps Challenge** · *Interplanetary Survival Guide: Martian Map* · [Матеріали проєкту](docs/space-apps-submission.md)
