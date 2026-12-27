from fundforge.data.providers.akshare.sectors import normalize_boards


def boards(limit):
    import akshare as ak

    return normalize_boards(ak.stock_board_industry_name_em(), limit)
