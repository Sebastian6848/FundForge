import datetime

from fundforge.data.cleaning.series import day, number

from .client import MarketClient


class VolumeClient(MarketClient):
    def turnover(self):
        """Daily turnover in CNY 100 million, aligned by trading date."""
        response = self.baidu_session.get(
            "https://finance.pae.baidu.com/sapi/v1/metrictrend",
            params={
                "financeType": "index",
                "market": "ab",
                "code": "000001",
                "targetType": "market",
                "metric": "amount",
                "finClientType": "pc",
            },
            timeout=10,
            verify=False,
        ).json()
        if str(response.get("ResultCode")) != "0":
            return []
        markets = {}
        for key, series in zip(
            ("total", "shanghai", "shenzhen", "beijing"), response["Result"]["trend"], strict=True
        ):
            values = {}
            for row in series["content"]:
                amount = number(row.get("data", {}).get("amount"))
                if amount is None or amount <= 0:
                    continue
                try:
                    values[day(row.get("marketDate"))] = amount
                except ValueError:
                    continue
            markets[key] = values
        dates = set.intersection(*(set(values) for values in markets.values()))
        return [
            {"date": date, **{key: values[date] for key, values in markets.items()}}
            for date in sorted(dates)[-60:]
        ]

    def get_a_volume_7days(self) -> dict:
        series_name = "a_volume_7days"
        cached = self._get_cache(series_name)
        if cached:
            return cached
        try:
            result = [
                {key: value if key == "date" else f"{value:.2f}亿" for key, value in row.items()}
                for row in reversed(self.turnover()[-7:])
            ]
            data = {
                "success": bool(result),
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            if result:
                self._set_cache(series_name, data, series_name)
            return data
        except Exception as e:  # noqa: BLE001 - preserve the legacy response on provider errors
            return {"success": False, "error": str(e), "data": []}


volume = VolumeClient()
