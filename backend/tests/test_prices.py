from datetime import date

from app.prices import CsvPriceProvider


def write_csv(tmp_path, symbol, rows):
    (tmp_path / f"{symbol}.csv").write_text("date,close\n" + "\n".join(f"{d},{c}" for d, c in rows) + "\n")


def test_returns_close_on_exact_date(tmp_path):
    write_csv(tmp_path, "AAPL", [("2026-01-02", 100.0), ("2026-01-05", 110.0)])
    provider = CsvPriceProvider(tmp_path)
    assert provider.get_close("AAPL", date(2026, 1, 5)) == 110.0


def test_uses_last_available_close_before_date(tmp_path):
    write_csv(tmp_path, "AAPL", [("2026-01-02", 100.0), ("2026-01-05", 110.0)])
    provider = CsvPriceProvider(tmp_path)
    assert provider.get_close("AAPL", date(2026, 1, 3)) == 100.0


def test_returns_none_when_no_price_on_or_before_date(tmp_path):
    write_csv(tmp_path, "AAPL", [("2026-01-05", 110.0)])
    provider = CsvPriceProvider(tmp_path)
    assert provider.get_close("AAPL", date(2026, 1, 1)) is None


def test_returns_none_for_unknown_symbol(tmp_path):
    provider = CsvPriceProvider(tmp_path)
    assert provider.get_close("NOPE", date(2026, 1, 1)) is None
