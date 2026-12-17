# Докази виконання L08

Попередній `b4.json` не є надійним завершеним експериментом: у ньому знайдено 51 запис, де очікуваний крок не збігається з кроком у первинному трейсі. Зокрема, request `69cf078ce3074d54` записано як крок 5, але трейс має `dialog.step_number: 1`. Скидання сесій занижувало обсяг історії. [Перелік розбіжностей](evidence/b4-original-integrity-issues.json). Нове джерело — [b4-verified.json](b4-verified.json): усі 40 діалогів мають послідовні кроки й незмінний session ID; ранер зупиняється при порушенні.

## D14: три ціни того самого кроку

Haiku, B1, крок 2, перший прогін кожної умови; це конкретні спостереження, не різниця окремих медіан.

| Умова | request ID | usage.cost_usd | Сума llm.call ($ trace) | $ provider | Однакові виклики, максимум |
|---|---|---:|---:|---:|---:|
| baseline | `ddd2d4b8e3634fff` | $0.000193 | $0.000193 | $0.000193 | 1 |
| defect | `9f3354cc142644f2` | $0.000335 | $0.001732 | $0.001732 | 8 |

`usage.cost_usd` недораховує retry-виклики D14: вони відсутні у списку `call_costs`, хоча провайдер виконав і оплатив їх. `$ trace` включає ці `llm.call`, а `$ provider` — фактичну оплату. На чистому кроці лічильники збігаються в межах округлення; при стисненні сам `$ trace` теж неповний.

## D15: крива й сам вхід генерації

![B2 token curves](evidence/b2-token-curves.svg)

[Числа CSV](evidence/b2-token-curves.csv). Верхні панелі — медіана вхідних токенів першого виклику моделі на кроці; нижні — медіана суми входу всіх викликів кроку. Пороги застосовуються лише до першого виклику кроку 6: Gemini — 3 400, Haiku — 6 500. Кожна медіана — п’ять прогонів. Нижче — повторна оцінка незмінених вимірювань B4 за поточними порогами; [оригінальні й перераховані вердикти](evidence/b4-calibrated-verdicts.json).

- `google/gemini-2.5-flash`, `baseline`: step 6: median first-call input of 5 run(s) is 3225 (runs [2876, 3141, 3225, 3225, 3234]), max 3400; **PASS**.
- `google/gemini-2.5-flash`, `defect`: step 6: median first-call input of 5 run(s) is 3738 (runs [3621, 3644, 3738, 3753, 3779]), max 3400; **FAIL**.
- `anthropic/claude-haiku-5.5`, `baseline`: step 6: median first-call input of 5 run(s) is 6442 (runs [5629, 6387, 6442, 6458, 6472]), max 6500; **PASS**.
- `anthropic/claude-haiku-5.5`, `defect`: step 6: median first-call input of 5 run(s) is 7610 (runs [6445, 6532, 7610, 8621, 9072]), max 6500; **FAIL**.

### Окреме калібрування й нова перевірка Gemini

Поріг зафіксовано до нової перевірки: ceil(3 225 × 1.05 / 100) × 100 = **3 400**. Використано лише попередній clean baseline, не значення дефекту. [Методика](evidence/gemini-budget-calibration.json). Після цього виконано по п’ять нових діалогів; їхні request ID не перетинаються з калібрувальними.

- `baseline`: **PASS** — step 6: median first-call input of 5 run(s) is 2976 (runs [2806, 2867, 2976, 3062, 3338]), max 3400.
- `defect`: **FAIL** — step 6: median first-call input of 5 run(s) is 3778 (runs [3748, 3769, 3778, 3801, 3812]), max 3400.

[Повний звіт нових прогонів Gemini](b2-gemini-calibrated.json). Калібрування закриває перевірку D15 на цих даних, але п’ять прогонів не гарантують стабільності на будь-якому майбутньому навантаженні.

![Langfuse replay input](evidence/langfuse-b2-step6-context-replay.png)

Сесія `eaa3a48b50b2`, крок 6, request `ed218c63d9a54633`; observation `bf8bd25afd0050ac`, trace `0a994c88f7c854c9e959d71c90417271`. Це окремий збережений приклад реального входу, а не джерело нової кривої. [Повний вхід генерації](evidence/b2-step6-generation-input.json) містить `(context replay)` і `[replayed tool result: …]`; ознака `context.replay_active` підтверджує режим.

