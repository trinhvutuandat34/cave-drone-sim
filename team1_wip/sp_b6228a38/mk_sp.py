"""Add SHORTCUT to 264ebef8's team1.py: python mk_sp.py <team1.py> <default>  (prints the new sha256_lf prefix)."""
import hashlib, sys
p, default = sys.argv[1], sys.argv[2]
s = open(p, newline='').read()
nl = '\r\n' if '\r\n' in s else '\n'
def rep(old, new):
    global s
    old, new = old.replace('\n', nl), new.replace('\n', nl)
    assert s.count(old) == 1, old
    s = s.replace(old, new)
rep("""MAP_BRAKE = 2.0 """, f"""SHORTCUT = {default}                           # trial: explore routes string-pulled into straight runs, never nearer rock than the grid route
MAP_BRAKE = 2.0 """)
rep("""        def route(end):
            cells = mcp.traceback(tuple(end))
            pts = [self.world(np.array(c) + lo) for c in cells]
""", """        def route(end):
            cells = mcp.traceback(tuple(end))
            if SHORTCUT:
                cells = self.shortcut(np.array(cells), cost, rock_clear)
            pts = [self.world(np.array(c) + lo) for c in cells]
""")
rep("""    def trace(self, mcp, end, lo):
""", """    @staticmethod
    def shortcut(cells, cost, rock_clear, reach=24):
        \"\"\"String-pull a grid route (cell indices) into straight runs, keeping its vertex count. In open tunnels many
        grid routes cost the same, and each 1.5 s replan picked another: where the route stepped between 0.5 m layers
        moved from replan to replan, so the 4 m aim point flipped up and down and the climb command changed sign 47-64
        times a minute outbound (rc_* telemetry, about half of them outside the shaft). A straight run from vertex i to
        j (at most reach cells, 12 m, on) replaces the route between them when every cell under it (0.125 m steps) is passable,
        costs no more than the dearest cell of the route it replaces, and keeps as far from rock as that route did
        (up to the planner's 1.5 m), so no corner is cut nearer rock or under a lower roof than the planner chose.\"\"\"
        n = len(cells)
        if n < 3:
            return cells
        cc, rc = cost[tuple(cells.T)], rock_clear[tuple(cells.T)]
        out, i = [cells[0].astype(float)], 0
        while i < n - 1:
            j = min(n - 1, i + reach)
            while j > i + 1:
                a, b = cells[i].astype(float), cells[j].astype(float)
                m = int(np.ceil(np.linalg.norm(b - a) / 0.25)) + 1
                q = tuple(np.rint(a + np.linspace(0.0, 1.0, m)[:, None] * (b - a)).astype(int).T)
                c = cost[q]
                if np.isfinite(c).all() and c.max() <= cc[i:j + 1].max() + 1e-6 \\
                        and rock_clear[q].min() >= min(1.5, rc[i:j + 1].min()) - 0.05:
                    break
                j -= 1
            out += list(cells[i] + np.linspace(0.0, 1.0, j - i + 1)[1:, None] * (cells[j] - cells[i]).astype(float))
            i = j
        return np.array(out)

    def trace(self, mcp, end, lo):
""")
open(p, 'w', newline='').write(s)
print(hashlib.sha256(s.replace('\r\n', '\n').encode()).hexdigest()[:8])
