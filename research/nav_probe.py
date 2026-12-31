"""国内投信の基準価額をどこから取れるか試す"""
import re, requests
H = {"User-Agent": "Mozilla/5.0 (personal research; low frequency)", "Accept-Language": "ja"}
for u in ("https://toushin-lib.fwg.ne.jp/FdsWeb/FDST030000/csv-file-download?isinCd=JP90C000R0J2&associFundCd=89311248",
          "https://toushin-lib.fwg.ne.jp/FdsWeb/FDST030000?isinCd=JP90C000R0J2", "https://toushin-lib.fwg.ne.jp/robots.txt",
          "https://toushin-lib.fwg.ne.jp/FdsWeb/FDST030000/csv-file-download?isinCd=&associFundCd=8931A236",
          "https://www.sbiam.co.jp/fund/memo/sa_202306080A.html", "https://www.sbiam.co.jp/fund/memo/sa_2024081601.html", "https://www.sbiam.co.jp/robots.txt",
          "https://www.wealthadvisor.co.jp/snapshot/202306080A", "https://itf.minkabu.jp/fund/8931A236"):
    try:
        r = requests.get(u, headers=H, timeout=40); t = r.content.decode("cp932" if "csv" in u else "utf8", "replace"); print("==", u, r.status_code, len(t), repr(t[:250])); print("   ISIN", set(re.findall(r"JP90C000\w{4}", t)), "csv", re.findall(r'[^"\' ]*(?:csv|\.json|chart)[^"\' ]*', t)[:12]); print("   末尾", repr(t[-160:]) if "csv" in u else "")
    except Exception as e: print("==", u, repr(e)[:150])
