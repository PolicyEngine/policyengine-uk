def pytest_terminal_summary(terminalreporter):
    out, h = [], {}
    for kind in ("passed", "failed"):
        for r in terminalreporter.stats.get(kind, []):
            if getattr(r, "when", "") == "call":
                for k, v in r.user_properties:
                    if k != "crj": continue
                    if v.startswith("H "):
                        _, case, year, d = v.split(); h.setdefault(year, []).append(f"{case}:{d[:7]}")
                    else: out.append(v)
    for y, d in sorted(h.items()): terminalreporter.write_line(f"@ H {y} " + " ".join(sorted(d)))
    for line in sorted(out): terminalreporter.write_line("@ " + line)
