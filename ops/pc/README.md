# NICE 예비 수집

GitHub Actions가 평일 08:05(한국시간)에 NICE 일반·SF·유동화익스포저·Watch를 직접 조회한다.
원본 4종이 정상일 때 다른 평가사를 수집하고 발송한다. 첫 시도에서 NICE 검증을 마치지 못하면
실행 로그에 경고를 남기고 발송과 저장을 보류한다. 08:37에도 당일 수집이 끝나지 않았으면
GitHub가 다시 실행해 수집된 내용과 미해결 경고를 처리한다. 예약 실행은 지연될 수 있다.

2026-12-14 현재 GitHub에서 NICE가 HTTP 400을 반환해 국내에서 수집한 원본이 필요할 수 있다.
기존 PC 예약 작업은 08:15에 당일 완료 여부를 확인하고 미완료 시 공개 공시 표를 담아
`daily.yml`을 호출한다. 08:27 외부 타이머 호출도 당일 수집 완료 시 건너뛴다.

직접 조회 확인은 Actions의 Source Connection Diagnostics 마지막 단계에서 할 수 있다.
이 검사는 예비 원본·당일 저장 자료를 사용하지 않으며 알림을 발송하지 않는다.
운영 결과는 `state/health.json`의 `nice_verified`와 `last_collected`가 모두 당일이고
`nice_origin`이 `github`이면 GitHub 직접 수집 완료다. `supplied`는 전달받은 공시를 사용한 실행이다.

## 설치

1. 저장소를 PC의 상설 위치에 받는다 (예: `C:\Users\<사용자>\credit-monitoring`).
2. GitHub에서 Fine-grained token을 만든다.
   - Repository access: Only select repositories → `credit-monitoring`
   - Permissions → Repository → Actions: **Read and write** (다른 권한 없음)
3. 토큰을 Windows 자격 증명 관리자에 저장한다. 프롬프트에 토큰을 붙여넣는다(화면에 안 보임).
   ```
   cmdkey /generic:credit-monitoring-github /user:github /pass
   ```
4. 시험 실행 (한 번 실행되고 팀방에 메시지가 간다):
   ```
   python ops\pc\nice_dispatch.py --force
   ```
5. 예약 작업 등록:
   ```
   powershell -ExecutionPolicy Bypass -File ops\pc\register_task.ps1
   ```

## 확인과 해제

- 로그: `%LOCALAPPDATA%\credit-monitoring\pc-trigger.log` (토큰은 기록하지 않음)
- 작업 스케줄러: `CreditMonitor-NICE`
- 수동으로 다시 돌리기: GitHub Actions에서 Run workflow 시 `force_run` 체크
- NICE 차단이 풀리면 해제한다.
  ```
  Unregister-ScheduledTask -TaskName CreditMonitor-NICE -Confirm:$false
  cmdkey /delete:credit-monitoring-github
  ```
- 토큰 만료 전에 새 토큰으로 3번을 다시 실행한다.
