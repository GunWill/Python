import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from matplotlib.widgets import Button, TextBox
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve

UNITS = {'R': 'Ω', 'L': 'H', 'C': 'F', 'V':'V', 'I':'A', 'W':''} #W is for wires
SI_SUFFIX = {'p':1e-12, 'n':1e-9, 'u':1e-6, 'm':1e-3, 'k':1e3, 'M':1e6, 'G':1e9}

#Helper functions
def parse_value(text): #Parses values, 4.7k, etc, into a float
    text = text.strip()
    if text and text[-1] in SI_SUFFIX:
        return float(text[:-1]) * SI_SUFFIX[text[-1]]
    return float(text)
def eng(value, unit): #Formats in engineering units
    if not np.isfinite(value) or abs(value) < 1e-12:
        return f"0 {unit}"
    for scale, prefix in [(1e9, 'G'), (1e6, 'M'), (1e3, 'k'), (1, ''), (1e-3, 'm'), (1e-6, 'u'), (1e-9, 'n'), (1e-12, 'p')]:
        if abs(value) >= scale * 0.9995:
            return f"{value / scale:.3g} {prefix}{unit}"
    return f"{value:.3g} {unit}"

class CircuitSolver:
    def __init__(self, frequency = 0, use_sparse = False, ground = 0): #Frequency -> AC freq, sparse is for bigger matricies / large circuits, ground is ground
        self.nodes = set()
        self.components = []
        self.ground = ground
        self.frequency = frequency
        self.omega = 2 * np.pi * frequency
        self.use_sparse = use_sparse
        self.node_to_index = {}
        self.index_to_node = {}
        self.vs_index = {}
        self._counts = {t: 0 for t in UNITS}

    def add_component(self, comp_type, node1, node2, value, phase = 0, name=None): #Comp type being R, L, C, etc. Phase in degrees, given to V and I sources
        if name is None:
            self._counts[comp_type] += 1
            name = f"{comp_type}{self._counts[comp_type]}" #Automatically names R1, C2, etc
        self.nodes.update((node1, node2))
        self.components.append({'type': comp_type, 'node1': node1, 'node2': node2, 'value':value, 'phase':phase, 'name':name})

    def _admittance(self, comp):
        t, v = comp['type'], comp['value']
        if t == 'R':
            return 1/v
        if t == 'L':
            return 1 / (1j * self.omega * v) if self.omega else 1e9 #At DC, short
        if t == 'C':
            return 1j * self.omega * v #At DC, open
        raise ValueError(t)

    @staticmethod #Because phasor calls self, simply wraps around for simplicity
    def _phasor(comp):
        return comp['value'] * np.exp(1j * np.deg2rad(comp.get('phase', 0))) #Computes phase angle

    def build_system(self): #Builds modified nodal analysis from build circuit
        if self.ground not in self.nodes:
            raise ValueError(f"ground node N{self.ground} is not used by any component")
        parent = {n: n for n in self.nodes}

        def find(n):
            while parent[n] != n:
                parent[n] = parent[parent[n]]
                n = parent[n]
            return n

        for comp in self.components: #Searches through nodes, sees which is connected, same connected nodes are merged for easier computation
            if comp['type'] == 'W':
                ra, rb = find(comp['node1']), find(comp['node2'])
                if ra != rb:
                    g = find(self.ground)
                    if rb == g or (ra != g and rb < ra):    
                        ra, rb = rb, ra #keeps ra, absorbs rb
                    parent[rb] = ra
        self.alias = {n: find(n) for n in self.nodes} 

        nodes = sorted(set(self.alias.values()) - {self.ground})
        self.node_to_index = {n: i for i , n in enumerate(nodes)}
        self.index_to_node = {i:n for n, i in self.node_to_index.items()}
        vsources = [c for c in self.components if c['type'] == 'V']
        self.vs_index = {c['name']: len(nodes) + k for k, c in enumerate(vsources)}
        size = len(nodes) + len(vsources)
        if size == 0:
            raise ValueError("circuit has no non-ground nodes!")

        Y = lil_matrix((size, size), dtype=complex) if self.use_sparse \
            else np.zeros((size, size), dtype=complex)  
        #Lil_matrix -> for soarse matrix, np.zeros for dense, big v small
        rhs = np.zeros(size, dtype = complex)

        def stamp(r, c, val):
            if r is not None and c is not None: #None = ground row/col
                Y[r, c] += val

        for comp in self.components:
            i1 = self.node_to_index.get(self.alias[comp['node1']])
            i2 = self.node_to_index.get(self.alias[comp['node2']])
            t = comp['type']
            if t == 'W': #Begin filling matrix
                continue #Handled by merging of nodes earlier

            elif t in ('R', 'L', 'C'):
                y = self._admittance(comp)
                stamp(i1, i1, y); stamp(i2, i2, y)
                stamp(i1, i2, -y); stamp(i2, i1, -y)

            elif t == 'I': #Flows node1 -> node2 thru source
                ph = self._phasor(comp)
                if i1 is not None: rhs[i1] -= ph #current going away from n1
                if i2 is not None: rhs[i2] += ph #current going into n2

            elif t == 'V':
                k = self.vs_index[comp['name']]
                stamp(i1, k, 1); stamp(i2, k, -1) #Source current enters KCl
                stamp(k, i1, 1); stamp(k, i2, -1) #V1 - V2 = val
                rhs[k] = self._phasor(comp)

        return Y, rhs #Matrix built
    def solve(self):
        Y, rhs = self.build_system()
        x = spsolve(Y.tocsr(), rhs) if self.use_sparse else np.linalg.solve(Y, rhs)
        if not np.all(np.isfinite(x)):
            raise np.linalg.LinAlgError("Singular Matrix")
        return x

    def get_node_voltages(self, x):
        volts = {self.ground: 0j}
        for idx, node in self.index_to_node.items():
            volts[node] = x[idx]
        return {n: volts[self.alias[n]] for n in self.nodes} #Wired nodes share the same value

    def get_node_voltages_mag_phase(self, x):
        return {n: {'magnitude': abs(v), 'phase': np.rad2deg(np.angle(v))} 
            for n, v in self.get_node_voltages(x).items()}

    def get_branch_currents(self, x):
        volts = self.get_node_voltages(x)
        currents = {}
        for comp in self.components:
            t = comp['type']
            if t == 'W':
                continue

            if t in ('R', 'L', 'C'):
                currents[comp['name']] = (volts[comp['node1']] - volts[comp['node2']]) * self._admittance(comp)
            elif t == 'V':
                currents[comp['name']] = x[self.vs_index[comp['name']]]
            else:
                currents[comp['name']] = self._phasor(comp)
        return currents
    def get_branch_currents_mag_n_phase(self, currents):
        return {n: {'magnitude': abs(i), 'phase': np.rad2deg(np.angle(i))} for n, i in currents.items()}

