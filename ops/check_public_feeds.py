"""Verify public NICE disclosures published by KOFIA. No data written to the repository."""
from datetime import datetime, timedelta, timezone
import subprocess
import xml.etree.ElementTree as ET
from urllib.request import Request, urlopen

today = datetime.now(timezone(timedelta(hours=9))).date()
start = today - timedelta(days=30)
url = "https://www.kofiabond.or.kr/proframeWeb/XMLSERVICES/"
body = f"""<message><proframeHeader><pfmAppName>BIS-KOFIABOND</pfmAppName>
<pfmSvcName>BISCdtRnkHotSrchSO</pfmSvcName><pfmFnName>select</pfmFnName>
</proframeHeader><systemHeader/><BISCdtRnkHotDTO><schField>1</schField>
<creditEstCd>A15002</creditEstCd><companyNm/><schData>1</schData>
<standardDt1>{start:%Y%m%d}</standardDt1><standardDt2>{today:%Y%m%d}</standardDt2>
</BISCdtRnkHotDTO></message>""".encode()
try:
    with urlopen(Request(url, data=body, headers={'Content-Type':'application/xml'}), timeout=25) as response:
        data = response.read()
    print('PUBLIC urllib success')
except OSError as error:
    print('PUBLIC urllib', str(error)[:140])
    data = subprocess.check_output(['curl', '--silent','--show-error','--fail','--max-time','25',
                                    '-H','Content-Type: application/xml','--data-binary','@-',url],input=body)
    print('PUBLIC curl success')
root = ET.fromstring(data)
rows = root.findall('./message/BISCdtRnkHotListDTO/BISCdtRnkHotDTO')
assert rows and len(rows) == int(root.findtext('./message/BISCdtRnkHotListDTO/dbio_total_count_'))
assert all(r.findtext('val1') == 'A15002' for r in rows)
print('PUBLIC',len(rows),'NICE bonds',sum(bool(r.findtext('creditWatch')) for r in rows),'Watch')
