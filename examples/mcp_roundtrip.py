"""An actual MCP client talking to a new, scoped ACA server over stdio."""

import asyncio
import json
import random
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl


async def call(session, name, **arguments):
    reply = await session.call_tool(name, arguments)
    if reply.isError:
        raise RuntimeError(reply.content[0].text)
    data = reply.structuredContent
    if data.get("state") == "running":
        while data["state"] == "running":
            await asyncio.sleep(0.1)
            reply = await session.call_tool("aca_job", {"job_id": data["job_id"]})
            if reply.isError:
                raise RuntimeError(reply.content[0].text)
            data = reply.structuredContent
        if data["state"] != "done":
            raise RuntimeError(data)
        return data["result"]
    return data


async def main():
    with TemporaryDirectory(prefix="aca-example-") as temp:
        work = Path(temp)
        source, output = work / "input", work / "output"
        source.mkdir()
        output.mkdir()
        for version in ("v1", "v2"):
            d = source / version
            d.mkdir()
            (d / "sample.jsonl").write_bytes(b'{"n":1234}\n' * 8192)
        related = source / "related"
        related.mkdir()
        original = random.Random(81).randbytes(65536)
        newer = bytearray(original)
        newer[12::32] = bytes(len(newer[12::32]))
        (related / "a.bin").write_bytes(original)
        (related / "b.bin").write_bytes(newer)
        snapshots = source / "snapshots"
        snapshots.mkdir()
        inserted = original[:5000] + b"new bytes" + original[5000:]
        (snapshots / "a.bin").write_bytes(original)
        (snapshots / "b.bin").write_bytes(inserted)
        tables = source / "tables"
        tables.mkdir()
        observations = b"time\tmeter\tchannel\tpower\r\n" + b"".join(
            f"{i:08d}\t{i % 37:06d}\t{('x', 'y', 'z')[i % 3]}\t{i // 10}.{i % 10:02d}\r\n".encode()
            for i in range(3000)
        )
        (tables / "log.tsv").write_bytes(observations)
        catalog = source / "catalog"
        catalog.mkdir()
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA page_size=1024")
            db.execute("CREATE TABLE costs(project,code,price,unit)")
            db.execute("CREATE INDEX lookup ON costs(project,code)")
            rng = random.Random(160)
            for i in range(3800):
                k = rng.randrange(52)
                db.execute(
                    "INSERT INTO costs VALUES(?,?,?,?)",
                    (i // 53, k, k + 0.125 if k % 2 else k % 25, k % 7),
                )
            db.commit()
            baseline = db.serialize()
        (catalog / "costs.sqlite").write_bytes(baseline)
        (catalog / "excluded.txt").write_text("other member", encoding="utf8")
        meter = source / "meter"
        meter.mkdir()
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA page_size=1024")
            db.execute("CREATE TABLE readings(seq,change,quality)")
            db.executemany(
                "INSERT INTO readings VALUES(?,?,?)",
                ((17000 + i * 11, i - 1800, None if i % 7 else -i) for i in range(4300)),
            )
            db.commit()
            numeric = db.serialize()
        (meter / "readings.db").write_bytes(numeric)
        events = source / "events"
        events.mkdir()
        rng = random.Random(421)
        batch = (
            b"["
            + b",\n".join(
                b'{"site":"terminal-%03d","color":"channel-%03d","sector":%d}'
                % (rng.randrange(46), rng.randrange(117), rng.randrange(29))
                for _ in range(3200)
            )
            + b"]"
        )
        (events / "signals.json").write_bytes(batch)
        traces = source / "traces"
        traces.mkdir()
        points = (
            b"["
            + b",\n".join(
                b'{"x":42.%06d0000000%02d,"y":-108.%06d0000000%02d}'
                % (123000 + i * 23, rng.randrange(80), 450000 + i * 17, rng.randrange(80))
                for i in range(1650)
            )
            + b"]"
        )
        (traces / "points.json").write_bytes(points)
        paths = source / "paths"
        paths.mkdir()

        def coordinate():
            x = (rng.randrange(1, 500_000) * 10**6 + 10240) // 20480
            text = b"%d.%06d" % divmod(x, 10**6)
            return text.rstrip(b"0").rstrip(b".")

        segments = [b"[" + coordinate() + b"," + coordinate() + b"]" for _ in range(1120)]
        route_data = b"[" + b", ".join(segments + segments[::-1]) + b"]"
        (paths / "route.json").write_bytes(route_data)
        texts = source / "texts"
        texts.mkdir()
        alphabet = [chr(0xAC00 + i) for i in range(410)]
        weights = [1 / (i + 1) ** 0.61 for i in range(len(alphabet))]
        text = "".join(random.Random(381).choices(alphabet, weights=weights, k=56000))
        (texts / "hangul.txt").write_bytes(text.encode("utf-8"))
        pairs = source / "pairs"
        pairs.mkdir()
        r = random.Random(522)
        codes = r.sample(range(65536), 1234)
        values = r.choices(codes, weights=[(i + 1) ** -0.87 for i in range(len(codes))], k=140000)
        column = b"".join(x.to_bytes(2, "little") for x in values) + b"\xfd"
        (pairs / "column.bin").write_bytes(column)
        params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "aca",
                "mcp",
                "--input-root",
                str(source),
                "--output-root",
                str(output),
                "--allow-write",
                "--allow-sampling",
            ],
        )
        # A local callback stands in for the client's model. Only aggregate scores cross stdio.
        feedback = []

        async def suggest(context, request):
            text = request.messages[0].content.text
            assert "sample.jsonl" not in text and "1234}" not in text
            feedback.append(text)
            candidates = (
                [{"ops": [{"op": "lanes", "width": 11}], "level": 12}] if len(feedback) == 1 else []
            )
            return types.CreateMessageResult(
                role="assistant",
                model="local-example",
                content=types.TextContent(type="text", text=json.dumps(candidates)),
            )

        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer, sampling_callback=suggest) as session:
                await session.initialize()
                tools = await session.list_tools()
                guide = await session.read_resource(AnyUrl("aca://guide/skill"))
                assert "aca_plan" in guide.contents[0].text
                status = await call(session, "aca_status")
                assert (
                    status["compact"]
                    and status["member_receipts"]
                    and status["restore_cost_model"]
                    and status["parallel_setup"]
                    and status["fit"]
                    and status["structural"]
                    and status["optimize"]
                    and status["parallel_fit"]
                    and status["optimized_pack_memory_mib"] == 2048
                    and {
                        "records",
                        "schema",
                        "predict",
                        "tables",
                        "indexes",
                        "integers",
                        "values",
                        "decimals",
                        "grids",
                        "phrases",
                        "utf8",
                        "units16",
                    }
                    <= set(status["structure_features"])
                    and "native_units16" in status
                    and "native_units16_encoder" in status
                    and "native_utf8" in status
                    and "native_utf8_encoder" in status
                    and "native_phrase_encoder" in status
                    and "native_phrase_tokens" in status
                    and "native_phrases" in status
                    and "native_indexes" in status
                    and "native_integers" in status
                    and "native_values" in status
                    and "native_decimals" in status
                    and "native_grids" in status
                    and status["auto"]
                    and status["shared_dict"]
                    and status["allow_sampling"]
                )
                # Offer one seed and let the measured search discard it when it loses.
                proposal = {"ops": [{"op": "predict", "taps": [[11, 1]]}], "level": 3}
                rule_test = await call(session, "aca_rule_check", program=proposal)
                assert rule_test["round_trip"]
                result = await call(
                    session,
                    "aca_plan",
                    sources=["v1", "v2"],
                    goal="smallest",
                    rules={"text": [proposal]},
                    evolve=2,
                    agent_feedback=True,
                    auto=True,
                    compact=True,
                    sample_mib=1,
                    background=False,
                )
                assert len(feedback) == 2 and "trial_bytes" in feedback[-1]
                archive = "example.aca"
                out = await call(session, "aca_pack", plan_id=result["plan_id"], archive=archive)
                other = await call(
                    session,
                    "aca_plan",
                    sources=["v1", "v2"],
                    compact=True,
                    sample_mib=1,
                    background=False,
                )
                assert "setup_ns_mib" in other["routes"]["text"]
                winner = other["groups"]["text"]["route_trial"]["winner"]
                assert winner["estimated_bytes"] > 0 and winner["estimated_ns"] > 0
                regular = await call(
                    session, "aca_pack", plan_id=other["plan_id"], archive="regular.aca"
                )
                assert "cost_trials" in regular
                fit_result = await call(
                    session,
                    "aca_fit",
                    first="regular.aca",
                    second=archive,
                    archive="selected.aca",
                    max_bytes=out["archive_bytes"],
                    group_workers=4,
                    memory_mib=512,
                )
                assert (
                    fit_result["verified"]
                    and fit_result["archive_bytes"] <= out["archive_bytes"]
                    and fit_result["group_workers"] == 4
                    and fit_result["scheduled_estimate_ns"]
                    <= fit_result["serial_choice_estimate_ns"]
                )
                structural = await call(
                    session,
                    "aca_plan",
                    sources=["related"],
                    structural=True,
                    sample_mib=1,
                    cdc=False,
                    file_frames=True,
                    background=False,
                )
                delta = await call(
                    session, "aca_pack", plan_id=structural["plan_id"], archive="distant.aca"
                )
                assert delta["predictions"]["blocks"] == 1
                checked = await call(session, "aca_verify", archive="distant.aca")
                assert checked["verified"] and checked["archive_verified"]
                member = await call(
                    session,
                    "aca_restore",
                    archive="distant.aca",
                    destination="only",
                    member="related/b.bin",
                )
                assert member["predicted_blocks"] == 1
                assert member["verified"] and member["verification_scope"] == "archive"
                partial = await call(
                    session,
                    "aca_restore",
                    archive="distant.aca",
                    destination="repeat",
                    member="related/b.bin",
                    receipt=checked["member_receipt"],
                )
                assert partial["selected_verified"] and partial["verification_scope"] == "member"
                assert not partial["verified"] and not partial["archive_verified"]
                assert partial["decoded_predictions"] == 1 and partial["stream_sha256"] is None
                assert (output / "repeat/related/b.bin").read_bytes() == newer
                assert not (output / "repeat/related/a.bin").exists()
                assert (output / "only" / "related" / "b.bin").read_bytes() == newer
                assert not (output / "only" / "related" / "a.bin").exists()
                optimized = await call(
                    session,
                    "aca_plan",
                    sources=["snapshots"],
                    optimize=True,
                    features=["predict"],
                    file_frames=True,
                    cdc=False,
                    sample_mib=1,
                    background=False,
                )
                ac11 = await call(
                    session,
                    "aca_pack",
                    plan_id=optimized["plan_id"],
                    archive="snapshots.aca",
                    pack_memory_mib=256,
                )
                assert (
                    ac11["predictions"]["changed_lengths"] == 1 and ac11["pack_memory_mib"] == 256
                )
                result11 = await call(
                    session,
                    "aca_restore",
                    archive="snapshots.aca",
                    destination="inserted",
                    member="snapshots/b.bin",
                    decoder="stream",
                )
                assert result11["verified"] and result11["prefix_blocks"] == 1
                assert (output / "inserted/snapshots/b.bin").read_bytes() == inserted
                assert not (output / "inserted/snapshots/a.bin").exists()
                grid = await call(
                    session,
                    "aca_plan",
                    sources=["tables"],
                    features=["tables"],
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert grid["routes"]["ext.tsv"]["kind"] == "table"
                tables_out = await call(
                    session, "aca_pack", plan_id=grid["plan_id"], archive="table.aca"
                )
                assert tables_out["optimization_trials"]["table"]["selected_groups"] == 1
                result12 = await call(
                    session,
                    "aca_restore",
                    archive="table.aca",
                    destination="columns",
                    member="tables/log.tsv",
                )
                assert (
                    result12["verified"]
                    and (output / "columns/tables/log.tsv").read_bytes() == observations
                )
                index_plan = await call(
                    session,
                    "aca_plan",
                    sources=["catalog"],
                    features=["indexes"],
                    goal="fast",
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert index_plan["routes"]["ext.sqlite"]["indexes"]
                database = await call(
                    session, "aca_pack", plan_id=index_plan["plan_id"], archive="catalog.aca"
                )
                assert database["optimization_trials"]["indexes"]["selected_groups"] == 1
                result13 = await call(
                    session,
                    "aca_restore",
                    archive="catalog.aca",
                    destination="one",
                    member="catalog/costs.sqlite",
                )
                assert result13["verified"]
                assert (output / "one/catalog/costs.sqlite").read_bytes() == baseline
                assert not (output / "one/catalog/excluded.txt").exists()
                stale = await session.call_tool(
                    "aca_restore",
                    {
                        "archive": "catalog.aca",
                        "destination": "rejected",
                        "member": "catalog/costs.sqlite",
                        "receipt": checked["member_receipt"],
                        "background": False,
                    },
                )
                assert stale.isError and not (output / "rejected").exists()
                integer_plan = await call(
                    session,
                    "aca_plan",
                    sources=["meter"],
                    features=["integers"],
                    goal="fast",
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert integer_plan["routes"]["ext.db"]["integers"]
                readings = await call(
                    session, "aca_pack", plan_id=integer_plan["plan_id"], archive="meters.aca"
                )
                assert readings["optimization_trials"]["integers"]["integer_columns"] >= 1
                result14 = await call(
                    session, "aca_restore", archive="meters.aca", destination="meter-output"
                )
                assert result14["verified"]
                assert (output / "meter-output/meter/readings.db").read_bytes() == numeric
                value_plan = await call(
                    session,
                    "aca_plan",
                    sources=["events"],
                    features=["values"],
                    goal="fast",
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert value_plan["routes"]["ext.json"]["values"]
                tokens = await call(
                    session, "aca_pack", plan_id=value_plan["plan_id"], archive="events.aca"
                )
                assert tokens["optimization_trials"]["values"]["value_columns"] >= 1
                result15 = await call(
                    session, "aca_restore", archive="events.aca", destination="events-output"
                )
                assert result15["verified"]
                assert (output / "events-output/events/signals.json").read_bytes() == batch
                decimal_plan = await call(
                    session,
                    "aca_plan",
                    sources=["traces"],
                    features=["decimals"],
                    goal="fast",
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert decimal_plan["routes"]["ext.json"]["decimals"]
                grids = await call(
                    session, "aca_pack", plan_id=decimal_plan["plan_id"], archive="traces.aca"
                )
                assert grids["optimization_trials"]["decimals"]["decimal_columns"] >= 1
                result16 = await call(
                    session, "aca_restore", archive="traces.aca", destination="traces-output"
                )
                assert result16["verified"]
                assert (output / "traces-output/traces/points.json").read_bytes() == points
                path_plan = await call(
                    session,
                    "aca_plan",
                    sources=["paths"],
                    features=["grids"],
                    goal="fast",
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert path_plan["routes"]["ext.json"]["grids"]
                coded = await call(
                    session, "aca_pack", plan_id=path_plan["plan_id"], archive="paths.aca"
                )
                assert coded["optimization_trials"]["grids"]["row_references"] > 1000
                result17 = await call(
                    session, "aca_restore", archive="paths.aca", destination="paths-output"
                )
                assert result17["verified"]
                assert (output / "paths-output/paths/route.json").read_bytes() == route_data
                utf_plan = await call(
                    session,
                    "aca_plan",
                    sources=["texts"],
                    features=["utf8", "phrases"],
                    goal="smallest",
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert next(iter(utf_plan["routes"].values()))["utf8"]
                utf = await call(
                    session, "aca_pack", plan_id=utf_plan["plan_id"], archive="texts.aca"
                )
                assert utf["solid_methods"] == {"utf8_zstd": 1}
                result18 = await call(
                    session, "aca_restore", archive="texts.aca", destination="texts-output"
                )
                assert result18["verified"]
                assert (output / "texts-output/texts/hangul.txt").read_bytes() == text.encode(
                    "utf-8"
                )
                pair_plan = await call(
                    session,
                    "aca_plan",
                    sources=["pairs"],
                    features=["units16"],
                    goal="smallest",
                    sample_mib=1,
                    by_extension=True,
                    background=False,
                )
                assert next(iter(pair_plan["routes"].values()))["units16"]
                encoded = await call(
                    session, "aca_pack", plan_id=pair_plan["plan_id"], archive="pairs.aca"
                )
                assert encoded["solid_methods"] == {"units16_zstd": 1}
                result19 = await call(
                    session, "aca_restore", archive="pairs.aca", destination="pairs-output"
                )
                assert result19["verified"]
                assert (output / "pairs-output/pairs/column.bin").read_bytes() == column
                archive = "selected.aca"
                checked = await call(session, "aca_verify", archive=archive, group_workers=2)
                restored = await call(
                    session,
                    "aca_restore",
                    archive=archive,
                    destination="recovered",
                    member="v2/sample.jsonl",
                    memory_mib=128,
                    group_workers=8,
                )
                equal = (output / "recovered/v2/sample.jsonl").read_bytes() == (
                    source / "v2/sample.jsonl"
                ).read_bytes()
                assert checked["group_workers"] == 2 and restored["group_workers"] == 8
                assert equal and checked["verified"] and out["references"] == 1
                assert restored["decoded_groups"] == out["solid_groups"] == 1
                print(
                    json.dumps(
                        dict(
                            version=status["version"],
                            tool_count=len(tools.tools),
                            units16_decoders=result19["decoder_counts"],
                            units16_verified=result19["verified"],
                            utf8_decoders=result18["decoder_counts"],
                            utf8_verified=result18["verified"],
                            predicted_blocks=member["predicted_blocks"],
                            prefix_blocks=result11["prefix_blocks"],
                            table_decoders=result12["decoder_counts"],
                            table_verified=result12["verified"],
                            index_decoders=result13["decoder_counts"],
                            index_verified=result13["verified"],
                            integer_decoders=result14["decoder_counts"],
                            integer_verified=result14["verified"],
                            value_decoders=result15["decoder_counts"],
                            value_verified=result15["verified"],
                            decimal_decoders=result16["decoder_counts"],
                            decimal_verified=result16["verified"],
                            grid_decoders=result17["decoder_counts"],
                            grid_verified=result17["verified"],
                            fit_bytes=fit_result["archive_bytes"],
                            estimated_bytes=winner["estimated_bytes"],
                            parallel_setup=restored["parallel_setup"],
                            recipes=result["recipes"],
                            program_blocks=out["program_blocks"],
                            sampling_calls=len(feedback),
                            routes=result["routes"],
                            decoder_counts=restored["decoder_counts"],
                            rules_tested=result["groups"]["text"]["evolution"]["evaluated"],
                            dictionaries=out["dictionary_count"],
                            memory_mib=restored["memory_mib"],
                            decoded_groups=restored["decoded_groups"],
                            bytes_in=out["logical_bytes"],
                            bytes_out=out["archive_bytes"],
                            verified=checked["verified"],
                            selected_file_equal=equal,
                        ),
                        indent=2,
                    )
                )


if __name__ == "__main__":
    asyncio.run(main())
