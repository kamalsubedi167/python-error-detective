# Detector evaluation (developer-written benchmark)

- Supported-pattern snippets: 34; error category correct: 34; category and misconception correct: 34
- Valid programs: 14; false positives: 0
- Stretch cases outside the implemented rules: 6; detected: 0

| Category | Cases | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|---|
| SyntaxError | 8 | 8 | 0 | 0 | 1.00 | 1.00 |
| IndentationError | 5 | 5 | 0 | 0 | 1.00 | 1.00 |
| NameError | 9 | 7 | 0 | 2 | 1.00 | 0.78 |
| IndexError | 9 | 7 | 0 | 2 | 1.00 | 0.78 |
| TypeError | 9 | 7 | 0 | 2 | 1.00 | 0.78 |

## Scripted learner scenario (not real user data)

| Step | First hint level | Recurring | Score | Recommended | Top topic |
|---|---|---|---|---|---|
| Start (no history) | 1 | - | - | EX01 | SyntaxError |
| Diagnosis 1 (scope mistake) | 1 | - | 1.0 | EX09 | NameError |
| Diagnosis 2 (same mistake) | 2 | M_ScopeLeak | 1.85 | EX09 | NameError |
| Practice EX09 wrong | 2 | M_ScopeLeak | 2.57 | EX09 | NameError |
| Practice EX09 correct | 2 | M_ScopeLeak | 2.19 | EX01 | NameError |
