"""Targeted administration, anonymity and retention checks; no scientific execution."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import administration as a
import coordinator as c


class Administration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for key,path in [('STATE',self.root/'queue'),('JOBS',self.root/'jobs'),('WEB',self.root/'web')]:
            path.mkdir();p=patch.object(c,key,path);p.start();self.addCleanup(p.stop)
        for name in ('published','uploads','sessions'):(c.WEB/name).mkdir()
        c.initialize()

    def insert(self, key, state='succeeded', mode='M2', created=1700000000, duration=20, waiting=5, failure=None):
        spec={'mode':mode,'original_filename':'PRIVATE <input>.cif','source_format':'mmcif'}
        with c.connect() as db:
            db.execute('INSERT INTO jobs(id,capability,request,spec,state,created,started,finished,failure) VALUES(?,?,?,?,?,?,?,?,?)',
                       (key*32,'secret-capability','request-'+key,json.dumps(spec),state,created,
                        None if state=='queued' else created+waiting,None if state in ('queued','running') else created+waiting+duration,failure))

    def report(self, **options):
        with c.connect() as db:return a.jobs(db,{'period':'all',**options})

    def test_metrics_and_exact_weighted_median(self):
        self.insert('a',duration=10);self.insert('b',duration=30)
        self.insert('c',state='failed',duration=80,failure='CHARGE_MAPPING_UNPROVEN')
        self.insert('d',state='cancelled',duration=40)
        self.insert('e',state='queued');self.insert('f',state='running')
        r=self.report()
        self.assertEqual(r['total'],6);self.assertEqual(r['success_rate'],2/3)
        self.assertEqual(r['execution'],{'count':4,'mean':40,'median':35})
        self.assertEqual(r['waiting']['count'],5);self.assertEqual(r['failures'],{'mapping':1})
        self.assertFalse(r['ip_analytics_enabled']);self.assertIsNone(r['unique_submitters'])
        self.assertNotIn('secret-capability',json.dumps(r));self.assertNotIn('request-',json.dumps(r))

    def test_expiry_preserves_only_anonymous_aggregates_without_double_count(self):
        self.insert('a');self.insert('b',state='failed',failure='Stage time limit reached')
        before=self.report()
        with patch.object(c,'stop_unit') as stop:
            c.expire();c.expire();self.assertEqual(stop.call_count,2)
        after=self.report()
        for key in ('total','counts','execution','waiting','modes','formats','failures','daily','monthly'):
            self.assertEqual(before[key],after[key],key)
        self.assertEqual(after['history'],[])
        with c.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM jobs').fetchone()[0],0)
            raw=json.dumps([list(row) for row in db.execute('SELECT * FROM usage_rollup')])
            self.assertNotIn('PRIVATE',raw);self.assertNotIn('secret',raw);self.assertNotIn('a'*32,raw)

    def test_expiry_rollup_transaction_rollback(self):
        self.insert('a')
        with self.assertRaises(RuntimeError):
            with c.connect() as db:
                a.archive(db,db.execute('SELECT * FROM jobs').fetchone())
                db.execute('DELETE FROM jobs');raise RuntimeError('interrupted transaction')
        self.assertEqual(self.report()['total'],1)

    def test_retained_attempt_changes_are_counted_once(self):
        self.insert('a',state='failed')
        with c.connect() as db:db.execute("UPDATE jobs SET state='succeeded',attempt='retry' WHERE id=?",('a'*32,))
        self.assertEqual(self.report()['total'],1);self.assertEqual(self.report()['counts']['succeeded'],1)

    def test_filters_periods_and_bounded_history(self):
        self.insert('a',state='failed');self.insert('b')
        self.assertEqual(self.report(state='failed')['history_total'],1)
        self.assertEqual(len(self.report(page=2)['history']),0)
        self.assertEqual(self.report(period='custom',start='2023-11-15',end='2023-11-15')['total'],0)
        for options in ({'period':'bad'},{'state':'succeeded OR 1=1'},{'page':True},{'page':0},{'order':'DROP TABLE jobs'},{'path':'/etc/passwd'},
                        {'period':'custom','start':'2023-11-16','end':'2023-11-15'}):
            with self.assertRaises(ValueError):self.report(**options)
        today=datetime(2026,12,13,tzinfo=timezone.utc).date()
        self.assertEqual(a.period({'period':'week'},today),('2026-12-07','2026-12-13'))
        self.assertEqual(a.period({'period':'year'},today),('2026-01-01','2026-12-13'))

    def test_fixed_read_only_socket_reports_and_redaction(self):
        self.insert('a',state='failed',failure='Traceback /private/file secret')
        reply=c.request({'schema':c.SCHEMA,'operation':'admin_jobs','options':{'period':'all'}})
        self.assertEqual(reply['report']['total'],1)
        self.assertNotIn('/private',json.dumps(reply))
        self.assertNotIn('secret',json.dumps(reply))
        for body in ({'operation':'admin_jobs','options':{},'command':'reboot'}, {'operation':'admin_system','path':'/etc/shadow'}):
            with self.assertRaises(ValueError):c.request({'schema':c.SCHEMA,**body})

    def test_admin_diagnostics_are_specific_but_paths_remain_private(self):
        path=self.root/'diagnostic/output/attempt/worker.stderr';path.parent.mkdir(parents=True)
        path.write_text('Traceback (most recent call last):\n  File /private/worker.py\nWclqError: insertion/alternate location requires vetted adapter\n')
        message=c.preparation_failure(self.root/'diagnostic',diagnostic=True)
        self.assertEqual(message,'WclqError: insertion/alternate location requires vetted adapter')
        path.write_text('ValueError: cannot open /private/file\n')
        self.assertIsNone(c.preparation_failure(self.root/'diagnostic',diagnostic=True))

    def test_cached_system_report_never_runs_commands(self):
        with patch.object(a,'command',side_effect=AssertionError('request must not execute commands')):
            result=a.system();self.assertIn('SwapTotal',result['memory']);self.assertIn('/',result['disks'])

    def test_health_parsing_and_unavailable_package_information(self):
        def fake(args, **kw):
            if args[0]=='dnf':
                self.assertIn('-C',args)
                if 'check-update' in args:return 'openssl.x86_64 3.5.11 baseos\nphp.noarch 8.3.38 appstream'
                if 'updateinfo' in args:return 'RLSA-123 Critical/Sec. openssl.x86_64\nRLSA-123 Critical/Sec. openssl-libs.x86_64'
                if 'history' in args:return 'End time : Fri Dec 11 09:21:25 2026\nReturn-Code : Success'
                if 'needs-restarting' in args:return 'Reboot should not be necessary.'
            if args[0]=='openssl' and 'x509' in args:return 'notAfter=Mar 11 13:33:04 2027 GMT'
            return ''
        with patch.object(a,'command',side_effect=fake):r=a.collect_packages()
        self.assertEqual(r['pending_packages'],2);self.assertEqual(r['security_advisories'],{'Critical':1})
        self.assertFalse(r['reboot_required']);self.assertIsNotNone(r['last_update_check'])
        with patch.object(a,'command',return_value=None):r=a.collect_packages()
        self.assertIsNone(r['pending_packages']);self.assertIsNone(r['security_advisories']);self.assertIsNone(r['last_update_check'])

    def test_command_is_cache_only_and_does_not_change_package_policy(self):
        from subprocess import CompletedProcess
        with patch.object(a.subprocess,'run',return_value=CompletedProcess([],100,'p.x86_64 1 repo','')) as run:
            self.assertIn('p.x86_64',a.command(['dnf','-C','-q','check-update'],accepted=(0,100)))
        self.assertEqual(run.call_args.args[0],['dnf','-C','-q','check-update'])

    def test_coordinator_reads_package_snapshot_without_invoking_dnf(self):
        snapshot=self.root/'maintenance.json';snapshot.write_text(json.dumps({'pending_packages':14,'package_snapshot_at':1700000000}))
        def fake(args,**kw):
            self.assertNotEqual(args[0],'dnf')
            return ''
        with patch.object(a,'PACKAGE_STATUS',snapshot),patch.object(a,'command',side_effect=fake):r=a.collect_system()
        self.assertEqual(r['pending_packages'],14)


if __name__=='__main__':unittest.main()
