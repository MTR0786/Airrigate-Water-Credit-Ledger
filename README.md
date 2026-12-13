# Airrigate – Water Credit Ledger

A backend application for managing verified water-saving credits through a secure, auditable double-entry ledger.

## Overview

The Water Credit Ledger manages the issuance, transfer and retirement of water credits.

**1 Water Credit = 1,000 litres of verified water saved.**

The system maintains accurate account balances, prevents double spending, supports idempotent operations and provides a SHA-256 hash chain for transaction integrity.

## Technology Stack

- **Backend:** Python, FastAPI
- **Database:** PostgreSQL 16
- **ORM:** SQLAlchemy
- **Data Validation:** Pydantic
- **Database Migrations:** Alembic
- **Testing:** Pytest, HTTPX
- **Containerization:** Docker, Docker Compose

## Key Features

- Account creation for projects and buyers.
- Water credit batch issuance.
- Credit transfers between accounts.
- Credit retirement with beneficiary information.
- Double-entry ledger accounting.
- Account balance and transaction statement APIs.
- Idempotency key support to prevent duplicate operations.
- Transaction-level concurrency control.
- SHA-256 hash chain for audit integrity.
- Audit verification for balances and transaction records.
- Docker-based application deployment.

## Project Structure

```text
Airrigate/
│
├── app/
│   ├── routes/
│   │   ├── accounts.py
│   │   ├── batches.py
│   │   ├── transfers.py
│   │   ├── retirements.py
│   │   ├── balances.py
│   │   ├── batch_queries.py
│   │   └── audit.py
│   │
│   ├── services/
│   │   ├── account_service.py
│   │   ├── batch_service.py
│   │   ├── transfer_service.py
│   │   ├── retirement_service.py
│   │   ├── balance_service.py
│   │   ├── batch_query_service.py
│   │   └── audit_service.py
│   │
│   ├── database.py
│   ├── errors.py
│   ├── main.py
│   ├── model.py
│   └── schemas.py
│
├── migrations/
├── test/
│   └── test_api.py
│
├── operations.jsonl
├── replay.py
├── verify_replay.py
├── results.csv
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── alembic.ini
└── README.md
```

## Ledger Design

The system follows double-entry accounting.

Every transaction creates corresponding debit and credit entries.

### 1. Issuance

When 500 credits are issued:

| Account | Change |
|---|---:|
| SYS-ISSUANCE | -500 |
| Project Account | +500 |

### 2. Transfer

When 100 credits are transferred:

| Account | Change |
|---|---:|
| Sender | -100 |
| Receiver | +100 |

### 3. Retirement

When 40 credits are retired:

| Account | Change |
|---|---:|
| Buyer Account | -40 |
| SYS-RETIRED | +40 |

This ensures that every transaction is balanced.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/accounts` | Create an account |
| POST | `/batches` | Issue a credit batch |
| POST | `/transfers` | Transfer credits |
| POST | `/retirements` | Retire credits |
| GET | `/accounts/{id}/balances` | Get account balances |
| GET | `/accounts/{id}/statement` | Get account statement |
| GET | `/batches/{id}` | Get batch details |
| GET | `/audit/verify` | Verify ledger integrity |

Interactive API documentation is available through Swagger UI at `/docs`.

## Idempotency

Batch issuance, transfers and retirements require an `Idempotency-Key` header.

- Repeated requests with the same key and payload return the original result.
- Reusing a key with a different payload returns a conflict error.
- Rejected requests are not stored as successful operations.

## Concurrency and Data Integrity

The application uses database transactions and row-level locking to prevent concurrent spending of the same credits.

A PostgreSQL transaction-level advisory lock serializes transaction hash-chain updates.

The SHA-256 hash chain links each transaction to the previous transaction using its previous hash and canonical transaction data.

The audit verification checks:

- Transaction hash-chain validity.
- Ledger balance consistency.
- Negative account balances.
- Batch accounting balance.

## Installation and Setup

### Option 1: Run with Docker (Recommended)

**Prerequisites:**
- Docker Desktop
- Docker Compose

Clone the repository:

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd Airrigate
```

Start the application:

```bash
docker compose up --build -d
```

Check running containers:

```bash
docker compose ps
```

Access the application:

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs

Stop the application:

```bash
docker compose down
```

### Option 2: Run Locally

**Prerequisites:**
- Python 3.12+
- PostgreSQL 16+

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the `.env` file:

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/airrigate_db
```

Run database migrations:

```bash
alembic upgrade head
```

Start the application:

```bash
uvicorn app.main:app --reload
```

## Testing

Run automated tests:

```bash
python -m pytest -v
```

**Latest test result:**

- 8 tests passed.
- 0 test failures.

The test suite covers account creation, duplicate handling, quantity validation, batch idempotency, transfers, retirements, audit verification and concurrent transfers.

## Operation Replay and Audit Verification

The project includes:

- `operations.jsonl` – Sample operations.
- `replay.py` – Executes the operations.
- `results.csv` – Stores operation results.
- `verify_replay.py` – Verifies the ledger and generates a summary.

Run the replay:

```bash
python replay.py
```

Verify the ledger:

```bash
python verify_replay.py
```

### Replay Results

The application was tested using all 49 requests provided in `operations.jsonl`.

**Request Summary:**

- Total requests: 49
- Successful requests (HTTP 201): 26
- Rejected requests: 23

**Rejected Requests by Error Code:**

| Error Code | Count |
|---|---:|
| insufficient_balance | 5 |
| wrong_account_type | 3 |
| invalid_quantity | 3 |
| idempotency_key_reused | 2 |
| account_not_found | 2 |
| missing_beneficiary | 2 |
| account_exists | 1 |
| invalid_account_id | 1 |
| batch_exists | 1 |
| same_account | 1 |
| batch_not_found | 1 |
| missing_idempotency_key | 1 |
| **Total** | **23** |

All 49 operations were processed in the specified order. Successful idempotent retries returned the original response without creating duplicate ledger transactions.

The detailed results are available in `results.csv`.


### Latest Audit Results

| Audit Check | Result |
|---|---|
| Total transactions | 49 |
| Hash chain valid | True |
| Balances match | True |
| No negative balances | True |
| Batches balanced | True |
| First broken transaction | None |

### Final Batch Summary

| Batch ID | Credits Issued | Outstanding | Retired |
|---|---:|---:|---:|
| B-2026-001 | 500 | 20 | 480 |
| B-2026-002 | 300 | 0 | 300 |
| B-2026-003 | 250 | 175 | 75 |
| **Total** | **1,050** | **195** | **855** |

All issued credits are accounted for.

## Error Handling

The API returns structured JSON error responses.

Example:

```json
{
  "error": "insufficient_balance",
  "message": "Insufficient credits available"
}
```

HTTP status codes are used to distinguish validation errors, missing resources and transaction conflicts.

## Future Improvements

- Retirement certificate generation.
- Historical balance queries.
- Structured application logging.
- Continuous integration with GitHub Actions.
- Additional audit and tampering tests.

## Author

Developed as part of the Airrigate Backend Intern Assignment.

**Project:** Water Credit Ledger

**Backend:** Python | FastAPI | PostgreSQL | SQLAlchemy | Docker

