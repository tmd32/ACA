"""State for one local MCP connection. No subprocesses, executable input or network."""

from __future__ import annotations

import asyncio
import secrets
from collections import OrderedDict
from pathlib import Path

from . import __version__
from .archive import pack, read_archive
from .codecs import RECIPES
from .core import (
    BLOCK,
    EXTENSION_GROUPS,
    FAMILIES,
    GROUP_SIZES,
    MIB,
    ACAError,
    Cancelled,
    Monitor,
    linked,
    parts,
    require,
)
from .distant import ALL_FEATURES
from .planner import plan
from .rules import kernels


class Workspace:
    """Limit the server to one local input tree and a separate output directory."""

    def __init__(
        self,
        input_root,
        output_root,
        *,
        allow_write=False,
        max_restore_mib=8192,
        allow_sampling=False,
    ):
        self.input, self.output = [Path(p).resolve(strict=True) for p in (input_root, output_root)]
        require(self.input.is_dir() and self.output.is_dir(), "Use existing directories")
        require(
            not self.output.is_relative_to(self.input)
            and not self.input.is_relative_to(self.output),
            "MCP roots must be disjoint",
        )
        require(
            self.input.parent != self.input and self.output.parent != self.output,
            "Choose dedicated directories, not filesystem roots",
        )
        require(max_restore_mib > 0, "Restore limit must be positive")
        self.max_restore_mib = max_restore_mib
        self.allow_write = allow_write
        self.allow_sampling = allow_sampling
        self.plans = OrderedDict()

    def status(self):
        return dict(
            version=__version__,
            allow_write=self.allow_write,
            allow_sampling=self.allow_sampling,
            max_evolution_rounds=6,
            shared_dict=True,
            auto=True,
            compact=True,
            structural=True,
            optimize=True,
            native_keys=hasattr(kernels, "unkeys"),
            native_rows=hasattr(kernels, "unrows"),
            native_tables=hasattr(kernels, "untable"),
            native_indexes=hasattr(kernels, "unranked"),
            native_integers=hasattr(kernels, "unintegers"),
            native_values=hasattr(kernels, "unvalues"),
            native_decimals=hasattr(kernels, "undecimals"),
            native_grids=hasattr(kernels, "ungrids"),
            native_units16=hasattr(kernels, "units16_frame"),
            native_units16_encoder=hasattr(kernels, "encode_units16"),
            native_surfaces=hasattr(kernels, "unsurface"),
            native_alphabets=hasattr(kernels, "alphabet_frame"),
            native_edits=hasattr(kernels, "assemble_edits"),
            native_midi=hasattr(kernels, "unmidi"),
            native_midi_encoder=hasattr(kernels, "midi_split"),
            native_mesh=hasattr(kernels, "unmesh"),
            native_mesh_encoder=hasattr(kernels, "mesh_filter"),
            native_shifts=hasattr(kernels, "unshifts"),
            native_shift_encoder=hasattr(kernels, "shift_candidates"),
            native_deflate=hasattr(kernels, "undeflate"),
            native_deflate_encoder=hasattr(kernels, "deflate_tokens"),
            native_precision=hasattr(kernels, "unprecision"),
            native_precision_encoder=hasattr(kernels, "precision_lags"),
            native_edit_search=hasattr(kernels, "edit_anchors"),
            native_remap_ranks=hasattr(kernels, "remap_ranks"),
            native_ranked_encoder=hasattr(kernels, "encode_ranked"),
            native_surfaces_encoder=hasattr(kernels, "encode_surface"),
            native_utf8=hasattr(kernels, "utf8_frame"),
            native_utf8_encoder=hasattr(kernels, "encode_utf8"),
            native_phrases=hasattr(kernels, "phrase_frame"),
            native_phrase_encoder=hasattr(kernels, "encode_phrases"),
            native_phrase_candidates=hasattr(kernels, "phrase_candidates"),
            native_phrase_tokens=hasattr(kernels, "unphrases"),
            native_signal=hasattr(kernels, "signal_frame"),
            native_tagged=hasattr(kernels, "tagged_frame"),
            native_notation=hasattr(kernels, "notation_frame"),
            native_landmarks=hasattr(kernels, "landmarks"),
            structure_features=list(ALL_FEATURES),
            native_templates=hasattr(kernels, "untemplate"),
            restore_cost_model=True,
            parallel_setup=True,
            fit=True,
            parallel_fit=True,
            native_words=hasattr(kernels, "word_frame"),
            native_word_encoder=hasattr(kernels, "encode_words"),
            native_word_order=hasattr(kernels, "word_order"),
            native_word_pipeline=hasattr(kernels, "pipeline_frame"),
            native_rank_pipeline=hasattr(kernels, "pipeline_frame"),
            native_frame_decode=hasattr(kernels, "frame_decode"),
            native_regions=hasattr(kernels, "unregions"),
            native_lanes=hasattr(kernels, "unlanes"),
            decoder_choices=["auto", "stream", "native"],
            file_frames=True,
            member_receipts=True,
            group_sizes_mib=list(GROUP_SIZES),
            restore_memory_mib=512,
            optimized_pack_memory_mib=2048,
            max_group_workers=8,
            max_restore_mib=self.max_restore_mib,
            block_bytes=BLOCK,
            recipes=list(RECIPES),
            rule_guide="aca://guide/rules",
            native_kernels=kernels is not None,
            native_fields=hasattr(kernels, "fields"),
            infer_fields=True,
            infer_structures=True,
            cross_file=True,
            solid=True,
            solid_group_bytes=8 * BLOCK,
            long_range=True,
            long_group_bytes=128 * BLOCK,
            single_decode_solid=True,
            native_cdc=hasattr(kernels, "boundaries"),
            cross_file_parents=128,
            deep_recipe="zstd-19",
            native_columns=hasattr(kernels, "uncolumns"),
            native_pages=hasattr(kernels, "unpages"),
            families=list(FAMILIES),
            extension_groups=sorted(EXTENSION_GROUPS),
            max_sample_mib=128,
            plan_retention=16,
            scope="Relative input directories. Bare archive and restore names in output root.",
            privacy="Analysis returns aggregate statistics. List returns member names.",
            mode="One operation at a time. Plans and jobs expire on disconnect.",
        )

    def sources(self, names):
        require(1 <= len(names) <= 64, "Choose 1 to 64 input directories")
        roots = []
        for name in names:
            path = self.input
            require(not linked(path.lstat()), "Changed input root")
            for item in [] if name == "." else parts(name):
                path = path / item
                require(not linked(path.lstat()), "Linked path components are not allowed")
            require(path.resolve(strict=True).is_relative_to(self.input), "Outside input scope")
            roots.append(path)
        return roots

    def output_file(self, name, *, archive=True):
        require(
            not linked(self.output.lstat()) and self.output.resolve(strict=True) == self.output,
            "Changed output root",
        )
        require(len(parts(name)) == 1 and len(name) <= 200, "Choose a short bare filename")
        if archive:
            require(name.endswith(".aca"), "Expected a .aca filename")
        path = self.output / name
        require(
            path.resolve().parent == self.output and not path.is_symlink(),
            "Linked output not allowed",
        )
        return path

    def measure(self, monitor, mode, sources, **opts):
        result = plan(self.sources(sources), mode=mode, monitor=monitor, **opts)
        if mode == "plan":
            key = secrets.token_hex(10)
            self.plans[key] = (tuple(sources), result)
            if len(self.plans) > 16:
                self.plans.popitem(last=False)
            return dict(result, plan_id=key)
        return result

    def create(self, monitor, plan_id, archive, workers, pack_memory_mib=None):
        require(self.allow_write, "Server is read-only")
        require(plan_id in self.plans, "Unknown or expired plan. Call aca_plan.")
        names, policy = self.plans[plan_id]
        result = pack(
            self.sources(names),
            self.output_file(archive),
            policy,
            workers=workers,
            monitor=monitor,
            pack_memory_mib=pack_memory_mib,
        )
        return dict(result, archive=archive, verified=False)

    def fit(self, monitor, first, second, archive, max_bytes, group_workers=1, memory_mib=512):
        from .fit import fit

        require(self.allow_write, "Server is read-only")
        files = tuple(self.output_file(x) for x in (first, second, archive))
        result = fit(
            [files], max_bytes, monitor, group_workers=group_workers, memory_mib=memory_mib
        )
        picks = result.pop("choices")
        return dict(
            result, archive=archive, groups=len(picks), from_second=sum(p["picked"] for p in picks)
        )

    def archive(self, monitor, mode, archive, *, destination=None, **opts):
        if mode == "restore":
            require(self.allow_write, "Server is read-only")
            opts["destination"] = self.output_file(destination, archive=False)
            opts["max_bytes"] = self.max_restore_mib * MIB
        return read_archive(self.output_file(archive), mode=mode, monitor=monitor, **opts)


