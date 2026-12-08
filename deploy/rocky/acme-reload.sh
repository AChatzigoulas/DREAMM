#!/bin/sh
# Certbot runs this only after a successfully renewed certificate is installed.
set -eu
/usr/sbin/restorecon -RF /etc/letsencrypt
/usr/sbin/httpd -t
/usr/bin/systemctl reload httpd.service
