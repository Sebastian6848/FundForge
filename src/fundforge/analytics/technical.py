"""Backward-looking indicators in the input bar's price basis and period."""

from statistics import fmean, pstdev


def technical_bars(rows):
    closes = []
    result = []
    gains = losses = atr = signal = fast = slow = 0.0
    for i, row in enumerate(rows):
        close = row["close"]
        previous = closes[-1] if closes else close
        closes.append(close)
        metrics = {}
        for n in (5, 10, 20):
            if len(closes) >= n:
                metrics[f"MA{n}"] = fmean(closes[-n:])
        if len(closes) >= 20:
            width = 2 * pstdev(closes[-20:])
            metrics.update(UPPER=metrics["MA20"] + width, LOWER=metrics["MA20"] - width)
        # MACD starts both exponential averages at the first observed close.
        fast = fast + 2 / 13 * (close - fast) if i else close
        slow = slow + 2 / 27 * (close - slow) if i else close
        diff = fast - slow
        signal += 2 / 10 * (diff - signal)
        if i >= 33:
            metrics.update(DIF=diff, DEA=signal, MACD=2 * (diff - signal))
        if i:
            # Wilder seed is the mean of 14 actual changes, then smoothing by 1/14.
            delta = close - previous
            tr = max(row["high"], previous) - min(row["low"], previous)
            n = min(i, 14)
            gains += (max(delta, 0) - gains) / n
            losses += (max(-delta, 0) - losses) / n
            atr += (tr - atr) / n
            if i >= 14:
                metrics["ATR14"] = atr
                if gains + losses:
                    metrics["RSI14"] = 100 * gains / (gains + losses)
        result.append(dict(row, indicators={k: round(v, 8) for k, v in metrics.items()}))
    return result
