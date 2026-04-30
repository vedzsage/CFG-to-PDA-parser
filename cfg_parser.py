"""
CFG <-> PDA Parser Visualizer
Deterministic LL(1)-style stack-based parser with step-by-step visualization.
Includes live PDA state diagram, Z° stack bottom marker, and custom grammar input.
"""

import tkinter as tk
from tkinter import ttk, messagebox

# ─────────────────────────────────────────────
#  COLORS
# ─────────────────────────────────────────────
BG        = "#0d1117"
PANEL     = "#161b22"
BORDER    = "#30363d"
ACCENT    = "#58a6ff"
ACCENT2   = "#3fb950"
WARN      = "#f0883e"
ERR       = "#ff7b72"
TEXT      = "#e6edf3"
TEXT_DIM  = "#8b949e"
STACK_CLR = "#1f6feb"
TERM_CLR  = "#3fb950"
NONTERM   = "#d2a8ff"
HL        = "#1e3a5f"
STATE_DEF = "#21262d"
STATE_ACT = "#1f6feb"
STATE_ACC = "#196127"
STATE_REJ = "#6e1a1a"

FONT_MONO    = ("Courier New", 11)
FONT_MONO_SM = ("Courier New", 9)
FONT_UI      = ("Segoe UI", 10)
FONT_TITLE   = ("Courier New", 16, "bold")

# ─────────────────────────────────────────────
#  BUILT-IN GRAMMARS
# ─────────────────────────────────────────────
EPS         = "e"
EPS_DISPLAY = "\u03b5"

PRESETS = {
    "Arithmetic CFG": {
        "start": "E",
        "rules": {
            "E":  [["T", "E'"]],
            "E'": [["+", "T", "E'"], [EPS]],
            "T":  [["F", "T'"]],
            "T'": [["*", "F", "T'"], [EPS]],
            "F":  [["(", "E", ")"], ["id"]],
        },
        "first": {
            "E":  {"(", "id"},
            "E'": {"+", EPS},
            "T":  {"(", "id"},
            "T'": {"*", EPS},
            "F":  {"(", "id"},
        },
        "follow": {
            "E":  {"$", ")"},
            "E'": {"$", ")"},
            "T":  {"+", "$", ")"},
            "T'": {"+", "$", ")"},
            "F":  {"*", "+", "$", ")"},
        },
        "sample": "id + id * id",
    },
    "Equal a's and b's": {
        "start": "S",
        "rules": {
            "S": [["a", "S", "b"], [EPS]],
        },
        "first":  {"S": {"a", EPS}},
        "follow": {"S": {"$", "b"}},
        "sample": "a a a b b b",
    },
    "Statement CFG": {
        "start": "P",
        "rules": {
            "P":  [["S", "P'"]],
            "P'": [[";", "S", "P'"], [EPS]],
            "S":  [["id", "=", "E"]],
            "E":  [["T", "E'"]],
            "E'": [["+", "T", "E'"], [EPS]],
            "T":  [["id"], ["num"]],
        },
        "first": {
            "P":  {"id"},
            "P'": {";", EPS},
            "S":  {"id"},
            "E":  {"id", "num"},
            "E'": {"+", EPS},
            "T":  {"id", "num"},
        },
        "follow": {
            "P":  {"$"},
            "P'": {"$"},
            "S":  {";", "$"},
            "E":  {";", "$"},
            "E'": {";", "$"},
            "T":  {"+", ";", "$"},
        },
        "sample": "id = id ; id = num + id",
    },
}

# PDA states
Q_START  = "q_start"
Q_LOOP   = "q_loop"
Q_ACCEPT = "q_accept"
Q_REJECT = "q_reject"


# ─────────────────────────────────────────────
#  CUSTOM GRAMMAR BUILDER
#  Parses lines like:  S -> a S b | e
#  Computes FIRST and FOLLOW automatically.
# ─────────────────────────────────────────────
class GrammarBuilder:
    def __init__(self, text: str):
        self.rules  = {}
        self.start  = None
        self.first  = {}
        self.follow = {}
        self._parse_text(text)
        self._compute_first()
        self._compute_follow()

    # All spellings that mean epsilon
    _EPS_TOKENS = frozenset({"e", "eps", "epsilon", "\\e", "\u03b5", EPS})

    def _parse_text(self, text: str):
        for line in text.strip().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            # ── 1. Isolate LHS and RHS ─────────────────────────────────
            if "->" in line:
                lhs, rhs = line.split("->", 1)
            elif "=>" in line:
                lhs, rhs = line.split("=>", 1)
            else:
                raise ValueError(f"No arrow found in: '{line}'")
            lhs = lhs.strip()
            if not lhs:
                raise ValueError("Empty left-hand side.")
            if self.start is None:
                self.start = lhs

            # ── 2. Split RHS by '|' FIRST, then tokenise each part ─────
            #    Critical order: '|' must be the alternative separator,
            #    never a symbol token.  Split on | before calling split().
            prods = []
            for alt in rhs.split("|"):          # alternatives first
                syms = alt.strip().split()      # then whitespace tokens
                if not syms:                    # bare or trailing '|'
                    syms = [EPS]
                syms = [EPS if s in self._EPS_TOKENS else s for s in syms]
                prods.append(syms)

            # ── 3. Accumulate — never overwrite ────────────────────────
            #    Same NT on multiple lines merges into one production list.
            if lhs in self.rules:
                self.rules[lhs].extend(prods)
            else:
                self.rules[lhs] = prods

    def _first_of_seq(self, symbols):
        result = set()
        for sym in symbols:
            if sym == EPS:
                result.add(EPS); break
            if sym in self.rules:
                fi = self.first.get(sym, set())
                result |= (fi - {EPS})
                if EPS not in fi:
                    break
            else:
                result.add(sym); break
        else:
            result.add(EPS)
        return result

    def _compute_first(self):
        self.first = {A: set() for A in self.rules}
        changed = True
        while changed:
            changed = False
            for A, prods in self.rules.items():
                for prod in prods:
                    before = len(self.first[A])
                    self.first[A] |= self._first_of_seq(prod)
                    if len(self.first[A]) != before:
                        changed = True

    def _compute_follow(self):
        self.follow = {A: set() for A in self.rules}
        self.follow[self.start].add("$")
        changed = True
        while changed:
            changed = False
            for A, prods in self.rules.items():
                for prod in prods:
                    for i, sym in enumerate(prod):
                        if sym not in self.rules:
                            continue
                        trailer = (self._first_of_seq(prod[i+1:])
                                   if i + 1 < len(prod) else {EPS})
                        before = len(self.follow[sym])
                        self.follow[sym] |= (trailer - {EPS})
                        if EPS in trailer:
                            self.follow[sym] |= self.follow[A]
                        if len(self.follow[sym]) != before:
                            changed = True

    def to_grammar_dict(self):
        return {
            "start":  self.start,
            "rules":  self.rules,
            "first":  self.first,
            "follow": self.follow,
            "sample": "",
        }


