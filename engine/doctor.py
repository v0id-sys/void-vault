"""Local network status. Remote issue creation and reporting are disabled."""

def dns(name="github.com"):
    """Whether names are found now (issue 60): a-Shell's own lookup, in 5 s."""
    import socket
    import threading
    got = []

    def look():
        try:
            got.append("works (%s: %d addresses)" % (name, len({a[4][0] for a in socket.getaddrinfo(name, 443)})))
        except OSError as e:
            got.append("FAILS (%s: %s)" % (name, e))
    t = threading.Thread(target=look, daemon=True, name="dns")
    t.start()
    t.join(5)
    return got[0] if got else "no answer in 5 s (%s)" % name


def report(app, checks):
    return "Activity logging and diagnostic reports are disabled."