#GUI
class InteractiveCircuitSolver:
    GRID = 0.5
    XLIM = (0, 10)
    YLIM = (0, 6.5)

    def __init__(self):
        self.nodes = {}
        self.components = [] #dicts -> type, nodes, value, etc.
        self.counts = {t: 0 for t in UNITS}
        self.next_node_id = 1
        self.ground = None
        self.pending = None #First terminal of part being placed
        self.mode = 'R'
        self.use_sparse = False
        self.results = None

        self.fig = plt.figure(figsize = (13, 7.5))
        self.ax = self.fig.add_axes([0.04, 0.3, 0.62, 0.64])
        self.ax_res = self.fig.add_axes([0.69, 0.30, 0.29, 0.64])
        self.fig.text(0.04, 0.965, "Pick a part, then click two grid points", fontsize = 10, color = '0.25') #pick a part, click two points to place it, solve when done
        self.status = self.fig.text(0.04, 0.02, "", fontsize = 10, color = 'r')
        self._build_controls()
        self.fig.canvas.mpl_connect('button_press_event', self._on_click)
        self._set_mode('R')

    def _build_controls(self):
        bw, gap, x0 = 0.075, 0.008, 0.04
        self.mode_buttons = {}
        modes = [('Node', 'Node'), ('W', 'Wire'), ('R', 'Resistor'), ('L', 'Inductor'), ('C', 'Capacitor'), ('V', 'Voltage'), ('I', 'Current'), ('GND', 'Ground')]
        for i, (key, label) in enumerate(modes): #Places buttons w/ labels of each pair on matplot
            ax = self.fig.add_axes([x0 + i * (bw + gap), 0.177, bw, 0.07])
            btn = Button(ax, label)
            btn.on_clicked(lambda _e, k=key: self._set_mode(k))
            self.mode_buttons[key] = btn

        self.value_box = TextBox(self.fig.add_axes([0.10, 0.08, 0.12, 0.06]), 'Value', initial = '100')
        self.phase_box = TextBox(self.fig.add_axes([0.32, 0.08, 0.10, 0.06]), 'Phase (deg)', initial = '0')
        self.freq_box = TextBox(self.fig.add_axes([0.54, 0.08, 0.10, 0.06]), 'Freq (Hz)', initial = '60')
        self.solve_btn = Button(self.fig.add_axes([0.74, 0.17, 0.11, 0.07]), 'Solve', color='#b7e4c7', hovercolor='#95d5b2')
        self._clear_btn = Button(self.fig.add_axes([0.86, 0.17, 0.11, 0.07]), 'Clear')
        self.undo_btn = Button(self.fig.add_axes([0.74, 0.08, 0.11, 0.06]), 'Undo')
        self.sparse_btn = Button(self.fig.add_axes([0.86, 0.08, 0.11, 0.06]), 'Sparse: off')
        self.solve_btn.on_clicked(self._solve)
        self._clear_btn.on_clicked(self._clear)
        self.undo_btn.on_clicked(self._undo)
        self.sparse_btn.on_clicked(self._toggle_sparse)

    def _set_mode(self, key):
        self.mode = key
        self.pending = None
        for k, btn in self.mode_buttons.items():
            color1 = '#a5d8ff' if k == key else '0.85'
            btn.color = color1
            btn.ax.set_facecolor(color1)
        if key == 'Node':
            self._status("Click the grid to place nodes")
        elif key == 'GND':
            self._status("Click a node to make it the ground reference")
        elif key == 'W':
            self._status("Click a node to place wire")
        else:
            self._status(f"Placing {key} (value in {UNITS[key]}): click its first terminal, then its second")
        self._redraw()

    def _status(self, msg): #Updates message in window
        self.status.set_text(msg)
        self.fig.canvas.draw_idle()

    def _toggle_sparse(self, _event):
        self.use_sparse = not self.use_sparse
        self.sparse_btn.label.set_text(f"Sparse: {'on' if self.use_sparse else 'off'}")
        self.fig.canvas.draw_idle()

    def _snap(self, x, y):
        g = self.GRID
        sx = min(max(round(x/g) * g, 0.5), 9.5)
        sy = min(max(round(y/g) * g, 1.0), 5.5)
        return (sx, sy)

    def _node_at(self, pt): #Is there already a node at this point?
        for nid, p in self.nodes.items():
            if abs(p[0] - pt[0]) < 1e-9 and abs(p[1] - pt[1]) < 1e-9:
                return nid #nid = node id
        return None

    def _add_node(self, pt): #Adds nodes to the grid
        nid = self.next_node_id
        self.next_node_id += 1
        self.nodes[nid] = pt
        if self.ground is None:
            self.ground = nid
        return nid

    def _changes(self):
        self.results = None
        self._redraw() #Allows for edits to be made, makes other changes stale

    def _on_click(self, event):
        if event.inaxes is not self.ax or event.button != 1 or event.xdata is None:
            return
        tb = getattr(self.fig.canvas, 'toolbar', None)
        if tb is not None and str(getattr(tb, 'mode', '')):
            return #If pan/zoom tool is active, ignore the click
        pt = self._snap(event.xdata, event.ydata)
        nid = self._node_at(pt)

        if self.mode == 'Node':
            if nid is None:
                self._add_node(pt)
                self._changes()
        elif self.mode == 'GND':
            if nid is None:
                self._status("Click on an existing node to ground it")
            else:
                self.ground = nid
                self._status(f"N{nid} is now ground")
                self._changes()
        else:
            if nid is None:
                nid = self._add_node(pt)
                self.results = None #A new node makes previous results stale
            if self.pending is None:
                self.pending = nid
                self._status(f"First terminal: N{nid}, click second terminal")
                self._redraw()
            elif nid == self.pending:
                self._status("Pick a different node for second terminal")
            else:
                if self._add_component(self.pending, nid):
                    self.pending = None
                    self._changes()

    def _add_component(self, n1, n2):
        t = self.mode
        value, phase = 0.0, 0.0
        if t != 'W':
            try:
                value = parse_value(self.value_box.text)
                phase = float(self.phase_box.text) if t in ('V', 'I') else 0.0
            except ValueError:
                self._status("Invalid value or phase: fix the text boxes and click node again")
                return False
        if t in ('R', 'L', 'C') and value <= 0:
            self._status(f"{t} must be positive")
            return False
        self.counts[t] +=1
        self.components.append({'type': t, 'nodes':(n1, n2), 'value': value, 'phase':phase, 'name':f"{t}{self.counts[t]}"})
        self._status(f"Added {self.components[-1]['name']} between N{n1} and N{n2}")
        return True

    def _undo(self, _event):
        if self.components:
            c = self.components.pop()
            self.counts[c['type']] -=1
            self._status(f"Removed {c['name']}")
        elif self.nodes:
            nid = max(self.nodes)
            del self.nodes[nid]
            self.next_node_id = nid
            if self.ground == nid:
                self.ground = min(self.nodes) if self.nodes else None
            self._status(f"Removed N{nid}")
        self.pending = None
        self._changes()

    def _clear(self, _event):
        self.nodes, self.components = {}, []
        self.counts = {t: 0 for t in UNITS}
        self.next_node_id, self.ground, self.pending = 1, None, None
        self._status("cleared")
        self._changes()

    def _solve(self, _event):
        if not self.components:
            self._status("Add at least one component first")
            return
        try:
            freq = parse_value(self.freq_box.text)
        except ValueError:
            self._status("Invalid frequency")
            return
        solver = CircuitSolver(frequency = freq, use_sparse=self.use_sparse, ground=self.ground)
        for c in self.components:
            solver.add_component(c['type'], c['nodes'][0], c['nodes'][1], c['value'], c['phase'], name=c['name'])

        try:
            x = solver.solve()
        except (np.linalg.LinAlgError, ValueError) as err:
            self.results = None
            self._redraw()
            self._status(f"Counld not solve / ({err}), each source must connect to ground, no sources should be shorted")
            return
        self.results={'freq':freq, 'volt':solver.get_node_voltages_mag_phase(x), 'curr':solver.get_branch_currents_mag_n_phase(solver.get_branch_currents(x))}
        self._status("Solved")
        self._redraw()

    def _redraw(self):
        ax = self.ax
        ax.clear()
        ax.set_xlim(*self.XLIM)
        ax.set_ylim(*self.YLIM)
        ax.set_aspect('equal', adjustable = 'box')
        ax.set_xticks([])
        ax.set_yticks([])
        gx, gy = np.meshgrid(np.arange(0.5, 9.51, self.GRID), np.arange(1.0, 5.51, self.GRID))
        ax.plot(gx.ravel(), gy.ravel(), '.', color='0.8', ms=2, zorder = 0)

        #Ensure parallel parts between two nodes are drawn side by side
        groups = {}
        for i, c in enumerate(self.components):
            groups.setdefault(frozenset(c['nodes']), []).append(i)
        offsets = {}
        for idxs in groups.values():
            for k, i in enumerate(idxs):
                offsets[i] = (k - (len(idxs)-1) / 2) * 1.2

        for i, comp in enumerate(self.components):
            self._draw_component(comp, offsets[i])
        self._draw_nodes()
        self._draw_results_panel()
        self.fig.canvas.draw_idle()

    def _draw_component(self, comp, offset): #Utilized AI to help format the plot/draw components
        ax = self.ax #Draws one part on diagram, handles case where several parts connect on same node
        p1 = np.array(self.nodes[comp['nodes'][0]], float)
        p2 = np.array(self.nodes[comp['nodes'][1]], float)
        a, b = sorted(comp['nodes']) #Stable side for parallel offset
        dd = np.array(self.nodes[b], float) - np.array(self.nodes[a], float)
        vn = np.array([-dd[1], dd[0]]) / np.hypot(*dd)
        q1, q2 = p1 + offset * vn, p2 + offset * vn
        if offset:
            ax.plot(*zip(p1, q1), 'k-', lw = 1.6, zorder = 1)
            ax.plot(*zip(p2, q2), 'k-', lw=1.6, zorder=1)
        self._draw_symbol(comp['type'], q1, q2)
        if comp['type'] == 'W':
            return #Wire has no label or current

        #labels -> name/val on one side, current on other
        #If you're reading this, hello, I am very tired
        d = q2 - q1
        u = d / np.hypot(*d)
        s = np.array([-u[1], u[0]])
        if s[1] < -1e-9 or (abs(s[1]) <= 1e-9 and s[0] < 0):
            s = -s
        c = (q1 + q2) / 2
        t, unit = comp['type'], UNITS[comp['type']]
        text = f"{comp['name']}\n{eng(comp['value'], unit)}"
        if t in ('V', 'I') and self.results and self.results['freq'] > 0 and comp['phase']:
            text += f"∠{comp['phase']:g}°"
        box = dict(boxstyle='round, pad = 0.2', fc = 'white', ec='none', alpha=0.9)
        ax.text(*(c + 0.6 * s), text, ha = 'center', va='center', fontsize = 8.5, bbox = box, zorder = 6)

        if self.results:
            cur = self.results['curr'][comp['name']]
            text = eng(cur['magnitude'], 'A')
            if self.results['freq'] > 0:
                text += f"\n∠{cur['phase']:.1f}°"
            ax.text(*(c - 0.6 * s), text, ha='center', va='center', fontsize=8.5, color='#c92a2a', bbox=box, zorder=6)

    def _draw_symbol(self, kind, q1, q2): #Drawing the symbols used for the grid
        ax = self.ax
        if kind == 'W':
            ax.plot(*zip(q1, q2), 'k-', lw=2.2, zorder=1)
            return
        d = q2 - q1
        L = np.hypot(*d)
        u = d/L
        v = np.array([-u[1], u[0]])
        c = (q1 + q2) / 2
        half = {'R': min(0.6, 0.35 * L), 'L': min(0.6, 0.35 * L), 'C': 0.1, 'V': min(0.3, 0.3 * L), 'I': min(0.3, 0.3 * L)}[kind]

        def pts(uu, vv):
            return c + np.outer(uu, u) + np.outer(vv, v) 
        ax.plot(*zip(q1, c-half * u), 'k-', lw=1.6, zorder = 1)
        ax.plot(*zip(c + half * u, q2), 'k-', lw=1.6, zorder=1)

        if kind == 'R':
            uu = np.linspace(-half, half, 9)
            vv = np.array([0, 1, -1, 1, -1, 1, -1, 1, 0]) * 0.18
            p = pts(uu, vv)
            ax.plot(p[:, 0], p[:, 1], 'k-', lw = 1.8, zorder = 2)
        elif kind == 'L':
            n, t = 4, np.linspace(0, np.pi, 16)
            uu = np.concatenate([-half + (k + (1 - np.cos(t)) / 2) * (2* half / n) for k in range(n)])
            vv = np.tile(0.18 * np.sin(t), n)
            p = pts(uu, vv)
            ax.plot(p[:, 0], p[:, 1], 'k-', lw=1.8, zorder = 2)
        elif kind == 'C':
            for sgn in (-1, 1):
                ax.plot(*zip(c + sgn * half * u - 0.3 * v, c + sgn * half * u + 0.3 * v), 'k-', lw=2.6, zorder = 2)

        else: #V or I: circle
            ax.add_patch(Circle(c, half, fc='white', ec='k', lw=1.8, zorder=2))
            if kind == 'V':
                ax.text(*(c - 0.5 * half * u), '+', ha='center', va='center', fontsize=10, zorder=3)
                ax.text(*(c + 0.5 * half * u), '–', ha='center', va='center', fontsize=10, zorder=3)
            else:
                ax.annotate('', xy=c + 0.6 * half * u, xytext=c - 0.6 * half * u, arrowprops=dict(arrowstyle='-|>', color='k', lw=1.5), zorder=3)

    def _draw_nodes(self): #Draws nodes on grid
        ax = self.ax
        for nid, (x, y) in self.nodes.items():
            ax.add_patch(Circle((x, y), 0.11, fc='#1c7ed6', ec='k', zorder=4))
            if nid == self.pending:
                ax.add_patch(Circle((x, y), 0.24, fc='none', ec='#f59f00', lw=2.5, zorder=4))
            if nid == self.ground:
                ax.plot([x, x], [y - 0.11, y - 0.3], 'k-', lw=1.6, zorder=3)
                for k, w in enumerate((0.3, 0.2, 0.1)):
                    ax.plot([x - w, x + w], [y - 0.3 - 0.08 * k] * 2, 'k-', lw=1.6, zorder=3)
            label = f"N{nid}"
            if self.results:
                vv = self.results['volt'][nid]
                label += f"\n{eng(vv['magnitude'], 'V')}"
            ax.annotate(label, (x, y), xytext=(9, 9), textcoords='offset points',
                        fontsize=8.5, color='#1864ab', zorder=5,
                        bbox=dict(boxstyle='round,pad=0.15', fc='white', ec='none', alpha=0.85))

    def _draw_results_panel(self): #Draws results panel -> more in depth on the calculation
        ax = self.ax_res
        ax.clear()
        ax.axis('off')
        if not self.results:
            ax.text(0, 1, "Results appear here after Solve.\n\n"
                          "Currents are positive from the\nfirst clicked node to the second.",
                    va='top', fontsize=10, color='0.4')
            return
        r = self.results
        ac = r['freq'] > 0
        lines = [f"Frequency: {r['freq']:g} Hz" if ac else "DC analysis", "",
                 f"Node voltages (ground = N{self.ground})"]
        for n in sorted(r['volt']):
            d = r['volt'][n]
            row = f"  N{n:<3d}{eng(d['magnitude'], 'V'):>10s}"
            if ac:
                row += f"  ∠{d['phase']:7.2f}°"
            lines.append(row)
        lines += ["", "Branch currents (node1 → node2)"]
        for c in self.components:
            if c['type'] == 'W':
                continue
            d = r['curr'][c['name']]
            row = f"  {c['name']:<4s}{eng(d['magnitude'], 'A'):>10s}"
            if ac:
                row += f"  ∠{d['phase']:7.2f}°"
            lines.append(row)
        ax.text(0, 1, "\n".join(lines), va='top', ha='left', family='monospace', fontsize=9.5)

if __name__ == "__main__": #RUNIT, thank you for your attention on this matter, this took way too long
    app = InteractiveCircuitSolver()
    plt.show()