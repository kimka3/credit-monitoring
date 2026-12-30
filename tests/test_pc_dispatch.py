import json
import os
import unittest
from datetime import datetime
from unittest.mock import Mock, patch

import credit_monitor_daily as m
from ops.pc import nice_dispatch as pc
from ops.vultr import nice_feed

THURSDAY = datetime(2026, 11, 19, 8, 15, tzinfo=nice_feed.KST)
SATURDAY = datetime(2026, 11, 21, 8, 15, tzinfo=nice_feed.KST)


def response(status=200, text=''):
    r = Mock()
    r.status_code = status
    r.text = text
    r.raise_for_status = Mock()
    return r


class PcDispatchTests(unittest.TestCase):
    def run_main(self, now=THURSDAY, health=None, post_status=204, argv=()):
        session = Mock()
        session.get.return_value = response(text=json.dumps(health or {'last_success': '2026-11-18'}))
        session.post.return_value = response(post_status)
        with patch.object(pc, 'read_token', return_value='github_pat_TEST'), \
                patch.object(pc, 'collect', return_value='QUJD') as collect, \
                patch.object(pc.requests, 'Session') as factory, \
                patch.object(pc, 'log'):
            factory.return_value.__enter__.return_value = session
            code = pc.main(list(argv), now=now)
        return code, session, collect

    def test_dispatches_with_server_side_nice_tables(self):
        code, session, collect = self.run_main()
        self.assertEqual(code, 0)
        collect.assert_called_once()
        url = session.post.call_args.args[0]
        self.assertTrue(url.endswith('/actions/workflows/daily.yml/dispatches'))
        self.assertEqual(session.post.call_args.kwargs['json'],
                         {'ref': 'main', 'inputs': {'nice_disclosures': 'QUJD'}})
        self.assertEqual(session.post.call_args.kwargs['headers']['Authorization'], 'Bearer github_pat_TEST')

    def test_skips_weekends_without_network(self):
        code, session, collect = self.run_main(now=SATURDAY)
        self.assertEqual(code, 0)
        collect.assert_not_called()
        session.post.assert_not_called()

    def test_skips_when_today_already_completed(self):
        code, session, collect = self.run_main(health={'last_success': '2026-11-19', 'active_issues': {}})
        self.assertEqual(code, 0)
        collect.assert_not_called()
        session.post.assert_not_called()

    def test_force_runs_even_if_completed(self):
        code, session, collect = self.run_main(health={'last_success': '2026-11-19', 'active_issues': {}},
                                               argv=['--force'])
        self.assertEqual(code, 0)
        session.post.assert_called_once()

    def test_reports_dispatch_failure(self):
        code, _, _ = self.run_main(post_status=403)
        self.assertEqual(code, 1)

    def test_missing_token_fails_before_collecting(self):
        with patch.object(pc, 'read_token', side_effect=OSError('자격 증명 없음')), \
                patch.object(pc, 'collect') as collect, patch.object(pc, 'log'):
            self.assertEqual(pc.main([], now=THURSDAY), 1)
        collect.assert_not_called()


