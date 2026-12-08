# -*- coding: utf-8 -*-
"""本地预览：python serve.py  →  http://127.0.0.1:8080

Windows 注册表会把 .css 映射成 application/x-css，浏览器会拒绝应用样式；
这里显式登记 MIME，避免本地预览时“页面没样式”。
"""
import http.server
import mimetypes
import socketserver

for ext, typ in ((".css", "text/css"), (".js", "application/javascript"),
                 (".svg", "image/svg+xml"), (".json", "application/json"),
                 (".jpg", "image/jpeg"), (".png", "image/png")):
    mimetypes.add_type(typ, ext)

PORT = 8080
Handler = http.server.SimpleHTTPRequestHandler
Handler.extensions_map.update({".css": "text/css", ".js": "application/javascript"})

with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
    print(f"预览： http://127.0.0.1:{PORT}/   （Ctrl+C 停止）")
    httpd.serve_forever()
