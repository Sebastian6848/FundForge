import re


def normalize_fund_code(code):
    code = str(code or '').strip().strip('"').strip("'")
    return code.zfill(6) if re.match(r'^\d{1,6}$', code) else code
