from fundforge.data.providers.akshare.rows import value


def boards():
    import akshare as ak

    board_df = ak.stock_sector_spot()
    if board_df is None or board_df.empty:
        return []
    boards = []
    for _, row in board_df.iterrows():
        label = row.get("label") if hasattr(row, "get") else None
        name = value(row, 1, "行业", "板块", "name")
        if label and name:
            boards.append({"label": str(label), "name": str(name)})
    return boards


def members(board):
    import akshare as ak

    cons_df = ak.stock_sector_detail(sector=board["label"])
    if cons_df is None or cons_df.empty:
        return []
    return [
        (
            stock_row.get("code") if hasattr(stock_row, "get") else None,
            stock_row.get("name") if hasattr(stock_row, "get") else None,
        )
        for _, stock_row in cons_df.iterrows()
    ]
