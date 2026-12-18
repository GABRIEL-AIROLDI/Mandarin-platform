"""Controles de rede das suítes de navegador locais."""
import os
from urllib.parse import urlsplit


def preview_origin():
    origin = os.getenv("PREVIEW_TEST_ORIGIN", "http://127.0.0.1:4174").rstrip("/")
    url = urlsplit(origin)
    if (url.hostname not in ("localhost", "127.0.0.1") or url.scheme != "http"
            or url.username is not None or url.query or url.fragment or url.path):
        raise ValueError("Use somente a origem HTTP de uma prévia local.")
    return origin


def hold_next(page, pattern):
    """Permite liberar uma resposta real após outra ação, sem esperas fixas."""
    page.evaluate("window.pendingResponse = false")
    pending = []

    def hold(route):
        pending.append((route, route.fetch()))
        page.evaluate("window.pendingResponse = true")

    page.route(pattern, hold, times=1)

    def release(**overrides):
        route, response = pending.pop()
        with page.expect_request_finished(lambda req: req == route.request):
            if overrides:
                route.fulfill(**overrides)
            else:
                route.fulfill(response=response)
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")

    return release
