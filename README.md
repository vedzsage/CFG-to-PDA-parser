# CFG ↔ PDA Parser Visualizer

A deterministic **LL(1) stack-based parser** that simulates PDA operations on Context-Free Grammars, with step-by-step visualization of the parsing process.

Built with **Python 3 + Tkinter** — no external dependencies.

---

## Features

- **LL(1) Parse Table** — automatically built from FIRST/FOLLOW sets
- **Live PDA Stack** — Z° stack bottom marker, color-coded terminals and non-terminals
- **Input Tape** — current head token highlighted per step
- **Textbook-style PDA State Diagram** — circles (q₀, q₁, q₂...), self-loops with formal transition labels, double ring on accept state, updates live per parse step
- **Parse Steps Log** — full trace table, clickable rows jump to any step
- **Derivation Trace** — running record of production expansions
- **Custom Grammar Input** — type any unambiguous LL(1) CFG, FIRST/FOLLOW computed automatically
- **Auto-play** — step through parse at adjustable speed

---

## Grammar Presets

| Preset | Description | Sample Input |
|---|---|---|
| **Arithmetic CFG** | E → T E′, handles +, *, parentheses | `id + id * id` |
| **Equal a's and b's** | S → aSb \| ε, generates aⁿbⁿ | `a a a b b b` |
| **Statement CFG** | Assignment statements with semicolons | `id = id ; id = num + id` |

---

## How to Run

```bash
python cfg_pda_parser.py
```

**Requirements:** Python 3.x with Tkinter (standard library — no pip installs needed)

> **Linux only:** `sudo apt install python3-tk`

---

## Custom Grammar

Write any unambiguous LL(1) CFG in the Custom Grammar box:

```
S -> a S b | e
```

Rules:
- One production per line
- Use `|` for alternatives
- Use `e` for epsilon (ε)
- Non-terminals: capital letters (`S`, `A`, `E`, `E'`)
- Terminals: lowercase (`a`, `b`, `id`, `num`)
- Arrow: `->` or `=>`

FIRST and FOLLOW sets are computed automatically.

---

## PDA Model

The parser simulates a **3-state conceptual PDA**:

```
q_start ──ε──▶ q_loop ──$──▶ q_accept
                  │
                error
                  ▼
               q_reject
```

The state diagram panel shows the **actual sequence of states visited** during parsing — each state gets its own numbered circle (q₀, q₁, ...), with self-loops where the same action repeats and formal transition labels `(input, stack_top/push)` on every arrow.

---

## Controls

| Control | Action |
|---|---|
| `▶ Parse` | Run parser on input string |
| `◀` / `▶` | Step backward / forward |
| `Auto` | Auto-play at selected speed |
| `Reset` | Clear and start over |
| Mouse scroll | Scroll PDA diagram |
| Click node | Jump to that parse step |

---

## Project Context

**Subject:** Automata Theory  
**Topic:** Context-Free Grammars and Pushdown Automata  
**Approach:** Deterministic LL(1) parsing as a controlled simulation of PDA stack operations

The tool demonstrates the theoretical equivalence between CFGs and PDAs by making every production expansion and terminal match visible as an explicit PDA transition.

---

## Tech Stack

- Python 3
- Tkinter (GUI + Canvas drawing)
- Python lists (stack implementation)
- Python dictionaries (grammar and parse table storage)