# ─────────────────────────────────────────────
#  LL(1) PARSER ENGINE
# ─────────────────────────────────────────────
class LLParser:
    def __init__(self, grammar: dict):
        self.start  = grammar["start"]
        self.rules  = grammar["rules"]
        self.first  = grammar["first"]
        self.follow = grammar["follow"]
        self.table  = {}
        self._build_table()

    def _first_of_seq(self, symbols):
        result = set()
        for sym in symbols:
            if sym == EPS:
                result.add(EPS); break
            if sym in self.rules:
                fi = self.first.get(sym, set())
                result |= (fi - {EPS})
                if EPS not in fi:
                    break
            else:
                result.add(sym); break
        else:
            result.add(EPS)
        return result

    def _build_table(self):
        for A, prods in self.rules.items():
            self.table[A] = {}
            for prod in prods:
                fp = self._first_of_seq(prod)
                for t in fp:
                    if t != EPS:
                        self.table[A][t] = prod
                if EPS in fp:
                    for t in self.follow.get(A, set()):
                        self.table[A][t] = prod

    def _disp(self, sym):
        return EPS_DISPLAY if sym == EPS else sym

    def _prod_disp(self, prod):
        return " ".join(self._disp(s) for s in prod)

    def parse(self, tokens: list) -> list:
        tokens = tokens + ["$"]
        stack  = ["$", self.start]
        ip     = 0
        steps  = []

        steps.append({
            "stack":      list(reversed(stack)),
            "remaining":  tokens[ip:],
            "action":     f"Push '{self.start}' and Z\u00b0 onto stack",
            "status":     "init",
            "pda_state":  Q_START,
            "transition": f"(\u03b5, Z\u00b0/{self.start} Z\u00b0)",
        })

        while True:
            top = stack[-1]
            cur = tokens[ip] if ip < len(tokens) else "$"

            if top == "$" and cur == "$":
                steps.append({
                    "stack":      list(reversed(stack)),
                    "remaining":  tokens[ip:],
                    "action":     "\u2713 Stack and input exhausted \u2014 ACCEPTED",
                    "status":     "accept",
                    "pda_state":  Q_ACCEPT,
                    "transition": "($, Z\u00b0/Z\u00b0)",
                })
                break

            elif top == "$":
                steps.append({
                    "stack":      list(reversed(stack)),
                    "remaining":  tokens[ip:],
                    "action":     f"\u2717 Stack empty, '{cur}' remains \u2014 REJECTED",
                    "status":     "reject",
                    "pda_state":  Q_REJECT,
                    "transition": f"({cur}, \u03b5/\u03b5)",
                })
                break

            elif top not in self.rules:
                if top == cur:
                    stack.pop(); ip += 1
                    steps.append({
                        "stack":      list(reversed(stack)),
                        "remaining":  tokens[ip:],
                        "action":     f"Match terminal '{top}' \u2014 consume",
                        "status":     "match",
                        "pda_state":  Q_LOOP,
                        "transition": f"({top}, {top}/\u03b5)",
                    })
                else:
                    steps.append({
                        "stack":      list(reversed(stack)),
                        "remaining":  tokens[ip:],
                        "action":     f"\u2717 Top '{top}' \u2260 input '{cur}' \u2014 REJECTED",
                        "status":     "reject",
                        "pda_state":  Q_REJECT,
                        "transition": f"({cur}, {top}/\u03b5)",
                    })
                    break

            else:
                prod = self.table.get(top, {}).get(cur)
                if prod is None:
                    # Start symbol stranded with $ and nothing else pending:
                    # stack is exactly ["$", start] — safely pop and accept.
                    if (top == self.start and cur == "$"
                            and stack == ["$", self.start]):
                        stack.pop()
                        steps.append({
                            "stack":      list(reversed(stack)),
                            "remaining":  tokens[ip:],
                            "action":     f"Pop \u2018{self.start}\u2019 \u2014 all input consumed, collapse to \u03b5",
                            "status":     "match",
                            "pda_state":  Q_LOOP,
                            "transition": f"($, {self.start}/\u03b5)",
                        })
                        continue
                    steps.append({
                        "stack":      list(reversed(stack)),
                        "remaining":  tokens[ip:],
                        "action":     f"\u2717 No rule M[{top},{cur}] \u2014 REJECTED",
                        "status":     "reject",
                        "pda_state":  Q_REJECT,
                        "transition": f"({cur}, {top}/\u03b5)",
                    })
                    break

                stack.pop()
                prod_str = self._prod_disp(prod)
                if prod != [EPS]:
                    for sym in reversed(prod):
                        stack.append(sym)
                steps.append({
                    "stack":      list(reversed(stack)),
                    "remaining":  tokens[ip:],
                    "action":     f"Expand {top} \u2192 {prod_str}",
                    "status":     "expand",
                    "pda_state":  Q_LOOP,
                    "transition": f"({cur}, {top}/{prod_str})",
                })

        return steps


