# Expense lifecycle with cURL

One expense, start to finish: create it, fetch it, update it, delete it.

## Before you start

Seed the database and start the server (see the [README](README.md)):

```
python -m app.seed
fastapi dev app/main.py
```

Then, in a second terminal, set the base URL once:

```
BASE_URL=http://127.0.0.1:8000
```

The commands use seeded categories 2 (Food) and 3 (Fun). The responses shown are
from a freshly seeded database, where the new expense gets id 13.

## 1. Create

```
curl -X POST "$BASE_URL/expenses" \
  -H "Content-Type: application/json" \
  -d '{"amount": 18.75, "description": "Team lunch", "spent_on": "2026-11-27", "category_id": 2}'
```

Response, `201 Created`:

```json
{"id":13,"amount":18.75,"description":"Team lunch","spent_on":"2026-11-27","category":{"id":2,"name":"Food"}}
```

Save the `id` from the response for the next steps:

```
EXPENSE_ID=13
```

## 2. Fetch

```
curl "$BASE_URL/expenses/$EXPENSE_ID"
```

Response, `200 OK`:

```json
{"id":13,"amount":18.75,"description":"Team lunch","spent_on":"2026-11-27","category":{"id":2,"name":"Food"}}
```

## 3. Update

`PUT` replaces the whole expense, so send all four fields. This changes the
amount, description and date, and moves the expense to category 3.

```
curl -X PUT "$BASE_URL/expenses/$EXPENSE_ID" \
  -H "Content-Type: application/json" \
  -d '{"amount": 24.50, "description": "Team dinner", "spent_on": "2026-11-28", "category_id": 3}'
```

Response, `200 OK`:

```json
{"id":13,"amount":24.5,"description":"Team dinner","spent_on":"2026-11-28","category":{"id":3,"name":"Fun"}}
```

## 4. Delete

`-i` prints the status line, since a successful delete has no body.

```
curl -i -X DELETE "$BASE_URL/expenses/$EXPENSE_ID"
```

Response:

```
HTTP/1.1 204 No Content
```

## Confirm it is gone

```
curl -i "$BASE_URL/expenses/$EXPENSE_ID"
```

Response, `404 Not Found`:

```json
{"detail":"Expense 13 not found"}
```