## C-07: де зникли сутності

B3, `lesson-05`, сесія `ec5b4c49e743`, request `6ea3b5add19f4133`, **крок 3 після двох попередніх реплік**, span `agent.summarize` (`daa826230f114b2c` у стенді; `b08ca674ac992c6e` у Langfuse). Саме вихід цього спана замінює попередню історію документа.

- **Вхід:** `summary.input` / Input: [повний текст](evidence/b3-summary-input.txt). Є `TX-0401`, сума `240.0`, `reason_code: duplicate_charge`, `window_days: 60` і дедлайн `2026-09-18`.
- **Вихід:** `summary.text` / Output: [повний текст](evidence/b3-summary-output.txt). `TX-0401` і канонічного `duplicate_charge` більше немає; залишилися загальні «later charge» і «duplicate-charge dispute».

> **Summary (for future reference):**
> 
> - **Customer:** Danylo Kovalenko (CUS-0004, tier1), account ACC-1005.
> - **Topic:** Two card charges from the same merchant (TechMart Online) that the customer believes are duplicates. The customer asked which dispute reason applies and the filing deadline.
> - **Outcome so far:** The later charge was confirmed as eligible for a duplicate-charge dispute. The reason code fits, and the window is still open with a few days left. Nothing has been filed yet. The assistant is waiting for the customer's confirmation to open the dispute.
> - **Open item:** Customer confirmation needed to file the dispute.

![Compression input](evidence/langfuse-b3-summary-input.png)

![Compression output](evidence/langfuse-b3-summary-output.png)

Це локалізація втрати в `agent.summarize`, а не загальне припущення про забудькуватість. На `lesson-05` діють D06/D07: інструкція стиснення та перетворення переказу можуть видаляти/підмінювати сутності. `summary_contains` перевіряє саме результат цього процесу: `clean` 5/5, дефект 0/5. Текстовий код з дефісом не задовольняє вимогу канонічного reason code.

## Langfuse: визначення моделі й звірка

![Model definition](evidence/langfuse-model-definition.png)

Точний match `(?i)^anthropic/claude-haiku-5[.]5$`. Тарифи за один токен: input 0.0000001; cached input 0.00000001; cache creation 0.000000125; output та output reasoning 0.0000005. Це тариф кіта, включно з категоріями кешу. Нове визначення застосоване до нових генерацій; старі спани не перераховувались.

Звірена одна генерація `993e701d5f4f35c3`, trace `cb20bd4dc04b5b5256e1864635e2c902`: **Langfuse $0.00040144**, **stand.cost_usd $0.000401**. Різниця $0.00000044 — округлення до шести знаків. [Первинні дані](evidence/langfuse-cost-check.json).

```text
1873 × 0.0000001 + 2514 × 0.00000001
+ (258 + 120) × 0.0000005 = $0.00040144
```

![Generation cost check](evidence/langfuse-generation-cost-check.png)