# ─────────────────────────────────────────────
#  PDA DIAGRAM WIDGET  (textbook style)
# ─────────────────────────────────────────────
class PDADiagram:
    R   = 30          # node radius (slightly larger for readability)
    GAP = 130         # spacing between nodes (wider to prevent label overlap)
    PAD = 80          # left padding
    SCLR = {
        'init':   (STATE_ACT, ACCENT,  TEXT),
        'expand': (STATE_ACT, ACCENT,  NONTERM),
        'match':  ('#1a3a2a', ACCENT2, ACCENT2),
        'accept': (STATE_ACC, ACCENT2, ACCENT2),
        'reject': (STATE_REJ, ERR,     ERR),
    }

    def __init__(self, canvas):
        self.c        = canvas
        self._steps   = []
        self._current = -1
        self._offset  = 0
        self._nodes   = []
        self.c.bind('<Configure>',     lambda e: self._draw())
        self.c.bind('<MouseWheel>',    self._on_scroll)
        self.c.bind('<Button-4>',      self._on_scroll)
        self.c.bind('<Button-5>',      self._on_scroll)
        self.c.bind('<ButtonPress-1>', self._on_click)

    def load(self, steps):
        self._steps   = steps
        self._current = 0
        self._offset  = 0
        self._nodes   = self._build_nodes(steps)
        self._draw()

    def seek(self, step_idx):
        if not self._steps: return
        self._current = max(0, min(step_idx, len(self._steps)-1))
        self._scroll_to_node(self._node_for_step(self._current))
        self._draw()

    def reset(self):
        self._steps=[]; self._current=-1; self._offset=0; self._nodes=[]
        self._draw()

    def _build_nodes(self, steps):
        if not steps: return []
        nodes = []
        qi = 0
        cur = {'qi': qi, 'status': steps[0]['status'],
               'pda_state': steps[0]['pda_state'],
               'transitions': [steps[0]['transition']],
               'step_indices': [0], 'self_loop': False}
        for i in range(1, len(steps)):
            s = steps[i]; prev = steps[i-1]
            same = (s['pda_state'] == prev['pda_state']
                    and s['status'] == prev['status']
                    and s['status'] in ('expand','match'))
            if same:
                cur['transitions'].append(s['transition'])
                cur['step_indices'].append(i)
                cur['self_loop'] = True
            else:
                nodes.append(cur); qi += 1
                cur = {'qi': qi, 'status': s['status'],
                       'pda_state': s['pda_state'],
                       'transitions': [s['transition']],
                       'step_indices': [i], 'self_loop': False}
        nodes.append(cur)
        return nodes

    def _node_for_step(self, si):
        for ni, n in enumerate(self._nodes):
            if si in n['step_indices']: return ni
        return 0

    def _scroll_to_node(self, ni):
        W  = self.c.winfo_width() or 900
        cx = self.PAD + ni * self.GAP - self._offset
        if cx < W // 5:
            self._offset = max(0, self.PAD + ni*self.GAP - W//5)
        elif cx > 4*W//5:
            self._offset = self.PAD + ni*self.GAP - 4*W//5

    def _on_scroll(self, event):
        d = -40 if (event.num==4 or event.delta>0) else 40
        W = self.c.winfo_width() or 900
        mx = max(0, self.PAD + len(self._nodes)*self.GAP - W)
        self._offset = max(0, min(self._offset+d, mx))
        self._draw()

    def _on_click(self, event):
        H=self.c.winfo_height() or 200; cy=H//2+10; R=self.R
        for ni,node in enumerate(self._nodes):
            nx=self.PAD+ni*self.GAP-self._offset
            if nx-R<=event.x<=nx+R and cy-R<=event.y<=cy+R:
                if node['step_indices']:
                    self._current=node['step_indices'][0]; self._draw()
                break

    def _draw(self):
        c=self.c; c.delete('all')
        W=c.winfo_width(); H=c.winfo_height()
        if W<=1 or H<=1: return
        if not self._nodes:
            c.create_text(W//2,H//2,
                text='Run the parser to see the PDA state diagram',
                fill=TEXT_DIM,font=FONT_MONO_SM,anchor='center')
            return
        R=self.R
        # Push nodes down to give plenty of room for self-loop labels above
        cy=H//2+30
        cur_ni=self._node_for_step(max(0,self._current))

        # ── entry arrow ───────────────────────────────────────────────────
        n0x=self.PAD-self._offset
        c.create_line(n0x-R-30,cy,n0x-R-2,cy,
            fill=ACCENT2,width=2,arrow='last',arrowshape=(8,10,4))
        c.create_text(n0x-R-32,cy-10,text='start',
            fill=ACCENT2,font=FONT_MONO_SM,anchor='e')

        # ── edges between nodes ───────────────────────────────────────────
        for ni in range(len(self._nodes)-1):
            nx1=self.PAD+ni*self.GAP-self._offset
            nx2=self.PAD+(ni+1)*self.GAP-self._offset
            if nx2<-R or nx1>W+R: continue
            active=(ni==cur_ni)
            ecol=ACCENT if active else BORDER
            ew=2 if active else 1
            # Draw the connecting arrow
            c.create_line(nx1+R,cy,nx2-R,cy,
                fill=ecol,width=ew,arrow='last',arrowshape=(8,10,4))
            # Label the arrow with the DESTINATION node's first transition,
            # positioned clearly above the midpoint (not touching nodes)
            mid_x=(nx1+nx2)/2
            lbl=self._nodes[ni+1]['transitions'][0]
            # Draw a small background pill behind the label for legibility
            c.create_text(mid_x,cy-18,text=lbl,
                fill=ACCENT if active else TEXT_DIM,
                font=('Courier New',8),anchor='center')

        # ── self-loops ────────────────────────────────────────────────────
        for ni,node in enumerate(self._nodes):
            if not node['self_loop']: continue
            nx=self.PAD+ni*self.GAP-self._offset
            if nx+R<0 or nx-R>W: continue
            active=(ni==cur_ni)
            lc=ACCENT if active else BORDER
            lw=2 if active else 1
            # Clean circular arc above the node
            loop_r=R*1.1
            c.create_arc(nx-loop_r,cy-R-loop_r*2,nx+loop_r,cy-R,
                start=20,extent=310,outline=lc,width=lw,style='arc')
            # Arrowhead at bottom-right of arc
            ax=nx+loop_r*0.85; ay=cy-R-loop_r*0.3
            c.create_polygon(ax-4,ay-7,ax+6,ay-2,ax-1,ay+6,
                fill=lc,outline=lc)
            # Show unique transitions, stacked clearly above the loop arc
            unique=list(dict.fromkeys(node['transitions']))
            label_y=cy-R-loop_r*2-8
            for li,t in enumerate(unique[:4]):
                c.create_text(nx,label_y-li*13,text=t,
                    fill=ACCENT if active else TEXT_DIM,
                    font=('Courier New',8),anchor='center')

        # ── state circles ─────────────────────────────────────────────────
        for ni,node in enumerate(self._nodes):
            nx=self.PAD+ni*self.GAP-self._offset
            if nx+R<0 or nx-R>W: continue
            active=(ni==cur_ni); past=(ni<cur_ni)
            status=node['status']
            fill,border,tclr=self.SCLR.get(status,(STATE_DEF,BORDER,TEXT_DIM))
            if past and not active:
                fill,border,tclr=STATE_DEF,BORDER,TEXT_DIM

            # Glow ring for active node
            if active:
                c.create_oval(nx-R-6,cy-R-6,nx+R+6,cy+R+6,
                    fill='',outline=border,width=1,dash=(4,3))

            # Double-circle for accept state
            if status=='accept':
                c.create_oval(nx-R,cy-R,nx+R,cy+R,
                    fill=fill,outline=border,width=2)
                c.create_oval(nx-R+5,cy-R+5,nx+R-5,cy+R-5,
                    fill='',outline=border,width=1)
            # Red fill for reject state (already handled via SCLR)
            else:
                c.create_oval(nx-R,cy-R,nx+R,cy+R,
                    fill=fill,outline=border,width=2)

            # Node label: only q0, q1, q2 … (no "loop" / "init" sub-text)
            c.create_text(nx,cy,
                text=f'q{node["qi"]}',
                fill=tclr,font=('Courier New',11,'bold'),anchor='center')

        # ── detail strip (top) ────────────────────────────────────────────
        if 0<=self._current<len(self._steps):
            s=self._steps[self._current]
            status=s['status']
            _,_,tclr=self.SCLR.get(status,(STATE_DEF,BORDER,TEXT_DIM))
            det=(f"Step {self._current+1}/{len(self._steps)}  "
                 f"\u2502  {s['pda_state']}  "
                 f"\u2502  {s['action']}")
            c.create_text(W//2,8,text=det,fill=tclr,
                font=FONT_MONO_SM,anchor='n',width=W-20)
            if s.get('transition'):
                c.create_text(W//2,H-6,
                    text=f"\u03b4: {s['transition']}",
                    fill=WARN,font=FONT_MONO_SM,anchor='s')

        # Scroll hint arrow
        total_w=self.PAD+len(self._nodes)*self.GAP
        if total_w>W:
            c.create_text(W-4,cy,text='\u25b8',
                fill=TEXT_DIM,font=('Segoe UI',9),anchor='e')

#  MAIN APPLICATION
# ─────────────────────────────────────────────
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CFG <-> PDA Parser Visualizer")
        self.configure(bg=BG)
        self.geometry("1400x960")
        self.minsize(1100, 780)

        self._grammar  = None
        self._parser   = None
        self._steps    = []
        self._step_idx = 0
        self._auto_job = None
        self._speed    = 700

        self._setup_styles()
        self._build_ui()
        self._load_preset("Arithmetic CFG")

    def _setup_styles(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TCombobox",
                    fieldbackground=PANEL, background=PANEL,
                    foreground=TEXT, selectforeground=TEXT,
                    selectbackground=STACK_CLR, bordercolor=BORDER)
        s.configure("Vertical.TScrollbar",
                    background=PANEL, troughcolor=BG,
                    bordercolor=BORDER, arrowcolor=TEXT_DIM)

    def _build_ui(self):
        # header
        hdr = tk.Frame(self, bg=PANEL, height=52)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="< CFG / PDA >", bg=PANEL, fg=ACCENT,
                 font=FONT_TITLE).pack(side="left", padx=18, pady=8)
        tk.Label(hdr, text="Deterministic LL(1) Stack-Based Parser Visualizer",
                 bg=PANEL, fg=TEXT_DIM, font=FONT_UI).pack(side="left")
        tk.Label(hdr, text=" LL(1) ", bg=ACCENT, fg=BG,
                 font=("Courier New", 9, "bold"),
                 padx=6, pady=2).pack(side="right", padx=18, pady=14)
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        # PDA diagram full-width at bottom
        pda_outer = tk.Frame(self, bg=BG)
        pda_outer.pack(fill="x", side="bottom", padx=12, pady=(0, 8))
        tk.Label(pda_outer, text="PDA State Diagram",
                 bg=BG, fg=TEXT_DIM,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        pda_brd = tk.Frame(pda_outer, bg=PANEL,
                           highlightthickness=1, highlightbackground=BORDER)
        pda_brd.pack(fill="x")
        self._pda_canvas = tk.Canvas(pda_brd, bg=PANEL, height=175,
                                     highlightthickness=0)
        self._pda_canvas.pack(fill="x", expand=True)
        self._pda_diagram = PDADiagram(self._pda_canvas)

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x", side="bottom")

        main = tk.PanedWindow(self, orient="horizontal", bg=BG,
                              sashwidth=4, sashrelief="flat", sashpad=2)
        main.pack(fill="both", expand=True)
        main.add(self._build_left(main),  minsize=360, width=430)
        main.add(self._build_right(main), minsize=580)

    # ── LEFT ─────────────────────────────────
    def _build_left(self, parent):
        frame = tk.Frame(parent, bg=BG)

        # preset
        sf = tk.Frame(frame, bg=BG)
        sf.pack(fill="x", padx=12, pady=(12, 4))
        tk.Label(sf, text="Grammar Preset", bg=BG, fg=TEXT_DIM,
                 font=FONT_UI).pack(anchor="w")
        self._preset_var = tk.StringVar()
        cb = ttk.Combobox(sf, textvariable=self._preset_var,
                          values=list(PRESETS.keys()),
                          state="readonly", font=FONT_UI)
        cb.pack(fill="x", pady=(4, 0))
        cb.bind("<<ComboboxSelected>>",
                lambda e: self._load_preset(self._preset_var.get()))

        # custom grammar
        cg = tk.Frame(frame, bg=BG)
        cg.pack(fill="x", padx=12, pady=(8, 0))
        hr = tk.Frame(cg, bg=BG)
        hr.pack(fill="x")
        tk.Label(hr, text="Custom Grammar",
                 bg=BG, fg=TEXT_DIM,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Label(hr, text="  e.g.  S -> a S b | e",
                 bg=BG, fg=TEXT_DIM,
                 font=("Segoe UI", 8)).pack(side="left")
        cg_inner = tk.Frame(cg, bg=PANEL,
                            highlightthickness=1, highlightbackground=BORDER)
        cg_inner.pack(fill="x", pady=(2, 0))
        self._custom_text = tk.Text(cg_inner, bg=PANEL, fg=ACCENT2,
                                    font=FONT_MONO_SM, height=3,
                                    relief="flat", wrap="none",
                                    insertbackground=ACCENT2, padx=6, pady=4)
        self._custom_text.pack(fill="x")
        self._custom_text.insert("end",
            "# One rule per line. Use 'e' for epsilon.\n"
            "# Example:\n"
            "# S -> a S b | e\n")
        self._btn(cg, "Load Custom Grammar",
                  self._load_custom, ACCENT, BG).pack(anchor="e", pady=(4, 0))

        # grammar display
        gbox = self._section(frame, "Production Rules")
        self._gram_text = self._code_box(gbox, height=5)

        # parse table
        tbox = self._section(frame, "LL(1) Parse Table")
        self._table_text = self._code_box(tbox, height=4)

        # input
        ibox = self._section(frame, "Input  (space-separated tokens)")
        self._input_var = tk.StringVar()
        ie = tk.Entry(ibox, textvariable=self._input_var,
                      bg=PANEL, fg=ACCENT2, font=FONT_MONO,
                      insertbackground=ACCENT2, relief="flat",
                      highlightthickness=1, highlightbackground=BORDER,
                      highlightcolor=ACCENT)
        ie.pack(fill="x", padx=2, pady=4)
        ie.bind("<Return>", lambda e: self._run_parse())

        # controls
        # ── bottom-pinned controls ──────────────────────────────────
        bottom_pin = tk.Frame(frame, bg=BG)
        bottom_pin.pack(fill="x", side="bottom", padx=12, pady=(4,6))

        self._step_lbl = tk.Label(bottom_pin, text="Step 0 / 0",
                                  bg=BG, fg=TEXT_DIM, font=FONT_UI)
        self._step_lbl.pack(pady=(0,2))

        sp = tk.Frame(bottom_pin, bg=BG)
        sp.pack(fill="x")
        tk.Label(sp, text="Speed", bg=BG, fg=TEXT_DIM,
                 font=FONT_UI).pack(side="left")
        self._speed_var = tk.IntVar(value=700)
        tk.Scale(sp, variable=self._speed_var, from_=100, to=2000,
                 orient="horizontal", bg=BG, fg=TEXT_DIM,
                 troughcolor=PANEL, highlightthickness=0,
                 sliderrelief="flat", showvalue=False,
                 command=self._on_speed).pack(
            side="left", fill="x", expand=True, padx=6)
        tk.Label(sp, text="ms", bg=BG, fg=TEXT_DIM,
                 font=FONT_UI).pack(side="left")

        ctrl = tk.Frame(bottom_pin, bg=BG)
        ctrl.pack(fill="x", pady=(4,0))
        self._btn_parse = self._btn(ctrl, "> Parse",
                                    self._run_parse, ACCENT2, BG)
        self._btn_parse.pack(side="left", padx=(0, 6))
        nav = tk.Frame(ctrl, bg=BG)
        nav.pack(side="left")
        self._btn_prev = self._btn(nav, "<", self._prev_step, BORDER, TEXT)
        self._btn_prev.pack(side="left", padx=(0, 3))
        self._btn_next = self._btn(nav, ">", self._next_step, BORDER, TEXT)
        self._btn_next.pack(side="left", padx=(0, 3))
        self._btn_auto = self._btn(ctrl, "Auto",
                                   self._toggle_auto, ACCENT, BG)
        self._btn_auto.pack(side="left", padx=(0, 6))
        self._btn_reset = self._btn(ctrl, "Reset", self._reset, BORDER, TEXT)
        self._btn_reset.pack(side="right")
        # placeholder so original speed/step_lbl packs below are skipped
        return frame  # early return trick — rest handled above

        # (speed + step_lbl now in bottom_pin above)

    # ── RIGHT ────────────────────────────────
    def _build_right(self, parent):
        frame = tk.Frame(parent, bg=BG)

        top = tk.Frame(frame, bg=BG)
        top.pack(fill="x", padx=12, pady=(12, 0))
        top.columnconfigure(0, weight=0)
        top.columnconfigure(1, weight=1)

        # stack canvas
        stk_f = tk.Frame(top, bg=BG)
        stk_f.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        tk.Label(stk_f, text="PDA Stack", bg=BG, fg=TEXT_DIM,
                 font=FONT_UI).pack(anchor="w")
        self._stack_canvas = tk.Canvas(stk_f, bg=PANEL,
                                       width=160, height=220,
                                       highlightthickness=1,
                                       highlightbackground=BORDER)
        self._stack_canvas.pack(pady=(4, 0))

        # tape + action
        tape_f = tk.Frame(top, bg=BG)
        tape_f.grid(row=0, column=1, sticky="nsew")
        tk.Label(tape_f, text="Input Tape", bg=BG, fg=TEXT_DIM,
                 font=FONT_UI).pack(anchor="w")
        self._tape_canvas = tk.Canvas(tape_f, bg=PANEL, height=60,
                                      highlightthickness=1,
                                      highlightbackground=BORDER)
        self._tape_canvas.pack(fill="x", pady=(4, 0))
        self._tape_canvas.bind("<Configure>", self._on_tape_resize)

        act_f = tk.Frame(tape_f, bg=PANEL,
                         highlightthickness=1, highlightbackground=BORDER)
        act_f.pack(fill="x", pady=(6, 0))
        tk.Label(act_f, text="Action", bg=PANEL, fg=TEXT_DIM,
                 font=("Segoe UI", 9)).pack(anchor="w", padx=8, pady=(4, 0))
        self._action_var = tk.StringVar(value="--")
        tk.Label(act_f, textvariable=self._action_var,
                 bg=PANEL, fg=ACCENT, font=FONT_MONO,
                 wraplength=440, justify="left").pack(
            anchor="w", padx=8, pady=(0, 6))

        self._status_lbl = tk.Label(frame, text="", bg=BG, fg=TEXT_DIM,
                                    font=("Segoe UI", 10, "bold"))
        self._status_lbl.pack(pady=(4, 0))

        # steps log
        log_f = self._section(frame, "Parse Steps Log", pady=(8, 0))
        cols = ("step", "stack_top", "input", "pda", "action")
        self._tree = ttk.Treeview(log_f, columns=cols,
                                  show="headings", height=10)
        for col, (h, w) in {
            "step":      ("Step",       46),
            "stack_top": ("Stack Top",  90),
            "input":     ("Next Token", 100),
            "pda":       ("PDA State",  90),
            "action":    ("Action",     320),
        }.items():
            self._tree.heading(col, text=h)
            self._tree.column(col, width=w, anchor="w")

        self._tree.tag_configure("match",   background="#1a3a1a", foreground=ACCENT2)
        self._tree.tag_configure("expand",  background="#1a2540", foreground=ACCENT)
        self._tree.tag_configure("accept",  background="#196127", foreground=ACCENT2)
        self._tree.tag_configure("reject",  background="#3a1a1a", foreground=ERR)
        self._tree.tag_configure("init",    background=PANEL,     foreground=TEXT_DIM)
        self._tree.tag_configure("current", background=HL)

        vsb = ttk.Scrollbar(log_f, orient="vertical",
                            command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self._tree.bind("<ButtonRelease-1>", self._on_tree_click)

        deriv_f = self._section(frame, "Derivation Trace")
        self._deriv_text = self._code_box(deriv_f, height=4)
        return frame

    # ── helpers ──────────────────────────────
    def _section(self, parent, title, pady=(8, 0)):
        outer = tk.Frame(parent, bg=BG)
        is_log = (title == "Parse Steps Log")
        outer.pack(fill="both" if is_log else "x", expand=is_log,
                   padx=12, pady=pady)
        tk.Label(outer, text=title, bg=BG, fg=TEXT_DIM,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        inner = tk.Frame(outer, bg=PANEL,
                         highlightthickness=1, highlightbackground=BORDER)
        inner.pack(fill="both", expand=True, pady=(2, 0))
        return inner

    def _code_box(self, parent, height=6):
        t = tk.Text(parent, bg=PANEL, fg=TEXT, font=FONT_MONO_SM,
                    height=height, relief="flat", wrap="none",
                    insertbackground=ACCENT, padx=8, pady=6,
                    state="disabled")
        sb = ttk.Scrollbar(parent, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for tag, fg in [("nt", NONTERM), ("term", TERM_CLR),
                        ("arrow", TEXT_DIM), ("key", WARN), ("dim", TEXT_DIM)]:
            t.tag_configure(tag, foreground=fg)
        return t

    def _btn(self, parent, text, cmd, bg, fg):
        return tk.Button(parent, text=text, command=cmd,
                         bg=bg, fg=fg, font=("Segoe UI", 9, "bold"),
                         relief="flat", padx=10, pady=5,
                         activebackground=ACCENT, activeforeground=BG,
                         cursor="hand2")

    # ── grammar loading ───────────────────────
    def _load_preset(self, name):
        if name not in PRESETS:
            messagebox.showerror("Unknown Preset",
                                 f"Grammar '{name}' not found.")
            return
        self._preset_var.set(name)
        self._grammar = PRESETS[name]
        self._parser  = LLParser(self._grammar)
        self._input_var.set(self._grammar.get("sample", ""))
        self._render_grammar()
        self._render_table()
        self._reset()

    def _load_custom(self):
        raw   = self._custom_text.get("1.0", "end").strip()
        lines = [l for l in raw.splitlines()
                 if l.strip() and not l.strip().startswith("#")]
        if not lines:
            messagebox.showwarning("Empty Grammar",
                                   "Write at least one production rule.")
            return
        try:
            builder      = GrammarBuilder("\n".join(lines))
            grammar      = builder.to_grammar_dict()
            parser       = LLParser(grammar)
            self._grammar = grammar
            self._parser  = parser
            self._preset_var.set("")
            self._input_var.set("")
            self._render_grammar()
            self._render_table()
            self._reset()
            nts = ", ".join(grammar["rules"].keys())
            messagebox.showinfo("Grammar Loaded",
                                f"Start symbol: {grammar['start']}\n"
                                f"Non-terminals: {nts}\n\n"
                                f"Enter tokens and press Parse.")
        except Exception as ex:
            messagebox.showerror("Grammar Error", str(ex))

    def _sym_disp(self, sym):
        return EPS_DISPLAY if sym == EPS else sym

    def _render_grammar(self):
        t = self._gram_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        g = self._grammar
        t.insert("end", "Start: ", "dim")
        t.insert("end", g["start"] + "\n\n", "nt")
        for A, prods in g["rules"].items():
            t.insert("end", A, "nt")
            t.insert("end", " -> ", "arrow")
            for i, p in enumerate(prods):
                if i:
                    t.insert("end", " | ")
                for sym in p:
                    if sym in g["rules"]:
                        t.insert("end", sym + " ", "nt")
                    elif sym == EPS:
                        t.insert("end", EPS_DISPLAY + " ", "dim")
                    else:
                        t.insert("end", "'" + sym + "' ", "term")
            t.insert("end", "\n")
        t.configure(state="disabled")

    def _render_table(self):
        t = self._table_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        for A, row in self._parser.table.items():
            for tok, prod in sorted(row.items()):
                prod_str = " ".join(self._sym_disp(s) for s in prod)
                t.insert("end", "M[", "dim")
                t.insert("end", A, "nt")
                t.insert("end", ", ", "dim")
                t.insert("end", tok, "term")
                t.insert("end", "] -> ", "arrow")
                t.insert("end", prod_str + "\n", "key")
        t.configure(state="disabled")

    # ── parse ─────────────────────────────────
    def _set_nav_state(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        for btn in (self._btn_prev, self._btn_next, self._btn_auto):
            btn.configure(state=state)

    def _run_parse(self):
        self._stop_auto()
        if self._parser is None:
            messagebox.showwarning("No Grammar", "Select or load a grammar.")
            return
        raw = self._input_var.get().strip()
        if not raw:
            messagebox.showwarning("Input Required",
                                   "Enter space-separated tokens.")
            return
        try:
            self._steps = self._parser.parse(raw.split())
        except Exception as ex:
            messagebox.showerror("Parser Error", str(ex))
            return
        self._step_idx = 0
        self._populate_log()
        self._set_nav_state(True)
        self._pda_diagram.load(self._steps)
        self._show_step(0)

    def _populate_log(self):
        self._tree.delete(*self._tree.get_children())
        for i, s in enumerate(self._steps):
            top = s["stack"][0] if s["stack"] else "--"
            top = "Z\u00b0" if top == "$" else top
            nxt = s["remaining"][0] if s["remaining"] else "$"
            self._tree.insert("", "end", iid=str(i),
                              values=(i+1, top, nxt,
                                      s["pda_state"], s["action"]),
                              tags=(s["status"],))
        self._step_lbl.configure(text=f"Step 0 / {len(self._steps)}")

    def _show_step(self, idx):
        if not self._steps:
            return
        idx = max(0, min(idx, len(self._steps) - 1))
        self._step_idx = idx
        s = self._steps[idx]

        self._draw_stack(s["stack"])
        self._draw_tape(s["remaining"])
        self._action_var.set(s["action"])

        self._pda_diagram.seek(idx)

        status_map = {
            "accept": ("ACCEPTED", ACCENT2),
            "reject": ("REJECTED", ERR),
            "match":  ("MATCH",    ACCENT),
            "expand": ("EXPAND",   NONTERM),
            "init":   ("INIT",     TEXT_DIM),
        }
        lbl, clr = status_map.get(s["status"], ("--", TEXT_DIM))
        self._status_lbl.configure(text=lbl, fg=clr)

        for iid in self._tree.get_children():
            tags = [t for t in self._tree.item(iid, "tags") if t != "current"]
            self._tree.item(iid, tags=tags)
        if self._tree.exists(str(idx)):
            existing = list(self._tree.item(str(idx), "tags"))
            self._tree.item(str(idx), tags=existing + ["current"])
            self._tree.see(str(idx))

        self._step_lbl.configure(text=f"Step {idx+1} / {len(self._steps)}")
        self._update_derivation(idx)

    def _draw_stack(self, stack):
        c = self._stack_canvas
        c.delete("all")
        w, h, cell = 160, 220, 28
        max_vis = max(1, (h - 24) // cell)
        visible = stack[:max_vis]

        c.create_text(w//2, h-8, text="Z\u00b0  (stack bottom)",
                      fill=WARN, font=FONT_MONO_SM)

        for i, sym in enumerate(reversed(visible)):
            y1 = h - 24 - i * cell
            y2 = y1 - cell + 2
            if y2 < 0:
                break
            if sym == "$":
                fill, border, label, clr = "#2a1f00", WARN, "Z\u00b0", WARN
            elif sym in self._grammar["rules"]:
                fill, border, label, clr = STACK_CLR, ACCENT, sym, NONTERM
            else:
                fill, border, label, clr = "#1a3a2a", ACCENT2, sym, TERM_CLR
            c.create_rectangle(10, y2, w-10, y1,
                               fill=fill, outline=border, width=1)
            c.create_text(w//2, (y1+y2)//2,
                          text=label, fill=clr, font=FONT_MONO)

        if visible:
            top_y = h - 24 - (len(visible)-1)*cell - cell//2
            if top_y > 0:
                c.create_text(w-6, top_y, text="< top",
                              fill=WARN, font=FONT_MONO_SM, anchor="e")

    def _on_tape_resize(self, event):
        if self._steps:
            self._draw_tape(self._steps[self._step_idx]["remaining"])

    def _draw_tape(self, remaining):
        c = self._tape_canvas
        c.delete("all")
        cw = c.winfo_width()
        if cw <= 1:
            cw = 480
        ch, cell, x = 60, 48, 8
        for i, tok in enumerate(remaining):
            is_head = (i == 0)
            c.create_rectangle(x, 8, x+cell-2, ch-8,
                               fill="#1a2540" if is_head else PANEL,
                               outline=ACCENT if is_head else BORDER,
                               width=2 if is_head else 1)
            c.create_text(x+(cell-2)//2, ch//2, text=tok,
                          fill=ACCENT if is_head else TEXT_DIM,
                          font=FONT_MONO)
            x += cell
            if x > cw:
                break
        if not remaining:
            c.create_text(cw//2, ch//2, text="(empty)",
                          fill=TEXT_DIM, font=FONT_MONO)

    def _update_derivation(self, idx):
        lines = [s["action"] for s in self._steps[:idx+1]
                 if s["status"] in ("expand", "init")]
        t = self._deriv_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        for l in lines[-6:]:
            t.insert("end", l + "\n", "dim")
        t.configure(state="disabled")

    # ── nav ───────────────────────────────────
    def _prev_step(self):
        self._stop_auto(); self._show_step(self._step_idx - 1)

    def _next_step(self):
        self._stop_auto(); self._show_step(self._step_idx + 1)

    def _reset(self):
        self._stop_auto()
        self._steps    = []
        self._step_idx = 0
        if hasattr(self, "_tree"):
            self._tree.delete(*self._tree.get_children())
        for attr in ("_stack_canvas", "_tape_canvas"):
            w = getattr(self, attr, None)
            if w:
                w.delete("all")
        if hasattr(self, "_action_var"):
            self._action_var.set("--")
        if hasattr(self, "_status_lbl"):
            self._status_lbl.configure(text="")
        if hasattr(self, "_step_lbl"):
            self._step_lbl.configure(text="Step 0 / 0")
        if hasattr(self, "_deriv_text"):
            t = self._deriv_text
            t.configure(state="normal"); t.delete("1.0", "end")
            t.configure(state="disabled")
        if hasattr(self, "_pda_diagram"):
            sym = self._grammar["start"] if self._grammar else "S"
            self._pda_diagram.reset()
        if hasattr(self, "_btn_prev"):
            self._set_nav_state(False)

    def _toggle_auto(self):
        if self._auto_job:
            self._stop_auto()
        else:
            self._btn_auto.configure(text="Pause")
            self._run_auto()

    def _run_auto(self):
        if self._step_idx < len(self._steps) - 1:
            self._show_step(self._step_idx + 1)
            self._auto_job = self.after(self._speed, self._run_auto)
        else:
            self._stop_auto()

    def _stop_auto(self):
        if self._auto_job:
            self.after_cancel(self._auto_job)
            self._auto_job = None
        if hasattr(self, "_btn_auto"):
            self._btn_auto.configure(text="Auto")

    def _on_speed(self, val):
        self._speed = int(val)

    def _on_tree_click(self, event):
        sel = self._tree.selection()
        if sel:
            try:
                self._stop_auto()
                self._show_step(int(sel[0]))
            except (ValueError, IndexError):
                pass


if __name__ == "__main__":
    app = App()
    app.mainloop()