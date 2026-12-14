"""Read-only checks of the public NICE disclosure pages with system TLS."""
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import re


def check(url):
    try:
        with urlopen(Request(url, headers={'User-Agent': 'CreditMonitor/1.0'}), timeout=18) as r:
            body = r.read(2_000_001).decode('utf-8', errors='replace')
            title = re.search(r'<title[^>]*>(.*?)</title>', body, re.S | re.I)
            print('PUBLIC', r.geturl().split('?')[0], r.status, len(body),
                  title[1].strip()[:80] if title else '', '기업명' in body, '등급감시부호' in body)
    except HTTPError as exc:
        print('PUBLIC', url.split('?')[0], exc.code)
    except OSError as exc:
        print('PUBLIC', url.split('?')[0], type(exc).__name__, str(exc)[:150])


today = datetime.now(timezone(timedelta(hours=9))).date()
params = urlencode(dict(today=today, cmpCd='', strDate=today - timedelta(days=30),
                        endDate=today, ratingGubn='RO', searchType='0'))
check('https://www.nicerating.com/disclosure/totalWatchList.do')
check('https://www.nicerating.com/disclosure/ratingChangeList.do?' + params)
check('https://m.nicerating.com:444/disclosure/ratingChangeList.do')
check('https://www.nicerating.co.kr/')
