"""Run with python3 CircuitLab/app.py from the repository root."""
from collections import defaultdict
from dataclasses import asdict
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import numpy as np

from solver import Element, Switch, pole_name, simulate, validate


BACKGROUND = "#f3f6fa"
WHITE = "#ffffff"
INK = "#172b40"
MUTED = "#536a80"
BLUE = "#215a87"
TEAL = "#08766b"
RUST = "#aa472e"
GRID = "#e5ecf3"
UNITS = {"R": "Ω", "C": "F", "L": "H", "DC": "V", "AC": "V"}
KINDS = {"R": "Resistor", "C": "Capacitor", "L": "Inductor",
         "DC": "DC source", "AC": "AC source", "W": "Wire"}


class ComponentDialog(simpledialog.Dialog):
    def __init__(self, parent, kind, previous=None):
        self.kind = kind
        self.previous = previous
        super().__init__(parent, KINDS[kind])

    def body(self, frame):
        self.fields = []
        labels = [f"Value ({UNITS[self.kind]})"]
        values = [{"R": 100, "C": 0.0001, "L": 0.1, "DC": 5, "AC": 5}[self.kind]]
        if self.kind == "AC":
            labels = ["Peak amplitude (V)", "Frequency (Hz)", "Phase (degrees)", "DC offset (V)"]
            values += [10, 0, 0]
        if self.previous:
            values = [self.previous.value, self.previous.frequency,
                      self.previous.phase, self.previous.offset]
        for row, (label, value) in enumerate(zip(labels, values)):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=5)
            entry = ttk.Entry(frame, width=16)
            entry.insert(0, str(value))
            entry.grid(row=row, column=1, padx=8, pady=5)
            self.fields.append(entry)
        return self.fields[0]

    def validate(self):
        try:
            values = [float(field.get()) for field in self.fields]
            candidate = Element("preview", self.kind, "a", "b", *values)
            validate(["a", "b"], [candidate], [])
        except ValueError as exc:
            messagebox.showerror("Component value", str(exc), parent=self)
            return False
        self.result = values
        return True


class SwitchDialog(simpledialog.Dialog):
    def __init__(self, parent, nodes, name, previous=None):
        self.nodes = tuple(nodes)
        self.name = name
        self.previous = previous
        super().__init__(parent, "Ganged switch")

    def body(self, frame):
        self.pole_frame = ttk.Frame(frame)
        self.pole_frame.grid(row=0, column=0, columnspan=2, sticky="w", pady=4)
        for col, title in enumerate(("Pole", "Common", "Throw A", "Throw B")):
            ttk.Label(self.pole_frame, text=title).grid(row=0, column=col, padx=5)
        self.rows = []
        for pole in self.previous.poles if self.previous else [(self.nodes[0], None, None)]:
            self.add_pole(pole)
        controls = ttk.Frame(frame)
        controls.grid(row=1, columnspan=2, sticky="w", pady=4)
        ttk.Button(controls, text="Add pole", command=self.add_pole).pack(side="left", padx=3)
        ttk.Button(controls, text="Remove last", command=self.remove_pole).pack(side="left", padx=3)
        ttk.Label(frame, text="Initial position").grid(row=2, column=0, sticky="w")
        self.initial = ttk.Combobox(frame, values=("A", "B"), state="readonly", width=12)
        self.initial.current(self.previous.initial if self.previous else 0)
        self.initial.grid(row=2, column=1, sticky="w", pady=4)
        ttk.Label(frame, text="Timed changes (seconds:throw)").grid(row=3, column=0, sticky="w")
        self.events = ttk.Entry(frame, width=23)
        if self.previous:
            self.events.insert(0, ", ".join(f"{t:g}:{'AB'[state]}" for t, state in self.previous.events))
        self.events.grid(row=3, column=1, pady=4)
        ttk.Label(frame, text="Example  0.10:B, 0.25:A   ·   Blank means no changes",
                  foreground=MUTED).grid(row=4, columnspan=2, sticky="w", pady=5)
        ttk.Label(frame, text="Closed contact (Ω)").grid(row=5, column=0, sticky="w")
        self.resistance = ttk.Entry(frame, width=12)
        self.resistance.insert(0, str(self.previous.resistance if self.previous else 0.01))
        self.resistance.grid(row=5, column=1, sticky="w")
        return self.rows[0][1]

    def add_pole(self, terminals=None):
        terminals = terminals or (self.nodes[0], None, None)
        row = len(self.rows) + 1
        label = ttk.Label(self.pole_frame, text=str(row))
        label.grid(row=row, column=0)
        widgets = [label]
        for col, node in enumerate(terminals, 1):
            options = self.nodes if col == 1 else ("(open)", *self.nodes)
            box = ttk.Combobox(self.pole_frame, values=options, state="readonly", width=9)
            box.set(node if node is not None else "(open)")
            box.grid(row=row, column=col, padx=4, pady=2)
            widgets.append(box)
        self.rows.append(widgets)

    def remove_pole(self):
        if len(self.rows) > 1:
            for widget in self.rows.pop():
                widget.destroy()

    def validate(self):
        poles = tuple(tuple(None if box.get() == "(open)" else box.get()
                            for box in row[1:]) for row in self.rows)
        try:
            events = []
            for part in self.events.get().split(","):
                if part.strip():
                    instant, position = part.strip().split(":")
                    events.append((float(instant), ("A", "B").index(position.strip().upper())))
            result = Switch(self.name, poles, self.initial.current(), tuple(events),
                            float(self.resistance.get()))
            validate(self.nodes, [], [result])
        except ValueError as exc:
            messagebox.showerror("Switch setup", f"{exc}\nUse events such as 0.1:B, 0.3:A.", parent=self)
            return False
        self.result = result
        return True


