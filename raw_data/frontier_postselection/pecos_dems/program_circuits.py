"""Record a code's state-preparation circuits from its guppy source, on the accepted path.

The per-shot DEM builders rebuild each executed circuit gate by gate. The code-specific parts -- the
``|0>`` encoder with its verification and the ``|T>`` preparation -- are taken from the code's own
guppy source (``guppy_qec/<code>/spam.py`` and ``magic.py``) rather than transcribed: the source is
executed with stand-ins for guppylang's quantum operations that forward every gate, allocation and
measurement to the builder. Preparations run with ``rus_limit=1`` and every measurement reads 0,
which is the accepted attempt; those measurements are the preparation's verification bits.
``clifford_proxy=True`` selects each circuit's Clifford proxy (non-Clifford angles doubled), so the
recorded circuit is stabilizer-simulable while keeping the hardware circuit's gate structure.
Anything that would fall outside that (a non-Clifford angle, a reset, a cultivation branch) raises.
"""

from __future__ import annotations

import ast
import contextlib
import math
import sys
import types
from functools import cache
from pathlib import Path

DEFAULT_SOURCE = Path(__file__).resolve().parents[3] / "src" / "guppy_qec"

_ACTIVE: list = []  # the builder currently recording


class Qubit:
    __slots__ = ("index",)

    def __init__(self, index: int) -> None:
        self.index = index


class Measurement:
    """An accepted-path measurement result: always 0."""

    __slots__ = ("index",)

    def __init__(self, index: int) -> None:
        self.index = index

    def read(self) -> bool:
        return False

    def __bool__(self) -> bool:
        return False


class CodeBlock:
    __slots__ = ("data",)

    def __init__(self, data: list[Qubit]) -> None:
        self.data = data


class QubitArray(list):
    """A guppy qubit array: ``take`` empties a slot and ``put`` fills it again."""

    def take(self, i: int) -> Qubit:
        q, self[i] = self[i], None
        return q

    def put(self, q: Qubit, i: int) -> None:
        if self[i] is not None:
            raise RuntimeError(f"put into occupied slot {i}")
        self[i] = q

    def discard_all_taken(self) -> None:
        pass


def _builder():
    if not _ACTIVE:
        raise RuntimeError("no builder is recording")
    return _ACTIVE[-1]


def _clifford(angle: float, quarter_turns: dict[int, str | None], what: str) -> str | None:
    turns = angle / (math.pi / 2)
    k = round(turns)
    if abs(turns - k) > 1e-9:
        raise ValueError(f"{what}({angle}) is not Clifford; was clifford_proxy set?")
    return quarter_turns[k % 4]


def _g1(name: str | None, q: Qubit) -> None:
    if name is not None:
        _builder().g1(name, q.index)


def _not_on_accepted_path(name: str):
    def fail(*_args, **_kwargs):
        raise RuntimeError(f"{name} is not part of an accepted Clifford-proxy preparation")

    return fail


def _measure(q: Qubit) -> Measurement:
    builder = _builder()
    (index,) = builder.measure([q.index])
    builder.recorded_measurements.append(index)
    return Measurement(index)


def _qubit() -> Qubit:
    (index,) = _builder().alloc(1)
    return Qubit(index)


def _discard(q: Qubit) -> None:
    _builder().live.discard(q.index)


def _mem_swap(a, b) -> None:
    if isinstance(a, CodeBlock) and isinstance(b, CodeBlock):
        a.data, b.data = b.data, a.data
    else:
        a.index, b.index = b.index, a.index


def _broadcast(fn, *args) -> None:
    if isinstance(args[-1], int) and len(args) == 2:
        items, mask = args
        for i, item in enumerate(items):
            if mask >> i & 1:
                fn(item)
        return
    for group in zip(*args, strict=True):
        fn(*group)


def _array(*items):
    if len(items) == 1 and isinstance(items[0], types.GeneratorType):
        return list(items[0])
    return list(items)


def _exit(message: str, _code: int = 1):
    raise RuntimeError(f"guppy exit on the accepted path: {message}")


