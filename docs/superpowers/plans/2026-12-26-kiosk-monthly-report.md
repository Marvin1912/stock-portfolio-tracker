# Kiosk Monthly Report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** The kiosk's portfolio tile signals an unread monthly report and opens it full screen.

**Architecture:** The tracker computes the latest ready report on request and stores only which months were read. The frontend shows the report on its own full-screen route and marks it as read once it is rendered.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, PostgreSQL; Angular 22, RxJS, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-26-kiosk-monthly-report-design.md`

## Global Constraints

- A report is ready on the 1st of the following month at 08:00 in `scheduler_timezone`; before that the previous one stays the latest.
- The report calculation does not change.
- Tracker first, frontend second, one PR per repository.
- "Home" always leads to `/touch`; the page returns there after 5 minutes without touch.

## Review Focus

- Home pressed right after opening: the tile must not stay highlighted until the next poll.
- Leaving the page while the read request is running must not cancel it.
- Missing prices or a missing total: shown as "–", never as `NaN` or `0`.
- Reading months that are not ready (current, future) or invalid must not create a row.
- Report request slow or failing: the tile still shows the portfolio values.

---

### Task 1: Report readiness and read state (tracker)

**Files:** Create `app/models/report_read.py`, `alembic/versions/20261226_0000_d2e4f6a8b1c3_create_report_read_table.py`; modify `app/models/__init__.py`, `app/services/report_service.py`; test `tests/test_report_service.py`.

**Produces:** `latest_ready_month(now: datetime.datetime) -> tuple[int, int]`; `ReportService.is_read(db, year, month) -> bool`; `ReportService.mark_read(db, year, month) -> None`; `ReportRead(year, month, read_at)`.

- [ ] Test `latest_ready_month`: 1 Dec 07:59 → (2026, 10); 1 Dec 08:00 → (2026, 11); 1 Jan 07:59 → (2026, 11); 1 Jan 08:00 → (2026, 12); 26 Dec → (2026, 11)
- [ ] Implement; `mark_read` uses `INSERT … ON CONFLICT DO NOTHING`
- [ ] Migration after `c9d1e3f5a7b2`; upgrade, double insert, downgrade against a throwaway PostgreSQL

### Task 2: Endpoints (tracker)

**Files:** Modify `app/schemas/dashboard.py`, `app/routers/dashboard.py`; test `tests/test_dashboard.py`.

**Produces:** `GET /api/v1/portfolio/report/latest` → `{year, month, period_start, period_end, total_value_start, total_value_end, total_delta_eur, total_delta_pct, read, lines: [{ticker, name, quantity, price_start, price_end, delta_eur, delta_pct}]}`, 404 without holdings; `POST /api/v1/portfolio/report/{year}/{month}/read` → 204, 404 if not ready, 422 if invalid.

- [ ] Tests: unread, read, no holdings, configured time zone is used, mark twice, not-ready month creates no row, invalid month
- [ ] Implement

### Task 3: Remove the log-only job (tracker)

**Files:** Modify `app/scheduler.py`, `app/routers/admin.py`, `app/config.py`, `app/main.py`, `.env.example`; tests `tests/test_scheduler.py`, `tests/test_admin.py`.

- [ ] Tests: the scheduler registers exactly the two refresh jobs; `POST /admin/trigger-report` → 404
- [ ] Remove `run_monthly_report`, the job, the endpoint and `monthly_report_cron`; full test suite, ruff, mypy

### Task 4: Service and tile (frontend)

**Files:** Modify `src/app/touch/services/portfolio.service.ts`, `models/portfolio.model.ts`, `components/portfolio-tile/*`; create specs for both.

**Consumes:** the endpoints of Task 2.
**Produces:** `PortfolioReport`; `latestReport$: Observable<PortfolioReport | null>` (every 5 minutes and after marking); `getLatestReport(): Observable<PortfolioReport | null>` (null on 404, error otherwise); `markReportRead(year, month): void`.

- [ ] Tests: unread → highlighted, "Neuer Bericht", link to `/touch/report`; read → link only; 404 and error → no link; values shown while the report is pending
- [ ] Implement

### Task 5: Report page (frontend)

**Files:** Create `src/app/touch/components/touch-report/*`; modify `src/app/app.routes.ts`.

- [ ] Tests: content, "–" for missing values, marks once and only if unread, no marking on error or 404, "Home" in every state, return after 5 minutes, touch restarts the 5 minutes
- [ ] Implement as a route beside the touch layout, so that it fills the whole screen
- [ ] `npm run build`, `npm run test:ci`, look at tile and page in a browser with invented data at 1280 × 720