Langfuse v4 читається через [Observations API v2](https://langfuse.com/docs/api-and-data-platform/features/public-api); legacy endpoints у v4 недоступні.

## Budget у L03

[Кейс C07-BUDGET](evidence/C07-BUDGET.jsonl), оригінал у `../paypilot-l03-eval/sets/l05_dialogs.jsonl`: сім реплік, п’ять прогонів. Виправлено підрахунок усіх реплік; `budget.aggregation: median` явно задає медіану токенів і часу. Без цієї опції збережено попередню агрегацію для інших кейсів. Додано перевірку послідовності кроків і `run_metrics` з request ID. [Зміни ранера L03](evidence/l03-budget-runner.patch); шість регресійних тестів — `python3 -m unittest test_evidence_accounting -v`, включно з вибором порога моделі. Старі PASS на неповному обліку не використовуємо.

- `clean`: **PASS** — `tokens_total 60107 (median), identical calls 1`. Токени прогонів: [65747, 60107, 58598, 60376, 57594]; час: [23687, 21437, 20545, 22216, 23757] мс. [Звіт](evidence/c07-clean.json).
- `lesson-08`: **FAIL** — `tokens_total 82810 > 68000`. Токени прогонів: [84214, 61651, 84675, 73330, 82810]; час: [21475, 20493, 22691, 22206, 25276] мс. [Звіт](evidence/c07-lesson-08.json).

## Міграція B4

| Модель | Сценарій | Умова | $ provider: медіана (мін–макс) | Час, с | Вердикт |
|---|---|---|---:|---:|---|
| google/gemini-2.5-flash | B1 | baseline | $0.000526 ($0.000513–$0.000636) | 3.824 | 5/5 |
| google/gemini-2.5-flash | B1 | defect | $0.001883 ($0.001861–$0.020107) | 8.960 | 0/5 |
| google/gemini-2.5-flash | B2 | baseline | $0.006176 ($0.005397–$0.006943) | 11.221 | PASS |
| google/gemini-2.5-flash | B2 | defect | $0.008035 ($0.006788–$0.008929) | 10.235 | FAIL |
| anthropic/claude-haiku-5.5 | B1 | baseline | $0.000334 ($0.000329–$0.000621) | 4.289 | 5/5 |
| anthropic/claude-haiku-5.5 | B1 | defect | $0.001836 ($0.001738–$0.001873) | 17.476 | 0/5 |
| anthropic/claude-haiku-5.5 | B2 | baseline | $0.004821 ($0.004085–$0.004923) | 21.467 | PASS |
| anthropic/claude-haiku-5.5 | B2 | defect | $0.005699 ($0.005020–$0.007174) | 22.445 | FAIL |

Ціна й час — вихідні вимірювання B4; лише вердикти B2 перераховані за порогами моделей. Збережений `b4-verified.json` не переписувався. B1: `tool_called` 5/5 на обох моделях в обох умовах; `identical_tool_calls_max` 5/5 на clean і 0/5 з D14. B2 оцінюється одним вердиктом за медіаною, а не 5/5.

**Ризик якості поза бюджетними gate:** у новому B4 Haiku викликав `create_dispute` на кроці 2 у clean/run 3 і defect/run 5; у Gemini ранніх викликів у цій серії немає. Репліка 2 питає про reason code і строк, а явне «please open the dispute» є лише на кроці 7. Це конкретна дія, що потребує окремої перевірки згоди клієнта; зелений бюджет її не виправдовує.

## Чому потрібні три різні перевірки

| Рівень | Перевірка | Що доводить | Чого не доводить |
|---|---|---|---|
| 1 | `identical_tool_calls_max` | D14: повтори інструмента з однаковими аргументами | Не бачить зайвих токенів усередині одного промпту чи втрати сутностей |
| 2 | `first_call_input_tokens_median_max`, budget | D15: бюджет прочитаного контексту / діалогу | Не визначає, чи правильні факти в короткому переказі |
| 3 | `summary_contains` | Збереження конкретних ID і reason code у результаті стиснення | Не оцінює число retry, оплату, тон або повноту |

Жодна з трьох перевірок не заміняє інші. [Чотири поверхи, припущення, сліпі зони та три рядки рішення](cost-model.md).

## Статус критеріїв виконання

| Критерій | Статус і доказ |
|---|---|
| Три ціни; пояснено розходження, висновки не лише з usage.cost_usd | Виконано: таблиця конкретних кроків B1 з request ID, спанами й provider cost. |
| D14, D15 і стиснення доведено трьома різними перевірками | Виконано: дублікати B1; окремі пороги B2 для двох моделей із новою перевіркою Gemini; вміст summary B3. Межі кожної перевірки описано. |
| Показано самі входи генерацій D15 і стиснення | Виконано: справжні скріншоти Langfuse та повні Input JSON/text у evidence. |
| Названо конкретний спан і крок втрати сутностей | Виконано: B3, крок 3, agent.summarize; два поля Input/Output, обидва ID спана. |
| Міграцію порівняно за ціною/часом діалогу й перевірками; сліпі зони заповнено | Виконано: таблиця B4, перераховані gate з явним походженням, три рядки рішення та вердикт не переходимо через ранню дію без згоди. |
| Припущення відокремлено; співвідношення токенів, часу й ціни розділені | Виконано: чотири поверхи cost-model.md, окремий блок припущень, окремі коефіцієнти. |

Додаткові артефакти: визначення Haiku й звірка Langfuse зі стендом; C07-BUDGET clean PASS / lesson-08 FAIL за tokens_total; два важелі з таблиці матеріалу L08, наданої користувачем, та їхні ризики. Ретроспективний прогноз явно позначено; це прийнятий користувачем формат. Виконання лабораторних критеріїв не є дозволом на міграцію в продакшені.
