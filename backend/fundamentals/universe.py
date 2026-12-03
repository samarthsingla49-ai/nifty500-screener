"""Universe loader for NSE Nifty 500 constituents with local CSV cache fallback."""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import pandas as pd
import requests

logger = logging.getLogger(__name__)

NIFTY_500_CSV_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
DEFAULT_CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "ind_nifty500list.csv"

_REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.niftyindices.com/",
}


@dataclass(frozen=True)
class StockConstituent:
    """Represents a single Nifty 500 constituent."""

    company_name: str
    industry: str
    symbol: str
    isin: str

    @property
    def yf_symbol(self) -> str:
        """Return Yahoo Finance NSE ticker symbol."""
        return f"{self.symbol}.NS"


def _parse_nifty500_dataframe(df: pd.DataFrame) -> List[StockConstituent]:
    """Parse and validate a Nifty 500 DataFrame into StockConstituent objects."""
    normalized_cols = {col.strip().lower(): col for col in df.columns}

    required_map = {
        "company name": "company_name",
        "industry": "industry",
        "symbol": "symbol",
        "isin code": "isin",
    }

    resolved = {}
    for expected_lower, field_name in required_map.items():
        if expected_lower in normalized_cols:
            resolved[field_name] = normalized_cols[expected_lower]
        elif field_name in normalized_cols:
            resolved[field_name] = normalized_cols[field_name]
        else:
            raise ValueError(
                f"Missing required column '{expected_lower}' in Nifty 500 CSV. "
                f"Found columns: {list(df.columns)}"
            )

    constituents: List[StockConstituent] = []
    seen_symbols = set()

    for _, row in df.iterrows():
        symbol = str(row[resolved["symbol"]]).strip().upper()
        if not symbol or symbol == "NAN" or symbol in seen_symbols:
            continue
        # Skip dummy/placeholder rows if any
        if symbol.startswith("DUMMY"):
            continue

        seen_symbols.add(symbol)
        company_name = str(row[resolved["company_name"]]).strip()
        industry = str(row[resolved["industry"]]).strip()
        isin = str(row[resolved["isin"]]).strip()

        constituents.append(
            StockConstituent(
                company_name=company_name,
                industry=industry,
                symbol=symbol,
                isin=isin,
            )
        )

    return constituents


def load_nifty500_universe(
    cache_path: Optional[Path] = None,
    url: str = NIFTY_500_CSV_URL,
    timeout: int = 15,
    force_cache: bool = False,
) -> List[StockConstituent]:
    """Load Nifty 500 constituents from NSE URL, falling back to local CSV cache.

    When the online fetch succeeds, the local cache CSV is refreshed.
    """
    cache_file = Path(cache_path) if cache_path else DEFAULT_CACHE_PATH
    cache_file.parent.mkdir(parents=True, exist_ok=True)

    if not force_cache:
        try:
            response = requests.get(url, headers=_REQUEST_HEADERS, timeout=timeout)
            response.raise_for_status()
            csv_text = response.text
            df = pd.read_csv(io.StringIO(csv_text))
            constituents = _parse_nifty500_dataframe(df)
            if not constituents:
                raise ValueError("Fetched Nifty 500 CSV contained 0 valid constituents.")
            cache_file.write_text(csv_text, encoding="utf-8")
            logger.info("Loaded %d Nifty 500 constituents from %s", len(constituents), url)
            return constituents
        except Exception as exc:
            logger.warning(
                "Failed to fetch Nifty 500 CSV from %s (%s). Falling back to local cache: %s",
                url,
                exc,
                cache_file,
            )

    if not cache_file.exists():
        raise FileNotFoundError(
            f"Unable to fetch Nifty 500 CSV online and local fallback cache does not exist: {cache_file}"
        )

    df = pd.read_csv(cache_file)
    constituents = _parse_nifty500_dataframe(df)
    logger.info("Loaded %d Nifty 500 constituents from local cache %s", len(constituents), cache_file)
    return constituents
