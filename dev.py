# Copyright (c) 2026 CodeFalcon
# SPDX-License-Identifier: MIT
"""Loopback-only development server with static assets."""
from wsgiref.simple_server import make_server

from django.urls import re_path
from django.views.static import serve

from app import ROOT, application, urlpatterns

if __name__ == '__main__':
    urlpatterns.append(re_path(r'^(?P<path>assets/.*)$', serve,
                                {'document_root': ROOT / 'static'}))
    with make_server('127.0.0.1', 8000, application) as server:
        print('CodeFalcon: http://127.0.0.1:8000/')
        server.serve_forever()