class Jobs:
    """Single-flight execution with cooperative cancellation at file/block boundaries."""

    def __init__(self):
        self.history = OrderedDict()
        self.task = None
        self.monitor = None

    async def run(self, background, op, *args, **kwargs):
        require(
            self.task is None or self.task.done(), "Busy. Poll or cancel the current job first."
        )
        key = secrets.token_hex(8)
        state = self.history[key] = dict(job_id=key, state="running", progress={})
        if len(self.history) > 16:
            self.history.popitem(last=False)
        monitor = self.monitor = Monitor(lambda update: state.update(progress=update))

        async def execute():
            try:
                result = await asyncio.to_thread(op, monitor, *args, **kwargs)
                state.update(state="done", result=result)
            except Cancelled:
                state.update(state="cancelled")
            except ACAError as exc:
                state.update(state="failed", error=str(exc))
            except OSError as exc:
                state.update(state="failed", error=f"Local I/O failed ({type(exc).__name__})")
            except Exception as exc:
                state.update(state="failed", error=f"Operation failed ({type(exc).__name__})")

        self.task = asyncio.create_task(execute())
        if background:
            return dict(job_id=key, state="running")
        try:
            await asyncio.shield(self.task)
        except asyncio.CancelledError:
            monitor.stop.set()
            raise
        if state["state"] == "failed":
            raise ACAError(state["error"])
        return state.get("result", dict(state))

    def poll(self, key, cancel=False):
        require(key in self.history, "Unknown job")
        state = self.history[key]
        if cancel and state["state"] == "running":
            self.monitor.stop.set()
            return dict(job_id=key, state="cancellation_requested")
        return dict(state)
