"""Time-domain modified nodal analysis for linear lumped circuits."""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Element:
    name: str
    kind: str
    a: str
    b: str
    value: float
    frequency: float = 0.0
    phase: float = 0.0
    offset: float = 0.0


@dataclass(frozen=True)
class Switch:
    name: str
    # Each row is common, throw A, throw B. None is an open throw.
    poles: tuple[tuple[str, str | None, str | None], ...]
    initial: int
    events: tuple[tuple[float, int], ...]
    resistance: float = 0.01

    def position(self, time):
        state = self.initial
        for instant, throw in self.events:
            if instant > time:
                break
            state = throw
        return state


@dataclass
class Solution:
    time: np.ndarray
    currents: dict[str, np.ndarray]
    voltages: dict[str, np.ndarray]


def pole_name(switch, index):
    return f"{switch.name}.{index + 1}"


def validate(nodes, elements, switches):
    known = set(nodes)
    names = [element.name for element in elements]
    for switch in switches:
        if not switch.poles or switch.initial not in (0, 1):
            raise ValueError("Each switch needs at least one pole and an initial A or B position.")
        if not math.isfinite(switch.resistance) or switch.resistance <= 0:
            raise ValueError("Switch contact resistance must be positive.")
        previous = -1.0
        for instant, throw in switch.events:
            if not math.isfinite(instant) or instant < 0 or instant <= previous or throw not in (0, 1):
                raise ValueError("Switch events need increasing, nonnegative times and A or B positions.")
            previous = instant
        for index, (common, a, b) in enumerate(switch.poles):
            names.append(pole_name(switch, index))
            if common not in known or any(node not in known or node == common
                                          for node in (a, b) if node is not None):
                raise ValueError(f"{switch.name} has an invalid terminal.")
    if len(names) != len(set(names)) or any(not name for name in names):
        raise ValueError("Branch names must be unique and nonempty.")
    for element in elements:
        if element.a == element.b or element.a not in known or element.b not in known:
            raise ValueError(f"{element.name} needs two distinct junctions.")
        if element.kind not in {"R", "C", "L", "DC", "AC", "W"}:
            raise ValueError(f"Unknown element type {element.kind}.")
        values = element.value, element.frequency, element.phase, element.offset
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"{element.name} needs finite values.")
        if element.kind in {"R", "C", "L"} and element.value <= 0:
            raise ValueError(f"{element.name} must have a positive value.")
        if element.kind == "W" and element.value != 0:
            raise ValueError(f"{element.name} must be a zero-voltage wire.")
        if element.kind == "AC" and (element.frequency <= 0 or element.value < 0):
            raise ValueError(f"{element.name} needs a positive frequency and nonnegative amplitude.")


def references(nodes, connections):
    """Choose one zero-voltage reference for every connected island."""
    neighbors = {node: [] for node in nodes}
    for a, b in connections:
        neighbors[a].append(b)
        neighbors[b].append(a)
    visited = set()
    zeros = set()
    for node in sorted(nodes, key=lambda node: node != "0"):
        if node in visited:
            continue
        zeros.add(node)
        pending = [node]
        visited.add(node)
        while pending:
            for neighbor in neighbors[pending.pop()]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    pending.append(neighbor)
    return zeros


