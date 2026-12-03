"""CLI entry point for the Nifty 500 Fundamental Engine."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import List, Optional

from tabulate import tabulate

from backend.fundamentals.db import DEFAULT_DB_PATH, get_connection, get_top_scored_stocks, upsert_stock_result
from backend.fundamentals.fetcher import fetch_stock_fundamentals
from backend.fundamentals.scorer import score_fundamentals
from backend.fundamentals.universe import StockConstituent, load_nifty500_universe


def _fmt_num(val: Optional[float], suffix: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{val:.1f}{suffix}"


def format_top_stocks_table(rows: List[dict]) -> str:
    """Format queried stock rows as a readable ASCII table."""
    table_rows = []
    for idx, row in enumerate(rows, start=1):
        pillars = "".join(
            [
                "P" if row["profitability_pass"] else "-",
                "G" if row["growth_pass"] else "-",
                "B" if row["balance_sheet_pass"] else "-",
                "V" if row["valuation_pass"] else "-",
            ]
        )
        sector_tag = "FIN" if row["is_financial_sector"] else "STD"
        table_rows.append(
            [
                idx,
                row["symbol"],
                row["company_name"][:24],
                sector_tag,
                f"{row['total_score']:.1f}",
                pillars,
                _fmt_num(row["roe"], "%"),
                _fmt_num(row["roce"], "%"),
                _fmt_num(row["revenue_growth"], "%"),
                _fmt_num(row["eps_growth"], "%"),
                _fmt_num(row["debt_to_equity"], "x"),
                _fmt_num(row["pe_ratio"], "x"),
            ]
        )

    headers = [
        "#",
        "Symbol",
        "Company",
        "Type",
        "Score",
        "Pillars",
        "ROE",
        "ROCE",
        "RevGr",
        "EPSGr",
        "D/E",
        "P/E",
    ]
    return tabulate(table_rows, headers=headers, tablefmt="rounded_outline")


def run_pipeline(
    limit: Optional[int] = None,
    symbols: Optional[List[str]] = None,
    delay: float = 0.4,
    db_path: Optional[Path] = None,
    top_n: int = 10,
    force_cache: bool = False,
) -> int:
    """Run universe loading, fetching, scoring, DB persistence, and table display."""
    constituents: List[StockConstituent] = load_nifty500_universe(force_cache=force_cache)

    if symbols:
        wanted = {s.strip().upper() for s in symbols if s.strip()}
        constituents = [c for c in constituents if c.symbol in wanted]

    if limit is not None and limit > 0:
        constituents = constituents[:limit]

    if not constituents:
        print("No matching stocks found to process.", file=sys.stderr)
        return 1

    conn = get_connection(db_path)
    try:
        total = len(constituents)
        for idx, stock in enumerate(constituents, start=1):
            logging.info("[%d/%d] Processing %s (%s)", idx, total, stock.symbol, stock.industry)
            metrics = fetch_stock_fundamentals(stock)
            score = score_fundamentals(metrics, nse_industry=stock.industry)
            upsert_stock_result(conn, stock, metrics, score)

            if idx < total and delay > 0:
                import time

                time.sleep(delay)

        top_rows = get_top_scored_stocks(conn, limit=top_n)
        print("\nTop Scored Nifty 500 Stocks (from SQLite):")
        print(format_top_stocks_table(top_rows))
        print(f"\nDatabase saved to: {db_path or DEFAULT_DB_PATH}")
    finally:
        conn.close()

    return 0


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Nifty 500 Fundamental Engine CLI")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of stocks to fetch (e.g. 10, 15)")
    parser.add_argument("--symbols", type=str, default=None, help="Comma-separated NSE symbols to process")
    parser.add_argument("--delay", type=float, default=0.4, help="Seconds to wait between yfinance requests")
    parser.add_argument("--top", type=int, default=10, help="Number of top scored stocks to display")
    parser.add_argument("--db-path", type=str, default=None, help="Override SQLite database path")
    parser.add_argument("--force-cache", action="store_true", help="Use local Nifty 500 CSV cache without network fetch")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    symbols_list = args.symbols.split(",") if args.symbols else None
    db_path = Path(args.db_path) if args.db_path else None

    return run_pipeline(
        limit=args.limit,
        symbols=symbols_list,
        delay=args.delay,
        db_path=db_path,
        top_n=args.top,
        force_cache=args.force_cache,
    )


if __name__ == "__main__":
    raise SystemExit(main())