def _module(name: str, **attrs) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    return module


class _Guppy:
    """The ``guppy`` decorator namespace: definitions run as plain Python."""

    def __call__(self, fn):
        return fn

    def overload(self, *_fns):
        return lambda fn: fn

    def struct(self, cls):
        return cls

    def nat_var(self, name: str):
        return name

    def declare(self, fn):
        return fn


def _stub_modules() -> dict[str, types.ModuleType]:
    quantum = _module(
        "guppylang.std.quantum",
        qubit=_qubit,
        h=lambda q: _g1("H", q),
        x=lambda q: _g1("X", q),
        y=lambda q: _g1("Y", q),
        z=lambda q: _g1("Z", q),
        s=lambda q: _g1("S", q),
        sdg=lambda q: _g1("S_DAG", q),
        t=_not_on_accepted_path("quantum.t"),
        tdg=_not_on_accepted_path("quantum.tdg"),
        ch=_not_on_accepted_path("quantum.ch"),
        cx=lambda a, b: _builder().g2("CX", a.index, b.index),
        cy=lambda a, b: _builder().g2("CY", a.index, b.index),
        cz=lambda a, b: _builder().g2("CZ", a.index, b.index),
        rz=lambda q, a: _g1(_clifford(a, {0: None, 1: "S", 2: "Z", 3: "S_DAG"}, "rz"), q),
        ry=lambda q, a: _g1(_clifford(a, {0: None, 1: "SQRT_Y", 2: "Y", 3: "SQRT_Y_DAG"}, "ry"), q),
        rx=lambda q, a: _g1(_clifford(a, {0: None, 1: "SQRT_X", 2: "X", 3: "SQRT_X_DAG"}, "rx"), q),
        measure=_measure,
        measure_array=lambda qs: [_measure(q) for q in qs],
        collect_measurements=lambda ms: [False for _ in ms],
        discard=_discard,
        discard_array=lambda qs: [_discard(q) for q in qs],
        reset=_not_on_accepted_path("quantum.reset"),
        Measurement=Measurement,
        qubit_type=Qubit,
    )

    def zz_phase(a: Qubit, b: Qubit, angle: float) -> None:
        name = _clifford(angle, {0: None, 1: "SQRT_ZZ", 2: "ZZ", 3: "SQRT_ZZ_DAG"}, "zz_phase")
        if name == "ZZ":
            _g1("Z", a)
            _g1("Z", b)
        elif name is not None:
            _builder().g2(name, a.index, b.index)

    qsystem = _module("guppylang.std.qsystem", zz_phase=zz_phase)
    angles = _module("guppylang.std.angles", pi=math.pi, angle=float)
    mem = _module("guppylang.std.mem", mem_swap=_mem_swap)
    builtins = _module(
        "guppylang.std.builtins",
        array=_array,
        nat=int,
        comptime=lambda x: x,
        exit=_exit,
        owned=None,
        output=lambda *_a: None,
        Function=None,
        result=lambda *_a: None,
    )
    std = _module("guppylang.std", quantum=quantum, qsystem=qsystem, angles=angles, mem=mem,
                  builtins=builtins)
    guppylang = _module("guppylang", guppy=_Guppy(), std=std)
    common = _module(
        "guppy_qec.common",
        broadcast=_broadcast,
        collect_measurements=lambda _ms: 0,
        get_bit=lambda value, i: (int(value) >> int(i)) & 1,
        get_parity=lambda value: int(value).bit_count() & 1,
        reset=_not_on_accepted_path("common.reset"),
    )
    steane_seed = _module(
        "guppy_qec.steane",
        __path__=[],
        run_prepare_t=_not_on_accepted_path("cultivation from a Steane seed"),
        run_prepare_t_proxy=_not_on_accepted_path("cultivation from a Steane seed"),
    )
    return {
        "guppylang": guppylang,
        "guppylang.std": std,
        "guppylang.std.quantum": quantum,
        "guppylang.std.qsystem": qsystem,
        "guppylang.std.angles": angles,
        "guppylang.std.mem": mem,
        "guppylang.std.builtins": builtins,
        "guppy_qec": _module("guppy_qec", __path__=[], common=common),
        "guppy_qec.common": common,
        "guppy_qec.steane": steane_seed,
        "guppy_qec.steane.static": _module("guppy_qec.steane.static", CodeBlock=CodeBlock),
    }


