"""APScheduler jobs.

Daily 06:30 — pull legislator trades, refresh legislator roster, run research agent.
Monday 07:00 UTC — 13F refresh.
Hourly (11–21 UTC) — refresh recent congressional trades.
"""
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

import congress
import funds_13f
import t212
from research import agent as research_agent

log = logging.getLogger("scheduler")


def _job_research_daily():
    try:
        congress.ingest_recent(days=180)
    except Exception as e:
        log.exception("congress ingest failed: %s", e)
    try:
        # Refresh legislator roster + re-map bioguide_ids daily so new members
        # and any trades added by the ingest above get linked correctly.
        congress.ingest_legislators()
        congress.backfill_bioguide_ids()
    except Exception as e:
        log.exception("legislator refresh failed: %s", e)
    try:
        research_agent.run_for_today()
    except Exception as e:
        log.exception("research agent failed: %s", e)


def _job_13f_weekly():
    try:
        funds_13f.ingest_all()
    except Exception as e:
        log.exception("13F ingest failed: %s", e)


def _job_ptr_hourly():
    try:
        congress.ingest_recent(days=7)
        congress.backfill_bioguide_ids()
    except Exception as e:
        log.exception("PTR refresh failed: %s", e)


def _job_earnings_daily():
    # Held tickers' next-earnings date rolls forward after each report, so a
    # daily refresh keeps the calendar current between portfolio changes.
    try:
        res = t212.refresh_all_earnings()
        log.info("daily earnings refresh: %s", res)
    except Exception as e:
        log.exception("earnings refresh failed: %s", e)


def start() -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone="UTC")
    # 10:30 UTC ≈ 06:30 ET, before US market open
    sched.add_job(_job_research_daily, CronTrigger(hour=10, minute=30), id="research_daily")
    sched.add_job(_job_ptr_hourly, CronTrigger(hour="11-21", minute=15), id="ptr_hourly")
    sched.add_job(_job_earnings_daily, CronTrigger(hour=11, minute=0), id="earnings_daily")
    sched.add_job(_job_13f_weekly, CronTrigger(day_of_week="mon", hour=7, minute=0), id="13f_weekly")
    sched.start()
    log.info("scheduler started")
    return sched
