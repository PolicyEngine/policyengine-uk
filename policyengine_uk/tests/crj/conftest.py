def pytest_terminal_summary(terminalreporter):
    out = []
    for kind in ("passed", "failed"):
        for r in terminalreporter.stats.get(kind, []):
            if getattr(r, "when", "") == "call":
                out += [f"{v}" for k, v in r.user_properties if k == "crj"]
    for line in sorted(out):
        terminalreporter.write_line("@ " + line)
