"""Question templates for the synthetic bank. Written by us in NCERT style; nothing copied.

A *template* is one idea (say, uniform acceleration from rest). Each of its *forms*
asks for a different quantity and becomes one **family**. A family holds two
questions (different contexts and numbers). Every numeric question also gets 2-3
**variants**: the same question with different, equally hard numbers. Variants go
only to insiders (their codeword); candidates always get variant 0.

Fact tables (biology, parts of chemistry) give two questions per row: one asks for
the item, the other for its property.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

G = 10.0  # m/s^2, as in school problems
LENS = {
    "crown glass": "A spectacle lens",
    "flint glass": "A telescope lens",
    "acrylic plastic": "A camera lens",
    "optical glass": "A projector lens",
}
E_CHARGE = 1.6e-19
N_A = 6.022e23

Params = dict[str, float]


# --------------------------------------------------------------------------- number formatting


def fmt(x: float) -> str:
    """3 significant figures; scientific notation for very large or small values."""
    if x == 0:
        return "0"
    ax = abs(x)
    if ax >= 1e5 or ax < 1e-3:
        exp = int(math.floor(math.log10(ax)))
        mant = f"{x / 10**exp:.2f}".rstrip("0").rstrip(".")
        return f"{mant} × 10^{exp}"
    digits = max(0, 2 - int(math.floor(math.log10(ax))))
    s = f"{x:.{digits}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def nums_in(values: list[float]) -> list[float]:
    return [round(v, 6) for v in values]


# --------------------------------------------------------------------------- numeric templates


@dataclass
class Form:
    """One family: a question pattern that asks for one quantity."""

    ask: str
    text: Callable[[Params, str], str]  # (params, context) -> question text
    answer: Callable[[Params], float]
    unit: str
    params: Callable[[random.Random], Params]
    # wrong answers people really get (forgot a half, used the wrong formula, ...)
    wrong: Callable[[Params, float], list[float]] = field(
        default=lambda p, a: [a * 2, a / 2, a * 10]
    )


@dataclass
class Template:
    subject: str
    topic: str
    difficulty: int
    contexts: list[str]
    forms: list[Form]


def r(rng: random.Random, lo: float, hi: float, step: float = 1) -> float:
    n = int(round((hi - lo) / step))
    return lo + step * rng.randint(0, n)


PHYSICS: list[Template] = [
    Template(
        "Physics",
        "Motion in a straight line",
        2,
        ["A car", "A cyclist", "A train", "A scooter"],
        [
            Form(
                "distance",
                lambda p, c: (
                    f"{c} starts from rest and accelerates uniformly at {fmt(p['a'])} m/s² for {fmt(p['t'])} s. How far does it travel in this time?"
                ),
                lambda p: 0.5 * p["a"] * p["t"] ** 2,
                "m",
                lambda g: {"a": r(g, 1, 6, 0.5), "t": r(g, 4, 20)},
                lambda p, a: [a * 2, p["a"] * p["t"], a / 2],
            ),
            Form(
                "final speed",
                lambda p, c: (
                    f"{c} starts from rest with a uniform acceleration of {fmt(p['a'])} m/s². What is its speed after {fmt(p['t'])} s?"
                ),
                lambda p: p["a"] * p["t"],
                "m/s",
                lambda g: {"a": r(g, 1, 5, 0.5), "t": r(g, 3, 15)},
                lambda p, a: [a / 2, a * 2, 0.5 * p["a"] * p["t"] ** 2],
            ),
            Form(
                "acceleration",
                lambda p, c: (
                    f"{c} reaches a speed of {fmt(p['v'])} m/s from rest in {fmt(p['t'])} s. What is its acceleration, assumed uniform?"
                ),
                lambda p: p["v"] / p["t"],
                "m/s²",
                lambda g: {"v": r(g, 10, 40, 2), "t": r(g, 4, 10)},
                lambda p, a: [p["v"] * p["t"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Free fall",
        2,
        ["A stone", "A coin", "A ball", "A key"],
        [
            Form(
                "time",
                lambda p, c: (
                    f"{c} is dropped from a height of {fmt(p['h'])} m. Taking g = 10 m/s² and ignoring air resistance, how long does it take to reach the ground?"
                ),
                lambda p: math.sqrt(2 * p["h"] / G),
                "s",
                lambda g: {"h": r(g, 5, 125, 5)},
                lambda p, a: [p["h"] / G, a * 2, math.sqrt(p["h"] / G)],
            ),
            Form(
                "impact speed",
                lambda p, c: (
                    f"{c} falls freely from rest through {fmt(p['h'])} m. With g = 10 m/s², what is its speed just before it lands?"
                ),
                lambda p: math.sqrt(2 * G * p["h"]),
                "m/s",
                lambda g: {"h": r(g, 5, 80, 5)},
                lambda p, a: [G * p["h"], math.sqrt(G * p["h"]), a * 2],
            ),
            Form(
                "height",
                lambda p, c: (
                    f"{c} dropped from a tower takes {fmt(p['t'])} s to hit the ground. Taking g = 10 m/s², how tall is the tower?"
                ),
                lambda p: 0.5 * G * p["t"] ** 2,
                "m",
                lambda g: {"t": r(g, 1, 6, 0.5)},
                lambda p, a: [G * p["t"] ** 2, G * p["t"], a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Laws of motion",
        1,
        ["a trolley", "a box", "a sledge", "a crate"],
        [
            Form(
                "force",
                lambda p, c: (
                    f"What net force is needed to give {c} of mass {fmt(p['m'])} kg an acceleration of {fmt(p['a'])} m/s²?"
                ),
                lambda p: p["m"] * p["a"],
                "N",
                lambda g: {"m": r(g, 2, 50), "a": r(g, 1, 8, 0.5)},
                lambda p, a: [p["m"] / p["a"], a * 2, p["m"] + p["a"]],
            ),
            Form(
                "acceleration",
                lambda p, c: (
                    f"A net force of {fmt(p['F'])} N acts on {c} of mass {fmt(p['m'])} kg. What is its acceleration?"
                ),
                lambda p: p["F"] / p["m"],
                "m/s²",
                lambda g: {"F": r(g, 20, 300, 10), "m": r(g, 4, 25)},
                lambda p, a: [p["F"] * p["m"], a * 2, a / 2],
            ),
            Form(
                "mass",
                lambda p, c: (
                    f"A force of {fmt(p['F'])} N gives {c} an acceleration of {fmt(p['a'])} m/s². What is its mass?"
                ),
                lambda p: p["F"] / p["a"],
                "kg",
                lambda g: {"F": r(g, 30, 240, 6), "a": r(g, 2, 6)},
                lambda p, a: [p["F"] * p["a"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Momentum",
        3,
        ["A bullet", "A hockey puck", "A cricket ball", "A tennis ball"],
        [
            Form(
                "momentum",
                lambda p, c: (
                    f"{c} of mass {fmt(p['m'])} g moves at {fmt(p['v'])} m/s. What is its momentum?"
                ),
                lambda p: p["m"] / 1000 * p["v"],
                "kg m/s",
                lambda g: {"m": r(g, 50, 400, 10), "v": r(g, 10, 60, 2)},
                lambda p, a: [p["m"] * p["v"], a * 10, a / 2],
            ),
            Form(
                "average force",
                lambda p, c: (
                    f"{c} of mass {fmt(p['m'])} g moving at {fmt(p['v'])} m/s is stopped in {fmt(p['t'])} s. What average force stops it?"
                ),
                lambda p: p["m"] / 1000 * p["v"] / p["t"],
                "N",
                lambda g: {
                    "m": r(g, 100, 500, 20),
                    "v": r(g, 10, 40, 2),
                    "t": r(g, 0.05, 0.5, 0.05),
                },
                lambda p, a: [a * p["t"] ** 2, p["m"] * p["v"] / p["t"], a / 2],
            ),
            Form(
                "recoil speed",
                lambda p, c: (
                    f"A gun of mass {fmt(p['M'])} kg fires {c.lower()} of mass {fmt(p['m'])} g at {fmt(p['v'])} m/s. What is the recoil speed of the gun?"
                ),
                lambda p: p["m"] / 1000 * p["v"] / p["M"],
                "m/s",
                lambda g: {"M": r(g, 2, 8, 0.5), "m": r(g, 10, 50, 5), "v": r(g, 200, 600, 20)},
                lambda p, a: [a * 10, p["m"] * p["v"] / p["M"], a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Work and power",
        2,
        ["A labourer", "A crane", "A pump motor", "A student"],
        [
            Form(
                "work",
                lambda p, c: (
                    f"{c} pushes a load with a steady force of {fmt(p['F'])} N through {fmt(p['d'])} m along the direction of the force. How much work is done?"
                ),
                lambda p: p["F"] * p["d"],
                "J",
                lambda g: {"F": r(g, 20, 400, 10), "d": r(g, 2, 30)},
                lambda p, a: [p["F"] / p["d"], a / 2, a * 2],
            ),
            Form(
                "power",
                lambda p, c: (
                    f"{c} does {fmt(p['W'])} J of work in {fmt(p['t'])} s. What is the average power?"
                ),
                lambda p: p["W"] / p["t"],
                "W",
                lambda g: {"W": r(g, 600, 9000, 300), "t": r(g, 5, 60, 5)},
                lambda p, a: [p["W"] * p["t"], a * 2, a / 2],
            ),
            Form(
                "power from speed",
                lambda p, c: (
                    f"{c} keeps a load moving at a steady {fmt(p['v'])} m/s against a resisting force of {fmt(p['F'])} N. What power is it delivering?"
                ),
                lambda p: p["F"] * p["v"],
                "W",
                lambda g: {"F": r(g, 50, 800, 50), "v": r(g, 0.5, 6, 0.5)},
                lambda p, a: [p["F"] / p["v"], a / 2, a * 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Energy",
        2,
        ["a runner", "a cart", "a scooter", "a bowling ball"],
        [
            Form(
                "kinetic energy",
                lambda p, c: (
                    f"What is the kinetic energy of {c} of mass {fmt(p['m'])} kg moving at {fmt(p['v'])} m/s?"
                ),
                lambda p: 0.5 * p["m"] * p["v"] ** 2,
                "J",
                lambda g: {"m": r(g, 2, 80), "v": r(g, 2, 12)},
                lambda p, a: [p["m"] * p["v"] ** 2, 0.5 * p["m"] * p["v"], a / 2],
            ),
            Form(
                "speed from energy",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} of mass {fmt(p['m'])} kg has {fmt(p['K'])} J of kinetic energy. How fast is it moving?"
                ),
                lambda p: math.sqrt(2 * p["K"] / p["m"]),
                "m/s",
                lambda g: {"m": r(g, 2, 20, 2), "K": r(g, 100, 2000, 100)},
                lambda p, a: [p["K"] / p["m"], a * 2, math.sqrt(p["K"] / p["m"])],
            ),
            Form(
                "potential energy",
                lambda p, c: (
                    f"How much gravitational potential energy does {c} of mass {fmt(p['m'])} kg gain when raised {fmt(p['h'])} m? Take g = 10 m/s²."
                ),
                lambda p: p["m"] * G * p["h"],
                "J",
                lambda g: {"m": r(g, 1, 60), "h": r(g, 2, 25)},
                lambda p, a: [p["m"] * p["h"], a / 2, a * 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Current electricity",
        1,
        ["a bulb", "a heater coil", "a resistor", "a toaster element"],
        [
            Form(
                "voltage",
                lambda p, c: (
                    f"A current of {fmt(p['I'])} A flows through {c} of resistance {fmt(p['R'])} Ω. What is the potential difference across it?"
                ),
                lambda p: p["I"] * p["R"],
                "V",
                lambda g: {"I": r(g, 0.5, 6, 0.5), "R": r(g, 4, 60, 2)},
                lambda p, a: [p["R"] / p["I"], a / 2, a * 2],
            ),
            Form(
                "current",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} of resistance {fmt(p['R'])} Ω is connected across a {fmt(p['V'])} V supply. What current flows?"
                ),
                lambda p: p["V"] / p["R"],
                "A",
                lambda g: {"V": r(g, 6, 240, 6), "R": r(g, 10, 120, 10)},
                lambda p, a: [p["V"] * p["R"], a * 2, a / 2],
            ),
            Form(
                "resistance",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} draws {fmt(p['I'])} A from a {fmt(p['V'])} V supply. What is its resistance?"
                ),
                lambda p: p["V"] / p["I"],
                "Ω",
                lambda g: {"V": r(g, 6, 240, 6), "I": r(g, 0.5, 8, 0.5)},
                lambda p, a: [p["V"] * p["I"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Combination of resistors",
        3,
        ["a circuit board", "a torch", "a model railway", "a lab kit"],
        [
            Form(
                "series total",
                lambda p, c: (
                    f"In {c}, resistors of {fmt(p['a'])} Ω, {fmt(p['b'])} Ω and {fmt(p['c'])} Ω are joined in series. What is the total resistance?"
                ),
                lambda p: p["a"] + p["b"] + p["c"],
                "Ω",
                lambda g: {"a": r(g, 2, 20), "b": r(g, 3, 30), "c": r(g, 5, 40)},
                lambda p, a: [
                    1 / (1 / p["a"] + 1 / p["b"] + 1 / p["c"]),
                    a * 2,
                    p["a"] * p["b"] / (p["a"] + p["b"]),
                ],
            ),
            Form(
                "parallel pair",
                lambda p, c: (
                    f"Two resistors of {fmt(p['a'])} Ω and {fmt(p['b'])} Ω in {c} are connected in parallel. What is their combined resistance?"
                ),
                lambda p: p["a"] * p["b"] / (p["a"] + p["b"]),
                "Ω",
                lambda g: {"a": r(g, 4, 30, 2), "b": r(g, 6, 60, 3)},
                lambda p, a: [p["a"] + p["b"], (p["a"] + p["b"]) / 2, a * 2],
            ),
            Form(
                "series current",
                lambda p, c: (
                    f"In {c}, a {fmt(p['V'])} V battery drives current through {fmt(p['a'])} Ω and {fmt(p['b'])} Ω resistors in series. What current flows?"
                ),
                lambda p: p["V"] / (p["a"] + p["b"]),
                "A",
                lambda g: {"V": r(g, 6, 24, 1.5), "a": r(g, 2, 10), "b": r(g, 2, 14)},
                lambda p, a: [p["V"] / p["a"], p["V"] * (p["a"] + p["b"]), a * 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Electric power",
        2,
        ["an electric iron", "a room heater", "a geyser", "a mixer"],
        [
            Form(
                "power",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} draws {fmt(p['I'])} A from a {fmt(p['V'])} V supply. What is its power rating?"
                ),
                lambda p: p["V"] * p["I"],
                "W",
                lambda g: {"V": r(g, 110, 240, 10), "I": r(g, 1, 10, 0.5)},
                lambda p, a: [p["V"] / p["I"], a / 2, a * 2],
            ),
            Form(
                "power from current",
                lambda p, c: (
                    f"A current of {fmt(p['I'])} A flows through the {fmt(p['R'])} Ω element of {c}. At what rate is heat produced?"
                ),
                lambda p: p["I"] ** 2 * p["R"],
                "W",
                lambda g: {"I": r(g, 1, 8, 0.5), "R": r(g, 10, 80, 5)},
                lambda p, a: [p["I"] * p["R"], a * 2, a / 2],
            ),
            Form(
                "energy used",
                lambda p, c: (
                    f"A {fmt(p['P'])} W {c.split(' ', 1)[1]} runs for {fmt(p['h'])} hours. How much electrical energy does it use, in kWh?"
                ),
                lambda p: p["P"] * p["h"] / 1000,
                "kWh",
                lambda g: {"P": r(g, 500, 2500, 100), "h": r(g, 1, 8, 0.5)},
                lambda p, a: [p["P"] * p["h"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Electric charge",
        3,
        ["a wire", "a battery circuit", "a filament", "a conductor"],
        [
            Form(
                "charge",
                lambda p, c: (
                    f"A steady current of {fmt(p['I'])} A flows in {c} for {fmt(p['t'])} s. How much charge passes any point?"
                ),
                lambda p: p["I"] * p["t"],
                "C",
                lambda g: {"I": r(g, 0.5, 6, 0.5), "t": r(g, 10, 300, 10)},
                lambda p, a: [p["I"] / p["t"], a / 2, a * 2],
            ),
            Form(
                "electrons",
                lambda p, c: (
                    f"A charge of {fmt(p['Q'])} C flows through {c}. How many electrons is this? (Charge on an electron = 1.6 × 10^-19 C)"
                ),
                lambda p: p["Q"] / E_CHARGE,
                "electrons",
                lambda g: {"Q": r(g, 1, 16)},
                lambda p, a: [p["Q"] * E_CHARGE, a * 10, a / 10],
            ),
            Form(
                "time",
                lambda p, c: (
                    f"How long does it take for {fmt(p['Q'])} C of charge to pass through {c} carrying {fmt(p['I'])} A?"
                ),
                lambda p: p["Q"] / p["I"],
                "s",
                lambda g: {"Q": r(g, 30, 900, 30), "I": r(g, 1, 6, 0.5)},
                lambda p, a: [p["Q"] * p["I"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Heat",
        3,
        ["water", "an aluminium block", "a copper pot", "cooking oil"],
        [
            Form(
                "heat needed",
                lambda p, c: (
                    f"How much heat is needed to raise the temperature of {fmt(p['m'])} kg of {c} by {fmt(p['dT'])} °C? (Specific heat capacity = {fmt(p['c'])} J/kg °C)"
                ),
                lambda p: p["m"] * p["c"] * p["dT"],
                "J",
                lambda g: {
                    "m": r(g, 0.5, 5, 0.5),
                    "dT": r(g, 5, 60, 5),
                    "c": g.choice([4200, 900, 390, 2000]),
                },
                lambda p, a: [p["m"] * p["dT"], a / 2, a * 2],
            ),
            Form(
                "temperature rise",
                lambda p, c: (
                    f"{fmt(p['Q'])} J of heat is given to {fmt(p['m'])} kg of {c} with specific heat capacity {fmt(p['c'])} J/kg °C. By how much does its temperature rise?"
                ),
                lambda p: p["Q"] / (p["m"] * p["c"]),
                "°C",
                lambda g: {
                    "m": r(g, 1, 4),
                    "c": g.choice([4200, 900, 390, 2000]),
                    "Q": r(g, 20000, 200000, 10000),
                },
                lambda p, a: [p["Q"] * p["m"] / p["c"], a * 2, a / 2],
            ),
            Form(
                "latent heat",
                lambda p, c: (
                    f"How much heat is needed to melt {fmt(p['m'])} kg of ice at 0 °C? (Specific latent heat of fusion = 3.34 × 10^5 J/kg)"
                ),
                lambda p: p["m"] * 3.34e5,
                "J",
                lambda g: {"m": r(g, 0.5, 6, 0.5)},
                lambda p, a: [3.34e5 / p["m"], a * 10, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Pressure",
        2,
        ["a brick", "a block of wood", "a steel cube", "a box"],
        [
            Form(
                "pressure",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} weighing {fmt(p['F'])} N rests on a face of area {fmt(p['A'])} m². What pressure does it exert on the floor?"
                ),
                lambda p: p["F"] / p["A"],
                "Pa",
                lambda g: {"F": r(g, 20, 400, 10), "A": r(g, 0.02, 0.5, 0.02)},
                lambda p, a: [p["F"] * p["A"], a * 2, a / 2],
            ),
            Form(
                "liquid pressure",
                lambda p, c: (
                    f"What is the pressure due to water at a depth of {fmt(p['h'])} m in a tank? (Density of water = 1000 kg/m³, g = 10 m/s²)"
                ),
                lambda p: 1000 * G * p["h"],
                "Pa",
                lambda g: {"h": r(g, 1, 40)},
                lambda p, a: [1000 * p["h"], a / 2, a * 2],
            ),
            Form(
                "density",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} has a mass of {fmt(p['m'])} kg and a volume of {fmt(p['V'])} m³. What is its density?"
                ),
                lambda p: p["m"] / p["V"],
                "kg/m³",
                lambda g: {"m": r(g, 1, 40), "V": r(g, 0.001, 0.02, 0.001)},
                lambda p, a: [p["m"] * p["V"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Waves and sound",
        2,
        ["a guitar string", "a sound wave", "a ripple on a pond", "a radio signal"],
        [
            Form(
                "wave speed",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} has a frequency of {fmt(p['f'])} Hz and a wavelength of {fmt(p['l'])} m. What is its speed?"
                ),
                lambda p: p["f"] * p["l"],
                "m/s",
                lambda g: {"f": r(g, 50, 800, 10), "l": r(g, 0.2, 4, 0.1)},
                lambda p, a: [p["f"] / p["l"], a * 2, a / 2],
            ),
            Form(
                "wavelength",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} travels at {fmt(p['v'])} m/s with frequency {fmt(p['f'])} Hz. What is its wavelength?"
                ),
                lambda p: p["v"] / p["f"],
                "m",
                lambda g: {"v": r(g, 300, 360, 10), "f": r(g, 100, 1000, 50)},
                lambda p, a: [p["v"] * p["f"], a * 2, a / 2],
            ),
            Form(
                "echo distance",
                lambda p, c: (
                    f"A person hears the echo of a shout from a cliff {fmt(p['t'])} s after shouting. If sound travels at {fmt(p['v'])} m/s, how far away is the cliff?"
                ),
                lambda p: p["v"] * p["t"] / 2,
                "m",
                lambda g: {"t": r(g, 0.5, 6, 0.5), "v": r(g, 330, 350, 5)},
                lambda p, a: [a * 2, a / 2, p["v"] / p["t"]],
            ),
        ],
    ),
    Template(
        "Physics",
        "Light",
        3,
        ["crown glass", "flint glass", "acrylic plastic", "optical glass"],
        [
            Form(
                "speed of light",
                lambda p, c: (
                    f"The refractive index of {c} is {fmt(p['n'])}. What is the speed of light in it? (Speed of light in vacuum = 3 × 10^8 m/s)"
                ),
                lambda p: 3e8 / p["n"],
                "m/s",
                lambda g: {"n": r(g, 1.45, 1.75, 0.05)},
                lambda p, a: [3e8 * p["n"], a * 2, a / 2],
            ),
            Form(
                "lens power",
                lambda p, c: (
                    f"{LENS[c]} is a convex lens of focal length {fmt(p['f'])} cm. What is its power?"
                ),
                lambda p: 100 / p["f"],
                "D",
                lambda g: {"f": r(g, 10, 80, 5)},
                lambda p, a: [p["f"] / 100, a * 2, a / 2],
            ),
            Form(
                "focal length",
                lambda p, c: (
                    f"{LENS[c]} has a power of +{fmt(p['P'])} D. What is its focal length?"
                ),
                lambda p: 100 / p["P"],
                "cm",
                lambda g: {"P": r(g, 1, 10, 0.5)},
                lambda p, a: [p["P"] / 100, a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Elasticity",
        2,
        ["A spring", "A rubber band", "A steel wire", "A coil"],
        [
            Form(
                "force",
                lambda p, c: (
                    f"{c} with a spring constant of {fmt(p['k'])} N/m is stretched by {fmt(p['x'])} cm. What force is it exerting?"
                ),
                lambda p: p["k"] * p["x"] / 100,
                "N",
                lambda g: {"k": r(g, 100, 900, 50), "x": r(g, 1, 20)},
                lambda p, a: [p["k"] * p["x"], a * 2, a / 2],
            ),
            Form(
                "extension",
                lambda p, c: (
                    f"{c} of spring constant {fmt(p['k'])} N/m holds a load of {fmt(p['F'])} N. How far does it stretch?"
                ),
                lambda p: p["F"] / p["k"] * 100,
                "cm",
                lambda g: {"k": r(g, 200, 1000, 50), "F": r(g, 5, 80, 5)},
                lambda p, a: [p["F"] * p["k"], a * 2, a / 2],
            ),
            Form(
                "spring constant",
                lambda p, c: (
                    f"{c} stretches by {fmt(p['x'])} cm under a load of {fmt(p['F'])} N. What is its spring constant?"
                ),
                lambda p: p["F"] / (p["x"] / 100),
                "N/m",
                lambda g: {"x": r(g, 2, 20), "F": r(g, 5, 60, 5)},
                lambda p, a: [p["F"] * p["x"], a / 10, a * 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Turning effect of force",
        3,
        ["a see-saw", "a metre rule", "a lever", "a beam"],
        [
            Form(
                "moment",
                lambda p, c: (
                    f"A force of {fmt(p['F'])} N acts at right angles to {c} at {fmt(p['d'])} m from the pivot. What is its moment?"
                ),
                lambda p: p["F"] * p["d"],
                "N m",
                lambda g: {"F": r(g, 10, 200, 10), "d": r(g, 0.2, 3, 0.1)},
                lambda p, a: [p["F"] / p["d"], a / 2, a * 2],
            ),
            Form(
                "balancing force",
                lambda p, c: (
                    f"On {c}, a load of {fmt(p['F1'])} N sits {fmt(p['d1'])} m from the pivot. What force at {fmt(p['d2'])} m on the other side balances it?"
                ),
                lambda p: p["F1"] * p["d1"] / p["d2"],
                "N",
                lambda g: {
                    "F1": r(g, 20, 300, 10),
                    "d1": r(g, 0.2, 2, 0.1),
                    "d2": r(g, 0.5, 3, 0.1),
                },
                lambda p, a: [p["F1"] * p["d2"] / p["d1"], a * 2, p["F1"]],
            ),
            Form(
                "balancing distance",
                lambda p, c: (
                    f"On {c}, {fmt(p['F1'])} N acts {fmt(p['d1'])} m from the pivot. Where must {fmt(p['F2'])} N act on the other side to balance it?"
                ),
                lambda p: p["F1"] * p["d1"] / p["F2"],
                "m",
                lambda g: {
                    "F1": r(g, 20, 200, 10),
                    "d1": r(g, 0.2, 1.5, 0.1),
                    "F2": r(g, 30, 300, 10),
                },
                lambda p, a: [p["F2"] * p["d1"] / p["F1"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Circular motion",
        4,
        ["A satellite", "A fairground ride", "A cyclist on a track", "A car on a roundabout"],
        [
            Form(
                "speed",
                lambda p, c: (
                    f"{c} goes once round a circle of radius {fmt(p['r'])} m in {fmt(p['T'])} s. What is its speed? (Use π = 3.14)"
                ),
                lambda p: 2 * 3.14 * p["r"] / p["T"],
                "m/s",
                lambda g: {"r": r(g, 5, 100, 5), "T": r(g, 4, 60, 2)},
                lambda p, a: [3.14 * p["r"] / p["T"], a * 2, p["r"] / p["T"]],
            ),
            Form(
                "centripetal acceleration",
                lambda p, c: (
                    f"{c} moves in a circle of radius {fmt(p['r'])} m at a steady {fmt(p['v'])} m/s. What is its centripetal acceleration?"
                ),
                lambda p: p["v"] ** 2 / p["r"],
                "m/s²",
                lambda g: {"r": r(g, 2, 50), "v": r(g, 2, 20)},
                lambda p, a: [p["v"] / p["r"], a * 2, p["v"] ** 2 * p["r"]],
            ),
            Form(
                "centripetal force",
                lambda p, c: (
                    f"{c} of mass {fmt(p['m'])} kg moves in a circle of radius {fmt(p['r'])} m at {fmt(p['v'])} m/s. What centripetal force acts on it?"
                ),
                lambda p: p["m"] * p["v"] ** 2 / p["r"],
                "N",
                lambda g: {"m": r(g, 0.5, 10, 0.5), "r": r(g, 1, 20), "v": r(g, 2, 15)},
                lambda p, a: [p["m"] * p["v"] / p["r"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Efficiency",
        2,
        ["A motor", "A pulley system", "An electric kettle", "A water pump"],
        [
            Form(
                "efficiency",
                lambda p, c: (
                    f"{c} takes in {fmt(p['i'])} J of energy and gives out {fmt(p['o'])} J of useful energy. What is its efficiency?"
                ),
                lambda p: p["o"] / p["i"] * 100,
                "%",
                lambda g: (lambda i: {"i": i, "o": i * r(g, 0.3, 0.9, 0.05)})(
                    r(g, 1000, 8000, 500)
                ),
                lambda p, a: [p["i"] / p["o"] * 100, 100 - a, a / 2],
            ),
            Form(
                "useful output",
                lambda p, c: (
                    f"{c} is {fmt(p['e'])}% efficient. If it takes in {fmt(p['i'])} J, how much useful energy does it give out?"
                ),
                lambda p: p["i"] * p["e"] / 100,
                "J",
                lambda g: {"e": r(g, 40, 95, 5), "i": r(g, 1000, 9000, 500)},
                lambda p, a: [p["i"] - a, p["i"] / p["e"] * 100, a / 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Gravitation",
        4,
        ["a planet", "a moon", "a dwarf planet", "an exoplanet"],
        [
            Form(
                "weight",
                lambda p, c: (
                    f"The acceleration due to gravity on {c} is {fmt(p['g'])} m/s². What does a {fmt(p['m'])} kg instrument weigh there?"
                ),
                lambda p: p["m"] * p["g"],
                "N",
                lambda g: {"g": r(g, 1.6, 25, 0.2), "m": r(g, 2, 80)},
                lambda p, a: [p["m"] / p["g"], p["m"] * G, a / 2],
            ),
            Form(
                "gravity ratio",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} has {fmt(p['M'])} times the mass of the Earth and {fmt(p['R'])} times its radius. What is g on its surface, if g on Earth is 10 m/s²?"
                ),
                lambda p: G * p["M"] / p["R"] ** 2,
                "m/s²",
                lambda g: {"M": r(g, 0.5, 10, 0.5), "R": r(g, 0.5, 3, 0.5)},
                lambda p, a: [G * p["M"] / p["R"], G * p["M"] * p["R"] ** 2, a * 2],
            ),
        ],
    ),
    Template(
        "Physics",
        "Average speed",
        1,
        ["A bus", "A delivery van", "An athlete", "A boat"],
        [
            Form(
                "average speed",
                lambda p, c: (
                    f"{c} covers {fmt(p['d'])} km in {fmt(p['t'])} hours. What is its average speed?"
                ),
                lambda p: p["d"] / p["t"],
                "km/h",
                lambda g: {"d": r(g, 20, 400, 10), "t": r(g, 0.5, 8, 0.5)},
                lambda p, a: [p["d"] * p["t"], a / 2, a * 2],
            ),
            Form(
                "time taken",
                lambda p, c: (
                    f"{c} travels at an average speed of {fmt(p['v'])} km/h. How long does it take to cover {fmt(p['d'])} km?"
                ),
                lambda p: p["d"] / p["v"],
                "h",
                lambda g: {"v": r(g, 20, 100, 5), "d": r(g, 30, 500, 10)},
                lambda p, a: [p["d"] * p["v"], a * 2, a / 2],
            ),
        ],
    ),
]

MOLAR = {
    "H2O": 18,
    "CO2": 44,
    "NaCl": 58.5,
    "CaCO3": 100,
    "NH3": 17,
    "CH4": 16,
    "H2SO4": 98,
    "C6H12O6": 180,
    "NaOH": 40,
    "HCl": 36.5,
}
COMPOSITION = {  # compound -> (element, mass of that element per formula unit)
    "H2O": ("hydrogen", 2),
    "CO2": ("carbon", 12),
    "NaCl": ("sodium", 23),
    "CaCO3": ("calcium", 40),
    "NH3": ("nitrogen", 14),
    "CH4": ("carbon", 12),
    "H2SO4": ("sulphur", 32),
    "C6H12O6": ("oxygen", 96),
}


def _compound(g: random.Random, pool: list[str]) -> float:
    return float(pool.index(g.choice(pool)))


CHEM_NUMERIC: list[Template] = [
    Template(
        "Chemistry",
        "Mole concept",
        2,
        ["a sample", "a beaker", "a flask", "a test tube"],
        [
            Form(
                "moles",
                lambda p, c: (
                    f"How many moles are present in {fmt(p['m'])} g of {list(MOLAR)[int(p['k'])]} in {c}? (Molar mass = {fmt(MOLAR[list(MOLAR)[int(p['k'])]])} g/mol)"
                ),
                lambda p: p["m"] / MOLAR[list(MOLAR)[int(p["k"])]],
                "mol",
                lambda g: {"k": float(g.randrange(len(MOLAR))), "m": r(g, 9, 360, 9)},
                lambda p, a: [p["m"] * MOLAR[list(MOLAR)[int(p["k"])]], a * 2, a / 2],
            ),
            Form(
                "mass",
                lambda p, c: (
                    f"What is the mass of {fmt(p['n'])} mol of {list(MOLAR)[int(p['k'])]} in {c}? (Molar mass = {fmt(MOLAR[list(MOLAR)[int(p['k'])]])} g/mol)"
                ),
                lambda p: p["n"] * MOLAR[list(MOLAR)[int(p["k"])]],
                "g",
                lambda g: {"k": float(g.randrange(len(MOLAR))), "n": r(g, 0.25, 6, 0.25)},
                lambda p, a: [MOLAR[list(MOLAR)[int(p["k"])]] / p["n"], a * 2, a / 2],
            ),
            Form(
                "molecules",
                lambda p, c: (
                    f"How many molecules are there in {fmt(p['n'])} mol of a gas in {c}? (Avogadro constant = 6.022 × 10^23 per mol)"
                ),
                lambda p: p["n"] * N_A,
                "molecules",
                lambda g: {"n": r(g, 0.5, 8, 0.5)},
                lambda p, a: [N_A / p["n"], a * 10, a / 2],
            ),
        ],
    ),
    Template(
        "Chemistry",
        "Solutions",
        3,
        ["a lab", "a hospital lab", "a school lab", "a water plant"],
        [
            Form(
                "molarity",
                lambda p, c: (
                    f"In {c}, {fmt(p['m'])} g of NaOH (molar mass 40 g/mol) is dissolved to make {fmt(p['V'])} mL of solution. What is its molarity?"
                ),
                lambda p: p["m"] / 40 / (p["V"] / 1000),
                "M",
                lambda g: {"m": r(g, 2, 40, 2), "V": r(g, 100, 1000, 50)},
                lambda p, a: [p["m"] / 40 / p["V"], a * 1000, p["m"] / (p["V"] / 1000)],
            ),
            Form(
                "mass to dissolve",
                lambda p, c: (
                    f"In {c}, what mass of NaCl (molar mass 58.5 g/mol) is needed to make {fmt(p['V'])} mL of a {fmt(p['M'])} M solution?"
                ),
                lambda p: p["M"] * p["V"] / 1000 * 58.5,
                "g",
                lambda g: {"V": r(g, 100, 1000, 100), "M": r(g, 0.1, 2, 0.1)},
                lambda p, a: [p["M"] * p["V"] * 58.5, a * 2, a / 2],
            ),
            Form(
                "dilution volume",
                lambda p, c: (
                    f"In {c}, {fmt(p['V1'])} mL of {fmt(p['M1'])} M acid is diluted to {fmt(p['M2'])} M. What is the final volume?"
                ),
                lambda p: p["M1"] * p["V1"] / p["M2"],
                "mL",
                lambda g: (
                    lambda m1: {
                        "V1": r(g, 10, 200, 10),
                        "M1": m1,
                        "M2": m1 / g.choice([2, 4, 5, 10]),
                    }
                )(r(g, 1, 6, 0.5)),
                lambda p, a: [p["M2"] * p["V1"] / p["M1"], a - p["V1"], a * 2],
            ),
            Form(
                "diluted molarity",
                lambda p, c: (
                    f"In {c}, {fmt(p['V1'])} mL of {fmt(p['M1'])} M solution is made up to {fmt(p['V2'])} mL with water. What is the new molarity?"
                ),
                lambda p: p["M1"] * p["V1"] / p["V2"],
                "M",
                lambda g: (
                    lambda v1: {
                        "V1": v1,
                        "M1": r(g, 0.5, 5, 0.5),
                        "V2": v1 * g.choice([2, 4, 5, 10]),
                    }
                )(r(g, 20, 100, 10)),
                lambda p, a: [p["M1"] * p["V2"] / p["V1"], a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Chemistry",
        "Gases at STP",
        2,
        ["a balloon", "a gas jar", "a cylinder", "a syringe"],
        [
            Form(
                "volume",
                lambda p, c: (
                    f"What volume does {fmt(p['n'])} mol of an ideal gas occupy in {c} at STP? (Molar volume at STP = 22.4 L)"
                ),
                lambda p: p["n"] * 22.4,
                "L",
                lambda g: {"n": r(g, 0.25, 5, 0.25)},
                lambda p, a: [22.4 / p["n"], a * 2, a / 2],
            ),
            Form(
                "moles from volume",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} holds {fmt(p['V'])} L of oxygen at STP. How many moles is this? (Molar volume at STP = 22.4 L)"
                ),
                lambda p: p["V"] / 22.4,
                "mol",
                lambda g: {"V": r(g, 5.6, 112, 5.6)},
                lambda p, a: [p["V"] * 22.4, a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Chemistry",
        "Acids, bases and pH",
        3,
        ["hydrochloric acid", "nitric acid", "a strong acid", "an acidic sample"],
        [
            Form(
                "pH",
                lambda p, c: (
                    f"What is the pH of {c} in which the hydrogen ion concentration is 10^-{int(p['x'])} mol/L?"
                ),
                lambda p: p["x"],
                "",
                lambda g: {"x": float(g.randint(1, 6))},
                lambda p, a: [14 - a, a + 1, -a],
            ),
            Form(
                "hydrogen ion concentration",
                lambda p, c: (
                    f"A solution of {c} has a pH of {int(p['x'])}. What is its hydrogen ion concentration?"
                ),
                lambda p: 10 ** -p["x"],
                "mol/L",
                lambda g: {"x": float(g.randint(1, 6))},
                lambda p, a: [10 ** -(14 - p["x"]), a * 10, a / 10],
            ),
            Form(
                "pOH",
                lambda p, c: (
                    f"A solution of {c} has a pH of {fmt(p['x'])} at 25 °C. What is its pOH?"
                ),
                lambda p: 14 - p["x"],
                "",
                lambda g: {"x": r(g, 1, 6, 0.5)},
                lambda p, a: [p["x"], 7 - p["x"], 14 + p["x"]],
            ),
        ],
    ),
    Template(
        "Chemistry",
        "Percentage composition",
        3,
        ["a fertiliser plant", "a lab analysis", "a quality check", "an exam practical"],
        [
            Form(
                "mass percent",
                lambda p, c: (
                    f"In {c}, what is the percentage by mass of {COMPOSITION[list(COMPOSITION)[int(p['k'])]][0]} in {list(COMPOSITION)[int(p['k'])]}? (Molar mass = {fmt(MOLAR[list(COMPOSITION)[int(p['k'])]])} g/mol)"
                ),
                lambda p: (
                    COMPOSITION[list(COMPOSITION)[int(p["k"])]][1]
                    / MOLAR[list(COMPOSITION)[int(p["k"])]]
                    * 100
                ),
                "%",
                lambda g: {"k": float(g.randrange(len(COMPOSITION)))},
                lambda p, a: [100 - a, a / 2, min(99.0, a * 2)],
            ),
            Form(
                "element mass",
                lambda p, c: (
                    f"In {c}, how many grams of {COMPOSITION[list(COMPOSITION)[int(p['k'])]][0]} are there in {fmt(p['m'])} g of {list(COMPOSITION)[int(p['k'])]}? (Molar mass = {fmt(MOLAR[list(COMPOSITION)[int(p['k'])]])} g/mol)"
                ),
                lambda p: (
                    p["m"]
                    * COMPOSITION[list(COMPOSITION)[int(p["k"])]][1]
                    / MOLAR[list(COMPOSITION)[int(p["k"])]]
                ),
                "g",
                lambda g: {"k": float(g.randrange(len(COMPOSITION))), "m": r(g, 10, 500, 10)},
                lambda p, a: [p["m"] - a, a * 2, a / 2],
            ),
        ],
    ),
    Template(
        "Chemistry",
        "Radioactivity",
        4,
        ["a radioactive isotope", "a tracer sample", "a medical isotope", "a rock sample"],
        [
            Form(
                "remaining mass",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} has a half-life of {fmt(p['h'])} days. If there are {fmt(p['m'])} g now, how much remains after {fmt(p['h'] * p['n'])} days?"
                ),
                lambda p: p["m"] / 2 ** p["n"],
                "g",
                lambda g: {"h": r(g, 2, 30), "m": r(g, 16, 256, 16), "n": float(g.randint(2, 4))},
                lambda p, a: [p["m"] / (2 * p["n"]), a * 2, p["m"] - a],
            ),
            Form(
                "time to decay",
                lambda p, c: (
                    f"{c[0].upper() + c[1:]} has a half-life of {fmt(p['h'])} hours. How long until only 1/{int(2 ** p['n'])} of it is left?"
                ),
                lambda p: p["h"] * p["n"],
                "h",
                lambda g: {"h": r(g, 2, 24), "n": float(g.randint(2, 5))},
                lambda p, a: [p["h"] * 2 ** p["n"], a / 2, p["h"] / p["n"]],
            ),
        ],
    ),
    Template(
        "Chemistry",
        "Stoichiometry",
        4,
        ["a furnace", "a reaction vessel", "a kiln", "a combustion chamber"],
        [
            Form(
                "CO2 from carbon",
                lambda p, c: (
                    f"In {c}, {fmt(p['m'])} g of carbon burns completely in oxygen (C + O₂ → CO₂). What mass of carbon dioxide forms? (C = 12, O = 16)"
                ),
                lambda p: p["m"] * 44 / 12,
                "g",
                lambda g: {"m": r(g, 6, 120, 6)},
                lambda p, a: [p["m"] * 12 / 44, p["m"] * 32 / 12, a / 2],
            ),
            Form(
                "lime from limestone",
                lambda p, c: (
                    f"In {c}, {fmt(p['m'])} g of CaCO₃ is heated until fully decomposed (CaCO₃ → CaO + CO₂). What mass of CaO forms? (Ca = 40, C = 12, O = 16)"
                ),
                lambda p: p["m"] * 56 / 100,
                "g",
                lambda g: {"m": r(g, 25, 500, 25)},
                lambda p, a: [p["m"] * 44 / 100, p["m"], a / 2],
            ),
            Form(
                "water from hydrogen",
                lambda p, c: (
                    f"In {c}, {fmt(p['m'])} g of hydrogen reacts completely with oxygen (2H₂ + O₂ → 2H₂O). What mass of water forms? (H = 1, O = 16)"
                ),
                lambda p: p["m"] * 9,
                "g",
                lambda g: {"m": r(g, 2, 40, 2)},
                lambda p, a: [p["m"] * 18 / 4, p["m"] * 8, a / 2],
            ),
        ],
    ),
]


@dataclass
class FactTable:
    subject: str
    topic: str
    difficulty: int
    rows: list[tuple[str, str]]
    forward: str  # asks for the item; {b} is the property
    reverse: str  # asks for the property; {a} is the item


CHEM_FACTS: list[FactTable] = [
    FactTable(
        "Chemistry",
        "Elements and symbols",
        1,
        [
            ("sodium", "Na"),
            ("potassium", "K"),
            ("iron", "Fe"),
            ("copper", "Cu"),
            ("silver", "Ag"),
            ("lead", "Pb"),
            ("tin", "Sn"),
            ("mercury", "Hg"),
        ],
        "Which element has the chemical symbol {b}?",
        "What is the chemical symbol of {a}?",
    ),
    FactTable(
        "Chemistry",
        "Organic functional groups",
        3,
        [
            ("an alcohol", "–OH"),
            ("an aldehyde", "–CHO"),
            ("a carboxylic acid", "–COOH"),
            ("a ketone", ">C=O within the carbon chain"),
            ("an ester", "–COO– linking two carbon groups"),
            ("an amine", "–NH₂"),
        ],
        "A compound contains the functional group {b}. To which class does it belong?",
        "Which functional group is characteristic of {a}?",
    ),
    FactTable(
        "Chemistry",
        "Compounds in daily life",
        2,
        [
            ("baking soda", "sodium hydrogen carbonate"),
            ("washing soda", "sodium carbonate decahydrate"),
            ("bleaching powder", "calcium oxychloride"),
            ("plaster of Paris", "calcium sulphate hemihydrate"),
            ("quicklime", "calcium oxide"),
            ("slaked lime", "calcium hydroxide"),
            ("common salt", "sodium chloride"),
        ],
        "{b} is commonly known as what?",
        "What is the chemical name of {a}?",
    ),
    FactTable(
        "Chemistry",
        "Tests for gases",
        2,
        [
            ("hydrogen", "burns with a pop sound"),
            ("oxygen", "relights a glowing splint"),
            ("carbon dioxide", "turns lime water milky"),
            ("ammonia", "turns moist red litmus blue"),
            ("chlorine", "bleaches moist litmus paper"),
        ],
        "A gas {b}. Which gas is it?",
        "Which observation confirms the presence of {a}?",
    ),
    FactTable(
        "Chemistry",
        "Periodic table",
        2,
        [
            ("the alkali metals", "group 1"),
            ("the alkaline earth metals", "group 2"),
            ("the halogens", "group 17"),
            ("the noble gases", "group 18"),
            ("the transition metals", "groups 3 to 12"),
        ],
        "Which family of elements makes up {b} of the modern periodic table?",
        "Where in the modern periodic table are {a} found?",
    ),
]

BIO_FACTS: list[FactTable] = [
    FactTable(
        "Biology",
        "Cell organelles",
        1,
        [
            ("mitochondria", "aerobic respiration and ATP production"),
            ("ribosomes", "protein synthesis"),
            ("chloroplasts", "photosynthesis"),
            ("the nucleus", "storing the cell's DNA"),
            ("lysosomes", "digestion of worn-out cell parts"),
            ("the Golgi apparatus", "packaging and secretion of proteins"),
            ("smooth endoplasmic reticulum", "lipid synthesis"),
            ("the central vacuole", "storage and keeping plant cells turgid"),
        ],
        "Which part of the cell is mainly responsible for {b}?",
        "What is the main role of {a} in a cell?",
    ),
    FactTable(
        "Biology",
        "Hormones",
        2,
        [
            ("insulin", "the pancreas"),
            ("thyroxine", "the thyroid gland"),
            ("adrenaline", "the adrenal glands"),
            ("growth hormone", "the pituitary gland"),
            ("melatonin", "the pineal gland"),
            ("testosterone", "the testes"),
            ("oestrogen", "the ovaries"),
        ],
        "Which hormone is secreted by {b}?",
        "Which gland secretes {a}?",
    ),
    FactTable(
        "Biology",
        "Nutrition and vitamins",
        1,
        [
            ("vitamin A", "night blindness"),
            ("vitamin B1", "beriberi"),
            ("vitamin C", "scurvy"),
            ("vitamin D", "rickets"),
            ("vitamin K", "poor blood clotting"),
            ("vitamin B12", "pernicious anaemia"),
        ],
        "A shortage of which vitamin causes {b}?",
        "Which condition is caused by a lack of {a}?",
    ),
    FactTable(
        "Biology",
        "Digestive enzymes",
        2,
        [
            ("salivary amylase", "starch"),
            ("pepsin", "proteins in the stomach"),
            ("lipase", "fats"),
            ("trypsin", "proteins in the small intestine"),
            ("maltase", "maltose"),
            ("lactase", "lactose"),
        ],
        "Which enzyme acts on {b}?",
        "On which substance does {a} act?",
    ),
    FactTable(
        "Biology",
        "Plant tissues",
        2,
        [
            ("xylem", "carrying water and minerals up from the roots"),
            ("phloem", "carrying food made in the leaves"),
            ("stomata", "exchange of gases in leaves"),
            ("root hairs", "absorbing water from the soil"),
            ("apical meristem", "growth in length at shoot and root tips"),
            ("vascular cambium", "growth in thickness of stems"),
        ],
        "Which plant tissue or structure is responsible for {b}?",
        "What is the function of {a} in a plant?",
    ),
    FactTable(
        "Biology",
        "Human body systems",
        2,
        [
            ("red blood cells", "carrying oxygen"),
            ("white blood cells", "fighting infection"),
            ("platelets", "helping blood to clot"),
            ("plasma", "carrying dissolved food, salts and wastes"),
            ("nephrons", "filtering blood in the kidney"),
            ("alveoli", "gas exchange in the lungs"),
        ],
        "Which part of the body is mainly responsible for {b}?",
        "What is the main role of {a}?",
    ),
    FactTable(
        "Biology",
        "Diseases and their causes",
        3,
        [
            ("malaria", "Plasmodium, a protozoan"),
            ("tuberculosis", "Mycobacterium, a bacterium"),
            ("typhoid", "Salmonella typhi, a bacterium"),
            ("influenza", "a virus"),
            ("ringworm", "a fungus"),
            ("filariasis", "Wuchereria, a roundworm"),
        ],
        "Which disease is caused by {b}?",
        "What causes {a}?",
    ),
]

BIO_NUMERIC: list[Template] = [
    Template(
        "Biology",
        "Heredity",
        3,
        ["pea plants", "garden plants", "seedlings", "test crosses"],
        [
            Form(
                "recessive offspring",
                lambda p, c: (
                    f"Two heterozygous tall {c} (Tt × Tt) produce {int(p['N'])} offspring. About how many are expected to be dwarf?"
                ),
                lambda p: p["N"] / 4,
                "plants",
                lambda g: {"N": float(g.randrange(40, 801, 40))},
                lambda p, a: [p["N"] * 3 / 4, p["N"] / 2, p["N"] / 16],
            ),
            Form(
                "dominant offspring",
                lambda p, c: (
                    f"A cross between two heterozygous {c} (Tt × Tt) gives {int(p['N'])} offspring. About how many are expected to show the dominant trait?"
                ),
                lambda p: p["N"] * 3 / 4,
                "plants",
                lambda g: {"N": float(g.randrange(40, 801, 40))},
                lambda p, a: [p["N"] / 4, p["N"] / 2, p["N"]],
            ),
            Form(
                "double recessive",
                lambda p, c: (
                    f"In a dihybrid cross between two double-heterozygous {c} (RrYy × RrYy), {int(p['N'])} offspring are produced. About how many show both recessive traits?"
                ),
                lambda p: p["N"] / 16,
                "plants",
                lambda g: {"N": float(g.randrange(160, 1601, 160))},
                lambda p, a: [p["N"] * 9 / 16, p["N"] / 4, p["N"] * 3 / 16],
            ),
        ],
    ),
    Template(
        "Biology",
        "Body measurements",
        2,
        ["an athlete", "a patient", "a student", "a volunteer"],
        [
            Form(
                "cardiac output",
                lambda p, c: (
                    f"The heart of {c} beats {int(p['hr'])} times a minute, pumping {fmt(p['sv'])} mL per beat. What is the cardiac output in litres per minute?"
                ),
                lambda p: p["hr"] * p["sv"] / 1000,
                "L/min",
                lambda g: {"hr": float(g.randrange(60, 101, 2)), "sv": r(g, 50, 100, 5)},
                lambda p, a: [p["hr"] * p["sv"], a * 2, a / 2],
            ),
            Form(
                "magnification",
                lambda p, c: (
                    f"In a drawing made by {c}, a cell {fmt(p['a'])} µm across appears {fmt(p['i'])} mm wide. What is the magnification? (1 mm = 1000 µm)"
                ),
                lambda p: p["i"] * 1000 / p["a"],
                "times",
                lambda g: {"a": r(g, 10, 100, 5), "i": r(g, 10, 80, 5)},
                lambda p, a: [p["i"] / p["a"], a / 10, a * 2],
            ),
        ],
    ),
]


# --------------------------------------------------------------------------- building questions


def make_numeric(form: Form, ctx: str, g: random.Random) -> dict[str, Any]:
    """One rendered numeric question: text, 4 options, answer index, numbers seen.

    Distractors come from the form's common mistakes; if two of them print the same,
    backup slips (x3, /3, x1.5, x0.75) fill the gap so there are always 4 distinct options.
    """
    for _ in range(40):
        p = form.params(g)
        ans = form.answer(p)
        if not (math.isfinite(ans) and ans > 0):
            continue
        label = lambda v: f"{fmt(v)} {form.unit}".strip()  # noqa: E731
        right = label(ans)
        wrong: list[str] = []
        for v in form.wrong(p, ans) + [ans * 3, ans / 3, ans * 1.5, ans * 0.75]:
            if not (math.isfinite(v) and v > 0):
                continue
            lv = label(v)
            if lv != right and lv not in wrong:
                wrong.append(lv)
            if len(wrong) == 3:
                break
        if len(wrong) < 3:
            continue
        options = [right] + wrong
        order = list(range(4))
        g.shuffle(order)
        return {
            "text": form.text(p, ctx),
            "options": [options[i] for i in order],
            "answer": order.index(0),
            "numbers": nums_in([v for v in p.values()] + [ans]),
            "params": p,
        }
    raise ValueError(f"could not draw distinct options for {form.ask}")


def make_fact(table: FactTable, row: int, forward: bool, g: random.Random) -> dict[str, Any]:
    a, b = table.rows[row]
    if forward:
        text = table.forward.format(b=b)
        right = a
        pool = [x[0] for i, x in enumerate(table.rows) if i != row]
    else:
        text = table.reverse.format(a=a)
        right = b
        pool = [x[1] for i, x in enumerate(table.rows) if i != row]
    wrong = g.sample(pool, 3)
    options = [right] + wrong
    order = list(range(4))
    g.shuffle(order)
    options = [options[i] for i in order]
    options = [o[0].upper() + o[1:] for o in options]
    text = text[0].upper() + text[1:]
    return {"text": text, "options": options, "answer": order.index(0), "numbers": [], "params": {}}