def simulate(nodes, elements, switches, duration, steps):
    """Backward Euler, initially uncharged capacitors and zero inductor currents.

    An element's voltage is Va - Vb and its signed current points a -> b.
    A switch pole's current points from common to its selected throw.
    """
    validate(nodes, elements, switches)
    if not elements and not switches:
        raise ValueError("Add at least one component before running.")
    if not math.isfinite(duration) or duration <= 0 or not 2 <= steps <= 10000:
        raise ValueError("Use a positive duration and 2–10,000 steps.")
    frequency = max((e.frequency for e in elements if e.kind == "AC"), default=0)
    if frequency and frequency * duration * 32 > steps:
        raise ValueError("Use at least 32 steps per AC cycle, or shorten the simulation duration.")
    # Insert switch boundaries so a coarse uniform grid cannot skip a switch event.
    events = np.unique([instant for switch in switches for instant, _ in switch.events
                        if 0 < instant < duration])
    grid = np.linspace(0, duration, steps + 1)
    if len(events):
        # Keep the exact event and discard a coincident floating-point grid point.
        adjacent = np.searchsorted(events, grid[1:-1])
        distances = np.minimum(
            np.abs(grid[1:-1] - events[np.minimum(adjacent, len(events) - 1)]),
            np.abs(grid[1:-1] - events[np.maximum(adjacent - 1, 0)]),
        )
        grid = np.concatenate(([0.0], grid[1:-1][distances > 1e-12 * duration], [duration]))
    times = np.sort(np.concatenate((grid, events)))
    outputs = {e.name: np.zeros(len(times) - 1) for e in elements}
    outlets = {pole_name(switch, index): np.zeros(len(times) - 1)
               for switch in switches for index in range(len(switch.poles))}
    outputs.update(outlets)
    node_voltages = {node: np.zeros(len(times) - 1) for node in nodes}
    # A wire is a zero-voltage constraint with its own branch-current unknown.
    sources = [e for e in elements if e.kind in {"DC", "AC", "W"}]
    passive = [e for e in elements if e.kind in {"R", "C", "L"}]
    memory = {e.name: 0.0 for e in passive}
    base_connections = [(e.a, e.b) for e in elements]
    matrix_cache = {}

    for sample, (start, end) in enumerate(zip(times[:-1], times[1:])):
        dt = end - start
        states = tuple(switch.position(start) for switch in switches)
        key = (states, round(dt / duration, 14))
        if key not in matrix_cache:
            contacts = []
            for switch, state in zip(switches, states):
                for index, (common, first, second) in enumerate(switch.poles):
                    target = (first, second)[state]
                    if target is not None:
                        contacts.append((pole_name(switch, index), common, target,
                                         1 / switch.resistance))
            zeros = references(nodes, base_connections + [(a, b) for _, a, b, _ in contacts])
            unknowns = {node: i for i, node in enumerate(n for n in nodes if n not in zeros)}
            count = len(unknowns)

            def incidence(a, b):
                vector = np.zeros(count + len(sources))
                if a in unknowns:
                    vector[unknowns[a]] = 1
                if b in unknowns:
                    vector[unknowns[b]] = -1
                return vector

            branches = []
            for element in passive:
                conductance = {"R": 1 / element.value,
                               "C": element.value / dt,
                               "L": dt / element.value}[element.kind]
                branches.append((element.name, element.kind,
                                 incidence(element.a, element.b), conductance))
            for name, a, b, conductance in contacts:
                branches.append((name, "R", incidence(a, b), conductance))
            matrix = np.zeros((count + len(sources), count + len(sources)))
            for _, _, vector, conductance in branches:
                matrix += conductance * np.outer(vector, vector)
            for index, source in enumerate(sources, count):
                vector = incidence(source.a, source.b)
                matrix[:, index] = vector
                matrix[index, :] = vector
            if len(matrix):
                try:
                    inverse = np.linalg.inv(matrix)
                except np.linalg.LinAlgError as exc:
                    raise ValueError("Branch currents are undefined. Check for a closed loop "
                                     "made only of ideal wires or voltage sources.") from exc
                matrix_cache[key] = unknowns, branches, matrix, inverse
            else:
                matrix_cache[key] = unknowns, branches, matrix, matrix

        unknowns, branches, matrix, inverse = matrix_cache[key]
        rhs = np.zeros(len(matrix))
        histories = []
        for name, kind, vector, conductance in branches:
            history = -conductance * memory[name] if kind == "C" else memory[name] if kind == "L" else 0.0
            rhs -= vector * history
            histories.append(history)
        for index, source in enumerate(sources, len(unknowns)):
            rhs[index] = source.value
            if source.kind == "AC":
                rhs[index] = source.offset + source.value * math.sin(
                    math.tau * source.frequency * end + math.radians(source.phase))
        result = inverse @ rhs
        residual = matrix @ result - rhs
        if not np.all(np.isfinite(result)) or np.any(np.abs(residual) > 1e-7 * (1 + np.abs(rhs))):
            raise ValueError("The circuit is numerically ill-conditioned. Check values and source connections.")
        for node, index in unknowns.items():
            node_voltages[node][sample] = result[index]
        for index, source in enumerate(sources, len(unknowns)):
            outputs[source.name][sample] = result[index]
        for (name, kind, vector, conductance), history in zip(branches, histories):
            voltage = vector @ result
            current = conductance * voltage + history
            outputs[name][sample] = current
            if kind in {"C", "L"}:
                memory[name] = voltage if kind == "C" else current
        # When an ideal open contact isolates an energized inductor,
        # the discrete model can imply an extreme voltage at that step.
    return Solution(times[1:], outputs, node_voltages)
