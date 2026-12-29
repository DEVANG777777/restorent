import ctypes
import os
import socket
import sys
import threading
import time
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


class DesktopApi:
    """JavaScript-accessible API for native desktop window controls."""

    def __init__(self):
        self._window = None
        self._is_fullscreen = False

    def toggle_fullscreen(self):
        if self._window:
            self._window.toggle_fullscreen()
            self._is_fullscreen = not self._is_fullscreen
        return self._is_fullscreen

    def exit_fullscreen(self):
        if self._window and self._is_fullscreen:
            self._window.toggle_fullscreen()
            self._is_fullscreen = False
        return self._is_fullscreen


def find_free_port(preferred=5000):
    """Use preferred port if free, otherwise ask OS for an available port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('127.0.0.1', preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def wait_for_server(url, timeout=8.0):
    """Wait briefly until the local Flask server accepts connections."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1):
                return True
        except Exception:
            time.sleep(0.08)
    return False


def main():
    try:
        import webview
        from werkzeug.serving import make_server
        from app import create_app

        flask_app = create_app()
        port = find_free_port(5000)
        server = make_server('127.0.0.1', port, flask_app, threaded=True)

        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()

        base_url = f'http://127.0.0.1:{port}'
        wait_for_server(f'{base_url}/login')

        api = DesktopApi()
        icon_path = os.path.join(BASE_DIR, 'static', 'app_icon.ico')
        window = webview.create_window(
            title='Smart Restaurant - Digital POS & Management',
            url=base_url,
            js_api=api,
            width=1280,
            height=820,
            min_size=(900, 620),
            maximized=True,
            text_select=True,
            zoomable=True,
            background_color='#f7f7f8',
        )
        api._window = window

        def on_closed():
            try:
                server.shutdown()
            except Exception:
                pass

        window.events.closed += on_closed
        webview.start(icon=icon_path if os.path.exists(icon_path) else None)
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(
            0,
            f'Unable to launch Smart Restaurant Desktop App:\n\n{exc}',
            'Smart Restaurant - Error',
            0x10,
        )


if __name__ == '__main__':
    main()
