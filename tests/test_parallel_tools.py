"""Cancellation and deadlines for the two independent M1 feature branches."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time
import unittest
from dreamm_m1 import native_m1 as native
from dreamm_m1.identity import M1Error


class ParallelToolsTests(unittest.TestCase):
    def test_success_and_nonzero_exit_keep_existing_tool_semantics(self):
        cancel=Event();token=native._TOOL_CANCEL.set(cancel)
        try:
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(native._tool([sys.executable,'-c','print(42)'],Path(d),'ok',5),b'42\n')
                with self.assertRaisesRegex(M1Error,'failed'):
                    native._tool([sys.executable,'-c','raise SystemExit(4)'],Path(d),'bad',5)
        finally:native._TOOL_CANCEL.reset(token)

    @unittest.skipUnless(os.name=='posix','POSIX subprocess cleanup')
    def test_cancellation_reaps_the_running_child(self):
        cancel=Event();token=native._TOOL_CANCEL.set(cancel)
        try:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);pidfile=root/'pid'
                code='import os,time,pathlib;pathlib.Path('+repr(str(pidfile))+').write_text(str(os.getpid()));time.sleep(30)'
                def cancel_when_started():
                    for _ in range(100):
                        if pidfile.is_file():
                            cancel.set()
                            return
                        time.sleep(.05)
                trigger=Thread(target=cancel_when_started);trigger.start()
                try:
                    with self.assertRaisesRegex(M1Error,'independent feature branch failed'):
                        native._tool([sys.executable,'-c',code],root,'cancel',10)
                finally:trigger.join()
                self.assertTrue(pidfile.is_file())
                with self.assertRaises(ProcessLookupError):os.kill(int(pidfile.read_text()),0)
        finally:native._TOOL_CANCEL.reset(token)

    def test_timeout_remains_enforced(self):
        token=native._TOOL_CANCEL.set(Event())
        try:
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(subprocess.TimeoutExpired):
                    native._tool([sys.executable,'-c','import time;time.sleep(30)'],Path(d),'timeout',.2)
        finally:native._TOOL_CANCEL.reset(token)
