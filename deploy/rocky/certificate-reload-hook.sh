#!/bin/sh
/usr/sbin/httpd -t && /usr/bin/systemctl reload httpd