class CircuitLab:
    def __init__(self, root):
        self.root = root
        self.nodes = {}
        self.elements = []
        self.switches = []
        self.solution = None
        self.mode = "Select"
        self.start_node = None
        self.drag_node = None
        self.selected_node = None
        self.frame = 0
        self.playing = False
        self.sync_slider = False
        self.paths = {}
        self.node_counter = 1
        self.status = tk.StringVar()
        self.clock = tk.StringVar(value="t = —")
        self.duration = tk.StringVar()
        self.steps = tk.StringVar()

        root.title("Circuit Lab · PHYS 202")
        root.geometry("1160x810")
        root.minsize(1000, 740)
        root.configure(background=BACKGROUND)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=("Helvetica Neue", 11), background=BACKGROUND,
                        foreground=INK, fieldbackground=WHITE)
        style.configure("TButton", padding=(8, 5))
        style.configure("Run.TButton", background=BLUE, foreground=WHITE)
        style.map("Run.TButton", background=[("active", "#174667")])
        style.configure("Treeview", rowheight=25, background=WHITE, fieldbackground=WHITE)
        style.configure("Treeview.Heading", font=("Helvetica Neue", 11, "bold"))
        self.build()
        self.load_example("AC · series RLC")
        root.after(40, self.tick)

    def build(self):
        header = ttk.Frame(self.root, padding=(18, 11, 18, 6))
        header.pack(fill="x")
        ttk.Label(header, text="Circuit Lab", font=("Helvetica Neue", 24, "bold")).pack(side="left")
        self.example = ttk.Combobox(header, values=("AC · series RLC", "DC · RC charging",
                                                   "DC · two-pole switch", "Blank circuit"),
                                    state="readonly", width=22)
        self.example.current(0)
        self.example.pack(side="right", padx=(8, 0))
        self.example.bind("<<ComboboxSelected>>", lambda _: self.confirm_example())
        ttk.Button(header, text="Save…", command=self.save).pack(side="right", padx=3)
        ttk.Button(header, text="Open…", command=self.open).pack(side="right", padx=3)

        tools = ttk.Frame(self.root, padding=(18, 1, 18, 7))
        tools.pack(fill="x")
        for label, mode in (("Select / Move", "Select"), ("Junction", "Node"), ("Ground", "Ground"),
                            ("Wire", "W"),
                            ("Resistor", "R"), ("Capacitor", "C"), ("Inductor", "L"),
                            ("DC source", "DC"), ("AC source", "AC")):
            ttk.Button(tools, text=label, command=lambda m=mode: self.set_mode(m)).pack(side="left", padx=(0, 4))
        ttk.Button(tools, text="Switch…", command=self.edit_switch).pack(side="left")

        body = ttk.Frame(self.root, padding=(18, 0, 18, 0))
        body.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(body, background=WHITE, highlightbackground=GRID, highlightthickness=1,
                                width=660, height=460)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw_grid())
        self.canvas.bind("<Button-1>", self.canvas_click)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", lambda _: setattr(self, "drag_node", None))
        for key in ("Delete", "BackSpace"):
            self.canvas.bind(f"<{key}>", self.delete_selected)
        side = ttk.Frame(body, width=278, padding=(12, 0, 0, 0))
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        ttk.Label(side, text="Branch currents", font=("Helvetica Neue", 14, "bold")).pack(anchor="w")
        ttk.Label(side, text="Positive follows the listed terminal order.", foreground=MUTED).pack(anchor="w", pady=(1, 5))
        table = ttk.Frame(side)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("branch", "terminals", "current"),
                                 show="headings", selectmode="browse")
        for name, title, width in (("branch", "Branch", 59), ("terminals", "A → B", 94),
                                   ("current", "Current (A)", 87)):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, minwidth=45, anchor="w")
        scrollbar = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.branch_selected)
        self.tree.bind("<Double-1>", lambda _: self.edit_selected())
        for key in ("Delete", "BackSpace"):
            self.tree.bind(f"<{key}>", self.delete_selected)
        buttons = ttk.Frame(side)
        buttons.pack(fill="x", pady=5)
        ttk.Button(buttons, text="Edit", command=self.edit_selected).pack(side="left", padx=(0, 4))
        ttk.Button(buttons, text="Delete", command=self.delete_selected).pack(side="left")
        self.plot = tk.Canvas(side, background=WHITE, height=150, highlightthickness=1,
                              highlightbackground=GRID)
        self.plot.pack(fill="x")
        self.plot.bind("<Configure>", lambda _: self.draw_plot())

        playback = ttk.Frame(self.root, padding=(18, 7, 18, 3))
        playback.pack(fill="x")
        for label, value in (("Duration (s)", self.duration), ("Steps", self.steps)):
            ttk.Label(playback, text=label).pack(side="left", padx=(0, 4))
            ttk.Entry(playback, textvariable=value, width=8).pack(side="left", padx=(0, 10))
        ttk.Button(playback, text="Analyze", command=self.run, style="Run.TButton").pack(side="left")
        self.play = ttk.Button(playback, text="Play", command=self.toggle)
        self.play.pack(side="left", padx=5)
        self.slider = ttk.Scale(playback, from_=0, to=1, command=self.seek)
        self.slider.pack(side="left", fill="x", expand=True, padx=7)
        ttk.Label(playback, textvariable=self.clock, width=16).pack(side="right")
        ttk.Label(self.root, textvariable=self.status, foreground=MUTED, padding=(18, 3, 18, 8)).pack(fill="x")

    def set_mode(self, mode):
        self.mode = mode
        self.start_node = None
        instructions = {
            "Select": "Select a junction or branch to delete it. Drag junctions to move them.",
            "Node": "Click empty canvas space to place a junction.",
            "Ground": "Click a junction to use it as the 0 V reference.",
        }
        self.status.set(instructions.get(mode, "Click the first terminal, then a second junction."))
        self.draw()

    def nearest_node(self, x, y):
        return next((name for name, (nx, ny) in self.nodes.items()
                     if math.hypot(x - nx, y - ny) <= 15), None)

    def canvas_click(self, event):
        node = self.nearest_node(event.x, event.y)
        if self.mode == "Select":
            self.canvas.focus_set()
            self.selected_node = node
            self.drag_node = node
            if node is not None:
                self.tree.selection_remove(*self.tree.selection())
                self.status.set(f"Junction {node} selected. Drag to move, or press Delete.")
            else:
                branch = self.branch_at(event.x, event.y)
                if branch is not None:
                    self.tree.selection_set(branch)
                    self.status.set(f"Branch {branch} selected. Use Edit or Delete.")
                else:
                    self.tree.selection_remove(*self.tree.selection())
            self.draw()
            return
        if self.mode == "Node" and node is None:
            while f"N{self.node_counter}" in self.nodes:
                self.node_counter += 1
            self.nodes[f"N{self.node_counter}"] = (event.x, event.y)
            self.node_counter += 1
            self.invalidate()
        elif self.mode == "Ground" and node is not None and node != "0":
            replacements = {node: "0", "0": node}
            rename = lambda n: replacements.get(n, n)
            self.selected_node = rename(self.selected_node)
            self.nodes = {rename(n): xy for n, xy in self.nodes.items()}
            self.elements = [Element(e.name, e.kind, rename(e.a), rename(e.b), e.value,
                                     e.frequency, e.phase, e.offset) for e in self.elements]
            self.switches = [Switch(s.name, tuple(tuple(rename(n) for n in row) for row in s.poles),
                                    s.initial, s.events, s.resistance) for s in self.switches]
            self.invalidate()
        elif self.mode in KINDS and node is not None:
            if self.start_node is None:
                self.start_node = node
                self.status.set(f"First terminal {node}. Click a different junction for the second.")
                self.draw()
            elif node != self.start_node:
                values = [0.0] if self.mode == "W" else ComponentDialog(self.root, self.mode).result
                if values is not None:
                    prefix = "V" if self.mode in {"DC", "AC"} else self.mode
                    name = self.next_name(prefix)
                    self.elements.append(Element(name, self.mode, self.start_node, node, *values))
                    self.invalidate()
                self.set_mode(self.mode)

    def move(self, event):
        if self.drag_node is not None:
            self.nodes[self.drag_node] = (
                min(max(event.x, 18), self.canvas.winfo_width() - 18),
                min(max(event.y, 22), self.canvas.winfo_height() - 22),
            )
            self.draw()

    def next_name(self, prefix):
        used = {e.name for e in self.elements} | {s.name for s in self.switches}
        number = 1
        while f"{prefix}{number}" in used:
            number += 1
        return f"{prefix}{number}"

    def edit_switch(self, previous=None):
        if len(self.nodes) < 2:
            self.status.set("Place at least two junctions before adding a switch.")
            return
        dialog = SwitchDialog(self.root, self.nodes, previous.name if previous else self.next_name("S"), previous)
        if dialog.result:
            if previous:
                self.switches[self.switches.index(previous)] = dialog.result
            else:
                self.switches.append(dialog.result)
            self.invalidate()

    def selected_name(self):
        selection = self.tree.selection()
        return selection[0] if selection else None

    def branch_selected(self, _event):
        if self.selected_name() is not None:
            self.selected_node = None
            self.draw()
        self.draw_plot()

    def branch_at(self, x, y):
        closest, distance = None, 11
        for name, points in self.paths.items():
            for (ax, ay), (bx, by) in zip(points, points[1:]):
                dx, dy = bx - ax, by - ay
                length_squared = dx * dx + dy * dy
                if length_squared:
                    fraction = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / length_squared))
                    gap = math.hypot(x - ax - fraction * dx, y - ay - fraction * dy)
                    if gap < distance:
                        closest, distance = name, gap
        return closest

    def edit_selected(self):
        name = self.selected_name()
        for element in self.elements:
            if element.name == name:
                if element.kind == "W":
                    self.status.set("An ideal wire has zero voltage drop and no editable values.")
                    return
                dialog = ComponentDialog(self.root, element.kind, element)
                if dialog.result is not None:
                    self.elements[self.elements.index(element)] = Element(
                        name, element.kind, element.a, element.b, *dialog.result)
                    self.invalidate()
                return
        for switch in self.switches:
            if name in {pole_name(switch, i) for i in range(len(switch.poles))}:
                self.edit_switch(switch)
                return

    def delete_selected(self, _event=None):
        if self.selected_node is not None:
            self.delete_node(self.selected_node)
            return "break"
        name = self.selected_name()
        if name is None:
            return "break"
        self.elements = [e for e in self.elements if e.name != name]
        self.switches = [s for s in self.switches
                         if name not in {pole_name(s, i) for i in range(len(s.poles))}]
        self.invalidate()
        self.status.set(f"Deleted {name}. Analyze to update currents.")
        return "break"

    def delete_node(self, node):
        attached = [e.name for e in self.elements if node in (e.a, e.b)]
        affected = [s.name for s in self.switches if any(node in pole for pole in s.poles)]
        if attached or affected:
            details = [f"Delete junction {node}?"]
            if attached:
                details.append("Remove branches: " + ", ".join(attached))
            if affected:
                details.append("Update switches: " + ", ".join(affected)
                               + ". Common terminals remove their poles. Deleted throws become open.")
            if not messagebox.askokcancel("Delete junction", "\n\n".join(details), parent=self.root):
                return
        self.elements = [e for e in self.elements if node not in (e.a, e.b)]
        switches = []
        for switch in self.switches:
            poles = tuple((common, None if a == node else a, None if b == node else b)
                          for common, a, b in switch.poles if common != node)
            if poles:
                switches.append(Switch(switch.name, poles, switch.initial, switch.events,
                                       switch.resistance))
        self.switches = switches
        del self.nodes[node]
        self.selected_node = None
        self.drag_node = None
        self.start_node = None
        self.invalidate()
        self.status.set(f"Deleted junction {node}. Analyze to update currents.")

    def invalidate(self):
        self.solution = None
        self.playing = False
        self.play.configure(text="Play")
        self.clock.set("t = —")
        self.status.set("Circuit changed. Analyze to calculate currents.")
        self.rebuild_rows()
        self.draw()

    def rebuild_rows(self):
        selected = self.selected_name()
        self.tree.delete(*self.tree.get_children())
        for e in self.elements:
            self.tree.insert("", "end", iid=e.name, values=(e.name, f"{e.a} → {e.b}", "—"))
        for switch in self.switches:
            for index, (common, _, _) in enumerate(switch.poles):
                name = pole_name(switch, index)
                self.tree.insert("", "end", iid=name, values=(name, f"{common} → …", "—"))
        if selected and self.tree.exists(selected):
            self.tree.selection_set(selected)
        elif self.selected_node is None and self.tree.get_children():
            self.tree.selection_set(self.tree.get_children()[0])
        self.draw_plot()

    def run(self):
        self.playing = False
        self.play.configure(text="Play")
        try:
            result = simulate(list(self.nodes), self.elements, self.switches,
                              float(self.duration.get()), int(self.steps.get()))
        except (ValueError, OverflowError) as exc:
            self.status.set(str(exc))
            return
        self.solution = result
        self.current_scale = max(float(np.max(np.abs(i))) for i in result.currents.values())
        scale = self.current_scale or 1.0
        sample_widths = np.diff(result.time, prepend=0)
        self.motion = {name: np.cumsum(i * sample_widths / scale) * (16 / result.time[-1])
                       for name, i in result.currents.items()}
        self.slider.configure(to=len(result.time) - 1)
        self.sync_slider = True
        self.slider.set(0)
        self.sync_slider = False
        self.frame = 0
        self.status.set(f"{len(result.time):,} samples. Blue dots move with positive current, orange with negative.")
        self.toggle()
        self.update_frame()

    def seek(self, value):
        if self.solution is not None and not self.sync_slider:
            self.frame = int(round(float(value)))
            self.update_frame()

    def toggle(self):
        if self.solution is not None:
            self.playing = not self.playing
            self.play.configure(text="Pause" if self.playing else "Play")

    def tick(self):
        if self.playing and self.solution is not None:
            count = len(self.solution.time)
            self.frame = (self.frame + max(1, count // 240)) % count
            self.sync_slider = True
            self.slider.set(self.frame)
            self.sync_slider = False
            self.update_frame()
        self.root.after(40, self.tick)

    def update_frame(self):
        if self.solution is None:
            return
        time = self.solution.time[self.frame]
        self.clock.set(f"t = {time:.5g} s")
        for name, values in self.solution.currents.items():
            current = values[self.frame]
            self.tree.set(name, "current", f"{current:+.4g}" if abs(current) > 1e-12 else "0")
        for switch in self.switches:
            position = switch.position(self.display_state_time())
            for index, pole in enumerate(switch.poles):
                target = pole[position + 1]
                self.tree.set(pole_name(switch, index), "terminals",
                              f"{pole[0]} → {target if target is not None else 'open'}")
        self.draw()
        self.draw_plot()

    def display_state_time(self):
        # A sample displays the contact state used during its preceding step.
        return self.solution.time[self.frame - 1] if self.solution is not None and self.frame else 0.0

    def draw_grid(self):
        canvas = self.canvas
        canvas.delete("grid")
        for x in range(20, canvas.winfo_width(), 20):
            for y in range(20, canvas.winfo_height(), 20):
                canvas.create_oval(x, y, x + 1, y + 1, fill=GRID, outline="", tags="grid")
        self.draw()

    def draw(self):
        canvas = self.canvas
        for item in canvas.find_withtag("circuit"):
            canvas.delete(item)
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if not self.nodes:
            canvas.create_text(width / 2, height / 2 - 15, text="Place your first junction",
                               fill=INK, font=("Helvetica Neue", 17, "bold"))
            canvas.create_text(width / 2, height / 2 + 15,
                               text="Use Junction, then connect two points with a component.",
                               fill=MUTED, font=("Helvetica Neue", 11))
        self.paths.clear()
        grouped = defaultdict(list)
        for e in self.elements:
            grouped[tuple(sorted((e.a, e.b)))].append(e)
        for pair, group in grouped.items():
            for index, element in enumerate(group):
                offset = (index - (len(group) - 1) / 2) * 54
                self.draw_element(element, offset if element.a == pair[0] else -offset)
        active_time = self.display_state_time()
        for switch in self.switches:
            position = switch.position(active_time)
            for index, (common, first, second) in enumerate(switch.poles):
                name = pole_name(switch, index)
                for throw, target in enumerate((first, second)):
                    if target is not None and throw != position:
                        self.draw_contact(name, common, target, throw, False)
                target = (first, second)[position]
                if target is not None:
                    self.draw_contact(name, common, target, position, True)
                else:
                    x, y = self.nodes[common]
                    canvas.create_text(x + 14, y + 12 + index * 11, anchor="nw",
                                       text=f"{name} {'AB'[position]} · open", fill=RUST)
        if self.solution is not None:
            self.draw_currents()
        for name, (x, y) in self.nodes.items():
            highlight = name in (self.start_node, self.selected_node)
            if highlight:
                canvas.create_oval(x - 9, y - 9, x + 9, y + 9, outline=TEAL, width=2)
            canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=TEAL if highlight else BLUE,
                               outline=WHITE, width=1)
            canvas.create_text(x, y - 12, text=name, fill=INK, font=("Helvetica Neue", 11, "bold"))
            if name == "0":
                canvas.create_line(x, y + 5, x, y + 13, fill=INK)
                for line in range(3):
                    half = 7 - line * 2
                    canvas.create_line(x - half, y + 13 + line * 3, x + half, y + 13 + line * 3, fill=INK)
        canvas.addtag_withtag("circuit", "all")
        canvas.dtag("grid", "circuit")

    def draw_element(self, element, offset):
        c = self.canvas
        ax, ay = self.nodes[element.a]
        bx, by = self.nodes[element.b]
        length = math.hypot(bx - ax, by - ay)
        if length < 1:
            return
        ux, uy = (bx - ax) / length, (by - ay) / length
        cx, cy = (ax + bx) / 2 - uy * offset, (ay + by) / 2 + ux * offset
        span = min(20, length / 4)
        end = max(span, length / 2 - 16)

        def point(x, y):
            return cx + ux * x - uy * y, cy + uy * x + ux * y

        def line(points):
            c.create_line(*(p for x, y in points for p in point(x, y)), fill=INK, width=2)

        left, right = point(-end, 0), point(end, 0)
        c.create_line(ax, ay, *left, *point(-span, 0), fill=INK, width=2)
        c.create_line(*point(span, 0), *right, bx, by, fill=INK, width=2)
        if element.kind == "W":
            line([(-span, 0), (span, 0)])
        elif element.kind == "R":
            line([(-span, 0)] + [(span * (i / 4 - .875), (-1) ** i * 6)
                                 for i in range(8)] + [(span, 0)])
        elif element.kind == "C":
            for side in (-1, 1):
                line([(side * span, 0), (side * 4, 0)])
                line([(side * 4, -10), (side * 4, 10)])
        elif element.kind == "L":
            line([(-span + 2 * span * i / 40, 9 * abs(math.sin(math.pi * i / 10)))
                  for i in range(41)])
        else:
            c.create_oval(cx - span, cy - span, cx + span, cy + span, outline=INK, width=2, fill=WHITE)
            # Positive polarity is the first terminal.
            if element.kind == "DC":
                for text, delta in (("+", -span * .43), ("−", span * .43)):
                    c.create_text(*point(delta, 0), text=text, fill=INK, font=("Helvetica Neue", 12))
            else:
                line([(span * (i / 10 - .6), span * .24 * math.sin(i * math.tau / 12))
                      for i in range(13)])
        label_x, label_y = point(0, -31 if abs(ux) >= abs(uy) else -42)
        caption = (element.name if element.kind == "W"
                   else f"{element.name}  {element.value:g} {UNITS[element.kind]}")
        if element.kind == "AC":
            caption += f" pk · {element.frequency:g} Hz"
        c.create_text(label_x, label_y, text=caption, fill=INK, font=("Helvetica Neue", 10))
        self.paths[element.name] = [(ax, ay), left, point(-span, 0), point(span, 0), right, (bx, by)]

    def draw_contact(self, name, common, target, throw, active):
        c = self.canvas
        ax, ay = self.nodes[common]
        bx, by = self.nodes[target]
        dx, dy = bx - ax, by - ay
        distance = max(1, math.hypot(dx, dy))
        mx = (ax + bx) / 2 - 15 * dy / distance
        my = (ay + by) / 2 + 15 * dx / distance
        c.create_line(ax, ay, mx, my, bx, by, fill=TEAL if active else "#9fb1c3",
                      width=2, dash=() if active else (4, 4))
        c.create_text(mx, my + 13, text=f"{name} {'AB'[throw]}",
                      fill=TEAL if active else MUTED, font=("Helvetica Neue", 10))
        if active:
            self.paths[name] = [(ax, ay), (mx, my), (bx, by)]

    def draw_currents(self):
        for name, points in self.paths.items():
            values = self.solution.currents[name]
            current = values[self.frame]
            reference = self.current_scale
            if abs(current) <= max(1e-12, reference * 1e-6):
                continue
            lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
            total = sum(lengths)
            phase = self.motion[name][self.frame]
            for origin in (.13, .39, .65, .91):
                remaining = (origin + phase) % 1 * total
                for a, b, length in zip(points, points[1:], lengths):
                    if length and remaining <= length:
                        weight = remaining / length
                        x = a[0] + (b[0] - a[0]) * weight
                        y = a[1] + (b[1] - a[1]) * weight
                        self.canvas.create_oval(x - 3, y - 3, x + 3, y + 3,
                                                fill=BLUE if current > 0 else RUST, outline=WHITE)
                        break
                    remaining -= length

    def draw_plot(self):
        c = self.plot
        c.delete("all")
        width, height = c.winfo_width(), c.winfo_height()
        if width < 60 or height < 50:
            return
        name = self.selected_name()
        if self.solution is None or name not in self.solution.currents:
            c.create_text(width / 2, height / 2, text="Analyze to view a current trace", fill=MUTED)
            return
        times = self.solution.time
        values = self.solution.currents[name]
        peak = max(float(np.max(np.abs(values))), 1e-12)
        left, right, top, bottom = 41, width - 12, 29, height - 22
        def coords(t, i):
            return left + (right - left) * t / times[-1], (top + bottom) / 2 - i / peak * (bottom - top) / 2
        c.create_text(9, 13, text=f"{name} · Current (A)", anchor="w", fill=INK,
                      font=("Helvetica Neue", 11, "bold"))
        c.create_line(left, top, left, bottom, fill=MUTED)
        c.create_line(*coords(0, 0), *coords(times[-1], 0), fill=GRID)
        c.create_text(left - 4, top, text=f"{peak:.2g}", anchor="e", fill=MUTED)
        c.create_text(left - 4, bottom, text=f"{-peak:.2g}", anchor="e", fill=MUTED)
        c.create_text(right, bottom + 12, text=f"{times[-1]:.4g} s", anchor="e", fill=MUTED)
        # Retain extrema in each display column when there are more samples than pixels.
        bins = np.array_split(np.arange(len(times)), min(len(times), max(1, right - left)))
        indices = [i for group in bins for i in sorted(set((
            int(group[0]), int(group[-1]), int(group[np.argmin(values[group])]),
            int(group[np.argmax(values[group])]),
        )))]
        c.create_line(*(p for i in indices for p in coords(times[i], values[i])), fill=TEAL, width=2)
        x, y = coords(times[self.frame], values[self.frame])
        c.create_line(x, top, x, bottom, dash=(3, 3), fill=MUTED)
        c.create_oval(x - 3, y - 3, x + 3, y + 3, fill=BLUE, outline=WHITE)

    def confirm_example(self):
        if self.nodes and not messagebox.askokcancel(
                "Load circuit", "Replace the circuit on the canvas? Save it first if you want to keep it.",
                parent=self.root):
            self.example.set("")
            return
        self.load_example(self.example.get())

    def load_example(self, name):
        self.nodes = {"0": (126, 365), "N1": (126, 112), "N2": (475, 112), "N3": (475, 365)}
        self.switches = []
        self.duration.set("1")
        self.steps.set("1200")
        if name == "Blank circuit":
            self.nodes = {}
            self.elements = []
            self.set_mode("Node")
        elif name == "DC · RC charging":
            self.elements = [Element("V1", "DC", "N1", "0", 5),
                             Element("R1", "R", "N1", "N2", 1000),
                             Element("C1", "C", "N2", "N3", 0.0001),
                             Element("W1", "W", "N3", "0", 0)]
        elif name == "DC · two-pole switch":
            self.nodes.update({"N4": (290, 155), "N5": (290, 310)})
            self.elements = [Element("V1", "DC", "N1", "0", 5),
                             Element("R1", "R", "N2", "N3", 100),
                             Element("R2", "R", "N4", "N5", 220)]
            self.switches = [Switch("S1", (("N1", "N2", "N4"), ("0", "N3", "N5")), 0, ((0.45, 1),))]
        else:
            self.elements = [Element("V1", "AC", "N1", "0", 5, 10),
                             Element("R1", "R", "N1", "N2", 30),
                             Element("L1", "L", "N2", "N3", 0.3),
                             Element("C1", "C", "N3", "0", 0.0006)]
        self.start_node = None
        self.selected_node = None
        self.invalidate()
        self.set_mode("Node" if name == "Blank circuit" else "Select")

    def save(self):
        filename = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                                                filetypes=[("Circuit Lab files", "*.json")])
        if not filename:
            return
        data = {"version": 1, "nodes": self.nodes, "elements": [asdict(e) for e in self.elements],
                "switches": [asdict(s) for s in self.switches],
                "duration": self.duration.get(), "steps": self.steps.get()}
        try:
            Path(filename).write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Save circuit", str(exc), parent=self.root)
        else:
            self.status.set(f"Saved {Path(filename).name}")

    def open(self):
        filename = filedialog.askopenfilename(parent=self.root, filetypes=[("Circuit Lab files", "*.json")])
        if not filename:
            return
        try:
            data = json.loads(Path(filename).read_text(encoding="utf-8"))
            if data["version"] != 1:
                raise ValueError("Unsupported circuit file version.")
            nodes = {name: (float(x), float(y)) for name, (x, y) in data["nodes"].items()}
            if any(not math.isfinite(value) for xy in nodes.values() for value in xy):
                raise ValueError("Junction positions must be finite.")
            elements = [Element(**record) for record in data["elements"]]
            switches = [Switch(r["name"], tuple(tuple(p) for p in r["poles"]), r["initial"],
                               tuple(tuple(e) for e in r["events"]), r["resistance"])
                        for r in data["switches"]]
            validate(nodes, elements, switches)
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            messagebox.showerror("Open circuit", str(exc), parent=self.root)
            return
        if self.nodes and not messagebox.askokcancel(
                "Open circuit", "Replace the circuit on the canvas?", parent=self.root):
            return
        self.nodes, self.elements, self.switches = nodes, elements, switches
        self.selected_node = None
        self.duration.set(data.get("duration", "1"))
        self.steps.set(data.get("steps", "1200"))
        self.example.set("")
        self.invalidate()
        self.set_mode("Select")


if __name__ == "__main__":
    window = tk.Tk()
    CircuitLab(window)
    window.mainloop()
