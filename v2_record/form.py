"""The form: the prefilled link of the secret (design 6, P-04) and the one POST of a row to formResponse (N-04).

The link is read into a FormConfig that holds the form id and the map entry number -> key; neither is ever shown (the repr is
fixed, an error carries a fixed code and field only). The POST goes through a dedicated opener whose redirect handler never
follows a 3xx: only an HTTP 200 of the requested URL itself is a success. No exception text, URL or response body leaves this
module: a failed post is one fixed word (redirect, http_<status>, timeout, url_error, other)."""
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

from .rows import KEYS, RecordError

CONFIG_INVALID = "record_config_invalid"
HOST = "docs.google.com"
POST_TIMEOUT = 15
MAX_BODY = 1024 * 1024
USER_AGENT = "Mozilla/5.0 (compatible; soxl-alert-v2-record)"
POST_WORDS = ("redirect", "timeout", "url_error", "other")      # and http_<3 digits> (a status that is not 200)
_PATH = re.compile(r"/forms/d/e/([A-Za-z0-9_-]{10,200})/viewform")
_ENTRY = re.compile(r"entry\.([0-9]{1,20})")


class FormConfig(object):
    """The form id and [(entry name, key)] in the order of KEYS. Never shown: the repr is fixed."""

    __slots__ = ("_form_id", "_entries")

    def __init__(self, form_id, entries):
        self._form_id, self._entries = form_id, tuple(entries)

    def __repr__(self):
        return "FormConfig()"

    @property
    def url(self):
        return "https://%s/forms/d/e/%s/formResponse" % (HOST, self._form_id)

    def body(self, values):
        """The application/x-www-form-urlencoded bytes of one row (every key, an empty text for a missing value)."""
        return urllib.parse.urlencode([(name, values[key]) for name, key in self._entries]).encode("ascii")


def _invalid(field):
    return RecordError(CONFIG_INVALID, field)


def parse_prefill(text):
    """A FormConfig from the prefilled link (design 6, P-04): only https://docs.google.com/forms/d/e/<id>/viewform?..., whose
    entry.<digits> parameters name each of the 17 keys exactly once. Other parameters (usp=pp_url, ...) are ignored. A missing
    or empty value, another host, http, a port or user, the edit URL, a short link, a missing / repeated / unknown key or a
    repeated entry is RecordError(record_config_invalid) with a fixed field."""
    if type(text) is not str or not text.strip():
        raise _invalid("missing")
    text = text.strip()
    if not text.isascii() or not text.isprintable() or any(c.isspace() for c in text):
        raise _invalid("characters")
    try:
        parts = urllib.parse.urlsplit(text)
        port = parts.port
    except ValueError:
        raise _invalid("url") from None
    if parts.scheme != "https":
        raise _invalid("scheme")
    if parts.netloc != HOST or port is not None or parts.username is not None or parts.hostname != HOST:
        raise _invalid("host")
    found = _PATH.fullmatch(parts.path)
    if found is None:
        raise _invalid("path")
    try:
        pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True, strict_parsing=bool(parts.query))
    except ValueError:
        raise _invalid("query") from None
    by_key, names = {}, set()
    for name, value in pairs:
        if not name.startswith("entry."):
            continue                                        # usp=pp_url and the like
        if _ENTRY.fullmatch(name) is None:
            raise _invalid("entry")
        if name in names:
            raise _invalid("entry_repeated")
        names.add(name)
        if value not in KEYS:
            raise _invalid("key_unknown")
        if value in by_key:
            raise _invalid("key_repeated")
        by_key[value] = name
    if set(by_key) != set(KEYS):
        raise _invalid("key_missing")
    return FormConfig(found.group(1), [(by_key[k], k) for k in KEYS])


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follows a redirect: the 3xx is raised as the HTTPError it is (a login page reached by a 302 is not a success)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def make_opener(proxies=None):
    """The opener of the record: the default handlers with NoRedirect in place of the redirect handler. proxies=None keeps the
    proxies of the environment (the production default); a dict (for the loopback test: {}) sets them explicitly (RP-03)."""
    handlers = [NoRedirect()]
    if proxies is not None:
        handlers.insert(0, urllib.request.ProxyHandler(proxies))
    return urllib.request.build_opener(*handlers)


def _status_word(status):
    return "http_%03d" % status if type(status) is int and 100 <= status <= 599 else "other"


def word_of(error):
    """The fixed word of an exception of a post (the exception itself is never shown)."""
    if isinstance(error, urllib.error.HTTPError):
        return "redirect" if 300 <= error.code <= 399 else _status_word(error.code)
    if isinstance(error, TimeoutError):                    # socket.timeout is the same class from Python 3.10
        return "timeout"
    if isinstance(error, urllib.error.URLError):
        return "timeout" if isinstance(error.reason, TimeoutError) else "url_error"
    if isinstance(error, (ConnectionError, socket.gaierror)):
        return "url_error"
    return "other"


def post(open_fn, url, body, timeout=POST_TIMEOUT):
    """POST one row. open_fn(request, timeout=...) is the opener's open (or a test double). Returns None for an HTTP 200 of
    the requested URL itself, otherwise one fixed word. The response body is read (at most MAX_BODY) and dropped."""
    request = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded",
                                              "User-Agent": USER_AGENT})
    word = None
    try:
        with open_fn(request, timeout=timeout) as response:
            status = getattr(response, "status", None)
            where = response.geturl() if callable(getattr(response, "geturl", None)) else url
            if status != 200:
                word = "redirect" if type(status) is int and 300 <= status <= 399 else _status_word(status)
            elif where != url:
                word = "redirect"
            else:
                response.read(MAX_BODY)
    except Exception as error:                              # the type decides the word; the text is dropped
        word = word_of(error)
        if isinstance(error, urllib.error.HTTPError):
            error.close()
    return word