class ActionsSkipTests(unittest.TestCase):
    def run_monitor(self, env, health):
        with patch.dict(os.environ, env, clear=False), \
                patch.object(m, 'latest_health', return_value=health), \
                patch.object(m, 'main', return_value='ran') as scrape:
            return m.cli(), scrape

    def test_tests_inside_actions_are_not_skipped(self):
        # 회귀 테스트는 Actions 안에서 main()/run_monitor()를 직접 부른다.
        # 오늘 정상 완료 기록이 있어도 건너뛰면 안 된다 (2026-11-26 08:27 실패).
        sentinel = RuntimeError('scrape started')
        with patch.dict(os.environ, self.base_env(), clear=False), \
                patch.object(m, 'latest_health',
                             return_value={'last_success': m.TODAY, 'active_issues': {}}) as health, \
                patch.object(m, 'scrape_all', side_effect=sentinel):
            with self.assertRaises(RuntimeError) as ctx:
                m.run_monitor()
        self.assertIs(ctx.exception, sentinel)
        health.assert_not_called()

    def base_env(self, **extra):
        env = {'GITHUB_ACTIONS': 'true', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
               'NICE_DISCLOSURES': '', 'FORCE_RUN': 'false'}
        env.update(extra)
        return env

    def test_backup_trigger_skips_after_successful_run_today(self):
        result, scrape = self.run_monitor(self.base_env(), {'last_success': m.TODAY, 'active_issues': {}})
        self.assertEqual(result, 0)
        scrape.assert_not_called()

    def test_schedule_delayed_past_midnight_does_not_run_as_the_next_day(self):
        # 12/15 예약이 12/16 02:00에 돌아 NICE 실패 알림을 새벽에 보냈다.
        yesterday = {'last_success': '2026-12-15', 'last_collected': '2026-12-15', 'active_issues': {}}
        def run(event, *when):
            with patch.object(m, 'NOW', datetime(2026, 12, *when, tzinfo=nice_feed.KST)):
                return self.run_monitor(self.base_env(GITHUB_EVENT_NAME=event), yesterday)[0]
        self.assertEqual(run('schedule', 16, 2, 0), 0)
        self.assertEqual(run('schedule', 19, 9, 0), 0)      # 금요일 예약이 토요일로 밀림
        self.assertEqual(run('schedule', 16, 12, 9), 'ran')
        self.assertEqual(run('workflow_dispatch', 16, 7, 24), 'ran')

    def test_backup_trigger_runs_if_today_not_completed(self):
        result, _ = self.run_monitor(self.base_env(), {'last_success': '2026-01-01', 'active_issues': {}})
        self.assertEqual(result, 'ran')

    def test_backup_trigger_skips_when_only_late_disclosure_warning_remains(self):
        health = {'last_success': '2026-01-01', 'last_collected': m.TODAY,
                  'active_issues': {'k': '보충조회에서 미발송 공시 발견 1건 (지연 공시/누락 가능)'}}
        result, scrape = self.run_monitor(self.base_env(), health)
        self.assertEqual(result, 0)
        scrape.assert_not_called()

    def test_backup_trigger_runs_if_today_had_warnings(self):
        result, _ = self.run_monitor(self.base_env(), {'last_success': m.TODAY, 'active_issues': {'k': 'x'}})
        self.assertEqual(result, 'ran')

    def test_backup_reuses_only_verified_same_day_nice_sources(self):
        stats = {name: {'raw': 10, 'parsed': 2, 'changes': 1} for name in m.NICE_SOURCES}
        health = {'nice_verified': m.TODAY, 'latest_sources': stats}
        with patch.dict(os.environ, self.base_env()):
            self.assertEqual(m.verified_nice_today(health), stats)
            self.assertFalse(m.verified_nice_today(dict(health, nice_verified='2000-01-01')))
            self.assertFalse(m.verified_nice_today(dict(health, latest_sources={'NICE Watch': {}})))
        for env in (self.base_env(FORCE_RUN='true'), self.base_env(NICE_DISCLOSURES='QUJD')):
            with patch.dict(os.environ, env):
                self.assertFalse(m.verified_nice_today(health))

    def test_supplied_tables_are_processed_without_verified_github_collection(self):
        result, _ = self.run_monitor(self.base_env(NICE_DISCLOSURES='QUJD'), {'last_success': m.TODAY, 'active_issues': {}})
        self.assertEqual(result, 'ran')

    def test_late_backup_after_github_is_skipped_only_on_complete_day(self):
        health = dict(last_collected=m.TODAY, nice_verified=m.TODAY, nice_origin='github')
        env = self.base_env(NICE_DISCLOSURES='QUJD')
        result, scrape = self.run_monitor(env, health)
        self.assertEqual(result, 0)
        scrape.assert_not_called()
        for change in (dict(last_collected='2000-01-01'), dict(nice_origin='supplied'),
                       dict(nice_verified='2000-01-01')):
            self.assertEqual(self.run_monitor(env, dict(health, **change))[0], 'ran')
        self.assertEqual(self.run_monitor(dict(env, FORCE_RUN='true'), health)[0], 'ran')

    def test_manual_force_is_never_skipped(self):
        result, _ = self.run_monitor(self.base_env(FORCE_RUN='true'), {'last_success': m.TODAY, 'active_issues': {}})
        self.assertEqual(result, 'ran')


if __name__ == '__main__':
    unittest.main()
