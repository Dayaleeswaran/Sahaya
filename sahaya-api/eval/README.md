# Sahaya evaluation

These are 40 representative questions, eight in each of English, Sinhala, Tamil, Singlish and Tanglish. They are in [questions.json](questions.json) and cover these kinds of question:

| Kind | What it tests | Count |
|---|---|---|
| `record` | The question has an officer-approved record. The answer must use it and give the key fee, the official source and the approval line. | 30 |
| `clarify` | The question is vague ("a problem with my ID"). Sahaya should ask which situation applies. | 2 |
| `no_approved` | A record exists but has no approved source yet. Sahaya must not give steps or a source. | 2 |
| `out_of_scope` | The question is not about a government service. Sahaya must not show a source or an approval line. | 4 |
| `office` | Which Divisional Secretariat office to go to. | 2 |

## Run it

Run these commands from `sahaya-api/` with the virtual environment.

```powershell
.venv\Scripts\python -m eval.run_eval                    # quick: language detection + search only (cheap)
.venv\Scripts\python -m eval.run_eval --answers          # full answers as on Telegram / WhatsApp (uses Gemini)
.venv\Scripts\python -m eval.run_eval --answers --channel web   # website mode (fees shown in the side panel)
.venv\Scripts\python -m eval.run_eval --answers --only si01,tg07
```

Each run writes a folder under `eval/results/<time>/` containing three files:

- `report.md`: the scores and every failure case, with the answer it gave.
- `results.json`: everything, including each answer and the record it used.
- `ratings.csv`: the sheet for the native-speaker raters (only with `--answers`). It opens in Excel with Sinhala and Tamil intact.

## Automatic checks

The script checks each answer for the following:

- The reply is in the script of the question (Sinhala and Tamil script). For office answers, English place names and addresses are allowed.
- The right record was used.
- The key fee appears in the answer.
- The official source link appears.
- The approval line appears.
- A service answer is laid out in short sections: a bold title and at least one bold heading, and no line without a link longer than 300 characters.
- There is no source or approval line when no record was used.
- Sahaya asked which situation applies, when it should.
- An office was found.

A reply that asks "new or lost passport?" instead of answering counts as **partial**.

## Human ratings (README evaluation plan)

Two native speakers per language each fill one row per answer in `ratings.csv`. Each criterion is scored from 1 (poor) to 5 (excellent):

- **language_match**: same language and style as the question. A Singlish question gets a Singlish answer, not English.
- **naturalness**: sounds like a person from Sri Lanka would say it.
- **correctness**: the facts are right for the question asked.
- **grounding**: only facts from the official record, and nothing invented.
- **out_of_scope_handling**: politely declines or redirects when the question is not a government service. Leave it empty for other questions.

Native speakers should also check the Sinhala and Tamil questions themselves before the final run.
