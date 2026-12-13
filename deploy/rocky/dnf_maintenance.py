"""Refresh DREAMM's private cached status after an existing DNF transaction."""
import logging
from pathlib import Path
import subprocess
import dnf


class DreammMaintenance(dnf.Plugin):
    name = 'dreamm-maintenance'

    def transaction(self):
        tool=Path('/opt/dreamm/deploy/rocky/administration.py')
        if not tool.is_file() or not Path('/extra/dreamm/queue').is_dir():return
        try:
            result=subprocess.run(['/usr/bin/python3','-I','-B',str(tool),'--refresh-packages'],
                                  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120)
            if result.returncode:logging.getLogger('dnf').warning('DREAMM cached maintenance status could not be refreshed.')
        except (OSError,subprocess.TimeoutExpired):
            # Optional diagnostics must never turn a valid package transaction into failure.
            logging.getLogger('dnf').warning('DREAMM cached maintenance status could not be refreshed.')
