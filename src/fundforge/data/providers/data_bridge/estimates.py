from fundforge.data.providers.data_bridge.client import DataServiceClient


def bridge_estimate(fund_code):
    payload = DataServiceClient(timeout=1.5).get_fund_estimates([fund_code])
    for item in payload["data"]["items"]:
        if item.get("code") == fund_code and item.get("data"):
            data = item["data"]
            return dict(
                name=data.get("name"),
                net_worth=data.get("nav"),
                net_worth_date=data.get("navDate"),
                estimate_value=data.get("estimatedNav"),
                estimate_change=data.get("estimatedChangePercent"),
                estimate_time=data.get("estimateTime"),
            )
