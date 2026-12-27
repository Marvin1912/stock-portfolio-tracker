# Bank Balance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Store the closing balance of imported CAMT statements and show it with the total assets on the portfolio page.

**Architecture:** The backend's CAMT import upserts one row per account and day into `finance.account_balance`, in the transaction of the bookings. The tracker reads the newest row per account directly from the shared database, outside its summary cache.

**Tech Stack:** Java/Spring Boot, JAXB, JPA, Flyway; Python 3.12, FastAPI, SQLAlchemy async, Jinja2.

**Spec:** `docs/superpowers/specs/2026-12-27-bank-balance-design.md`

## Global Constraints

- Tasks 1 and 2 are in the `backend` repository, Task 3 is in this one. Branch `feature/bank-balance` in both.
- Backend: checkstyle allows no warnings, existing tests are not modified.
- Only the code `CLBD` counts. A `DBIT` balance is negative.
- No amounts and no account numbers in the log.
- Portfolio value, charts, report, Bitcoin share and touch dashboard do not change.
- Labels: `Bank Account`, `Total Assets`, `as of <ISO date>`. Stale means more than 35 days old.

## Review Focus

- Statement without bookings but with a balance: the balance is stored (Task 2).
- Older statement imported after a newer one: the newer balance stays visible (Task 3).
- Overdrawn account: negative balance lowers the total assets (Tasks 1 and 3).
- Balance without account identification: skipped, the bookings are still imported (Task 1).
- Balance updated while the summary is cached: the next page load shows it (Task 3).

---

### Task 1: Read closing balances (backend, `camt`)

**Files:**
- Create: `camt/src/main/java/com/marvin/camt/model/balance/AccountBalanceDTO.java`
- Modify: `camt/src/main/java/com/marvin/camt/parser/DocumentUnmarshaller.java`
- Test: `camt/src/test/java/com/marvin/camt/parser/DocumentUnmarshallerBalanceTest.java`

**Interfaces:**
- Produces: `record AccountBalanceDTO(String accountId, LocalDate balanceDate, BigDecimal amount, String currency)`
- Produces: `List<AccountBalanceDTO> DocumentUnmarshaller.readClosingBalances(ByteArrayOutputStream file) throws JAXBException`

- [ ] **Step 1: Write failing tests**, each comparing the whole list:
  - `takesOnlyTheClosingBalance`: `OPBD` 100.00 and `CLBD` 250.50 give one balance of 250.50 EUR for the IBAN
  - `aDebitBalanceIsNegative`: `DBIT` 20.00 gives -20.00
  - `takesTheDayOfADateWithTime`: `<DtTm>2026-11-30T23:15:00</DtTm>` gives 2026-11-30
  - `usesTheOtherIdentificationWithoutIban`: `<Othr><Id>4711</Id></Othr>` gives account `4711`
  - `skipsABalanceWithoutAccount` and `findsNothingWithoutClosingBalance` give an empty list
- [ ] **Step 2: Run** `./gradlew :camt:test`. Expected: compilation fails, `readClosingBalances` is missing.
- [ ] **Step 3: Implement** the record and the method. The currency is the `Ccy` of the balance amount.
- [ ] **Step 4: Run** `./gradlew :camt:test :camt:checkstyleMain :camt:checkstyleTest`. Expected: success.
- [ ] **Step 5: Commit** `feat(camt): read closing balances of statements`

### Task 2: Store balances with the import (backend, `costs`)

**Files:**
- Create: `costs/src/main/resources/db/migration/costs/V1_9__account_balance.sql`
- Create: `costs/src/main/java/com/marvin/costs/entity/AccountBalanceEntity.java`
- Create: `costs/src/main/java/com/marvin/costs/repository/AccountBalanceRepository.java`
- Modify: `costs/src/main/java/com/marvin/costs/service/BookingImportService.java`, `Delegator.java`
- Test: `costs/src/test/java/com/marvin/costs/service/AccountBalanceImportTest.java`, `boot/src/integrationTest/java/com/marvin/AccountBalanceImportIT.java`

**Interfaces:**
- Consumes: `AccountBalanceDTO`, `readClosingBalances` from Task 1
- Produces: `BookingImportService.importStatements(List<List<BookingEntryDTO>> documents, List<AccountBalanceDTO> balances)`, transactional. The one-argument method stays.
- Produces: table `finance.account_balance(id, account_id TEXT, balance_date DATE, amount NUMERIC(23,5), currency VARCHAR(3), creation_date, last_modified)`, unique on `(account_id, balance_date)`

- [ ] **Step 1: Write failing unit tests:** an unknown balance is saved as a new entity; a known account and day updates the amount of the existing entity.
- [ ] **Step 2: Write failing integration tests:**
  - a statement without bookings stores its balance
  - importing the same day again leaves one row with the new amount
  - a file whose bookings cannot be stored leaves no balance
  - a statement without `CLBD` still imports its bookings
  - `POST /camt-entries` stores no balance
- [ ] **Step 3: Run** `./gradlew :costs:test`. Expected: compilation fails.
- [ ] **Step 4: Implement.** `Delegator` reads the balances of every document before anything is stored.
- [ ] **Step 5: Run** `./gradlew build checkstyleAll`, then the integration tests with the stack from `docker-compose-it.yaml`. Expected: success.
- [ ] **Step 6: Commit** `feat(costs): store account balances with the CAMT import`

### Task 3: Show bank account and total assets (tracker)

**Files:**
- Create: `app/services/bank_balance_service.py`
- Modify: `app/routers/portfolio.py`, `app/templates/portfolio.html`
- Test: `tests/test_bank_balance_service.py`, `tests/test_portfolio_page.py` (one more query result in the helper)

**Interfaces:**
- Consumes: table `finance.account_balance` from Task 2
- Produces: `BankBalance(value: Decimal, as_of: date, is_stale: bool)`, a frozen dataclass
- Produces: `async def get_bank_balance(db: AsyncSession, today: date) -> BankBalance | None`

- [ ] **Step 1: Write failing service tests:** missing table and no rows give `None`; two accounts are added up with the older date; USD is converted; 35 days is not stale, 36 days is.
- [ ] **Step 2: Write failing page tests:** 25000.00 and 2500.00 show `27500.00` and `as of 2026-11-30`; -500.00 shows `24500.00`; no balance shows neither label; a missing portfolio value shows `Bank Account` but not `Total Assets`; a cached summary still shows a changed balance.
- [ ] **Step 3: Run** `pytest tests/test_bank_balance_service.py tests/test_portfolio_page.py`. Expected: the import fails.
- [ ] **Step 4: Implement** with `to_regclass` for the missing table and `DISTINCT ON (account_id) … ORDER BY account_id, balance_date DESC`. The table is no ORM model, so Alembic does not manage it.
- [ ] **Step 5: Run** `ruff check .`, `mypy app` and `pytest`, and the query against a real PostgreSQL with an older row inserted last. Expected: no new findings, the newest row wins.
- [ ] **Step 6: Commit** `feat: show bank balance and total assets`
