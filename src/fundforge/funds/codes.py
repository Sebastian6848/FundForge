import re


def _normalize_fund_code(code):
    code = str(code or '').strip()
    return code.zfill(6) if re.match(r'^\d{1,6}$', code) else code