class _StripAnnotations(ast.NodeTransformer):
    """Guppy annotations (``CodeBlock @ owned``, ``array[T, n]``) carry no runtime meaning here."""

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
            arg.annotation = None
        node.returns = None
        self.generic_visit(node)
        return node

    def visit_AnnAssign(self, node: ast.AnnAssign):
        if node.value is None:
            return None
        return ast.copy_location(ast.Assign(targets=[node.target], value=node.value), node)


def _exec_source(path: Path, name: str, package: str) -> types.ModuleType:
    tree = _StripAnnotations().visit(ast.parse(path.read_text(), filename=str(path)))
    ast.fix_missing_locations(tree)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module.__package__ = package
    sys.modules[name] = module
    exec(compile(tree, str(path), "exec"), module.__dict__)
    return module


@contextlib.contextmanager
def _isolated_modules(stubs: dict[str, types.ModuleType]):
    saved = {name: sys.modules.get(name) for name in stubs}
    sys.modules.update(stubs)
    try:
        yield
    finally:
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


class Program:
    """One code's constants and preparation circuits, read from a guppy-qec source tree."""

    def __init__(self, code: str, source: Path = DEFAULT_SOURCE) -> None:
        self.code = code
        self.source = Path(source)
        constants: dict = {}
        exec((self.source / code / "static" / "code.py").read_text(), constants)
        exec((self.source / code / "static" / "opts.py").read_text(), constants)
        self.block_length: int = constants["BLOCK_LENGTH"]
        self.distance: int = constants["DISTANCE"]
        self.checks: tuple[int, ...] = tuple(constants["PARITY_CHECK_MATRIX"])
        self.logical: int = constants["LOGICAL_PAULI"]
        self.s_signature: int = constants["LOGICAL_S_SIGNATURE"]
        self.default_rus_limit: int = constants["DEFAULT_RUS_LIMIT"]
        self._spam, self._magic = _load_code_modules(self.source, code)

    def prepare_z(self, builder, data: list[int]) -> list[int]:
        """Record the accepted ``|0>`` preparation on ``data``; returns its verification bits."""
        return self._record(builder, self._spam._run_prepare_z__rus, data, 1)

    def prepare_t_proxy(self, builder, data: list[int]) -> list[int]:
        """Record the accepted direct ``|T>`` preparation's Clifford proxy; returns verification bits."""
        return self._record(builder, self._magic._run_prepare_t__rus_cultivation_proxy, data, 1, False, True)

    def _record(self, builder, fn, data: list[int], *args) -> list[int]:
        builder.recorded_measurements = []
        block = CodeBlock(QubitArray(Qubit(i) for i in data))
        _ACTIVE.append(builder)
        try:
            with _isolated_modules(_stub_modules()):
                retries = fn(block, *args)
        finally:
            _ACTIVE.pop()
        if retries != 0:
            raise RuntimeError(f"{self.code}: the recorded preparation was not the first attempt")
        if None in block.data:
            raise RuntimeError(f"{self.code}: the preparation left a data slot empty")
        # A preparation may replace a data qubit with a fresh one; the block continues on its final qubits.
        data[:] = [q.index for q in block.data]
        return builder.recorded_measurements


@cache
def _load_code_modules(source: Path, code: str) -> tuple[types.ModuleType, types.ModuleType]:
    package = f"guppy_qec.{code}"
    stubs = _stub_modules()
    stubs[package] = _module(package, __path__=[str(source / code)])
    stubs[f"{package}.static"] = _module(f"{package}.static", CodeBlock=CodeBlock)
    with _isolated_modules(stubs):
        spam = _exec_source(source / code / "spam.py", f"{package}.spam", package)
        magic = _exec_source(source / code / "magic.py", f"{package}.magic", package)
    return spam, magic
