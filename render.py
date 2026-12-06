"""Generate inline vector figures and tables from the locked textproto subset."""

from collections import defaultdict
from pathlib import Path
import shlex
from statistics import median
import sys

first_reapi = 3
repeat_reapi = 4
xet_run = 1
slate_run = 2
packed = "crova-packed-production-streaming"
engines = {
    "crova-baseline": "Crova baseline", "crova": "Crova candidate",
    "buildbarn": "Buildbarn", "nativelink": "NativeLink plain",
    "nativelink-verified": "NativeLink verified",
}
workloads = ("high-overlap", "low-overlap", "parquet", "safetensors")
rows = defaultdict(list)

for line in Path(sys.argv[1]).read_text().splitlines():
    if not line.startswith("samples { "):
        continue
    fields = shlex.split(line)[2:-1]
    row = dict(zip((field.removesuffix(":") for field in fields[::2]), fields[1::2]))
    rows[int(row["run"]), row["engine"], row["workload"], row["operation"]].append(row)


def samples(run, engine, workload, operation, count):
    group = rows[run, engine, workload, operation]
    if len(group) != count:
        raise ValueError(f"{run}: expected {count} samples for {engine}/{workload}/{operation}")
    return group


def latency(group):
    return median(int(row["elapsed_ns"]) for row in group) / 1e6


def throughput(group):
    return median(int(row["logical_bytes"]) * 1e9 / int(row["elapsed_ns"]) / 2**20 for row in group)


def table(head, body):
    align = "l" + "r" * (len(head) - 1)
    print(r"\begin{tabular}{" + align + "}")
    print(" & ".join(head) + r"\\\hline")
    for row in body:
        print(" & ".join(row) + r"\\")
    print(r"\end{tabular}")


def bar(label, value, maximum, fmt=".1f", color="crova"):
    print(r"\noindent\makebox[36mm][l]{" + label + "}"
          + r"{\color{" + color + r"}\rule{" + f"{value / maximum * 83:.2f}"
          + r"mm}{2.5mm}}\enspace " + format(value, fmt) + r"\par")


def macro(name, render):
    print(f"\\newcommand{{\\{name}}}{{%")
    render()
    print("}")


def ingest_bars():
    for workload in workloads:
        print(r"\medskip\textbf{" + workload + r"}\par")
        for engine, label, color in ((packed, "Crova streaming", "crova"), ("xet", "Xet", "upstream")):
            value = throughput(samples(xet_run, engine, workload, "ingest", 5))
            bar(label, value, 350, color=color)
    print(r"\smallskip\small First ingest, MiB/s. Target: 190 MiB/s.")


def ingest_table():
    table(("Engine", "High overlap", "Low overlap", "Parquet", "Safetensors"),
          ((label, *(f"{throughput(samples(slate_run, engine, w, 'ingest', 5)):.1f}" for w in workloads))
           for engine, label in ((packed, "Crova streaming"), ("git-lfs", "Git LFS"), ("xet", "Xet"),
                                 ("dvc", "DVC"), ("restic", "restic"), ("borg", "Borg"))))


def revision_table():
    records = []
    for w in workloads:
        values = [f"{throughput(samples(xet_run, e, w, 'revision_ingest', 5)):.1f}" for e in (packed, "xet")]
        values += [f"{median(int(s['allocated_bytes']) for s in samples(xet_run, e, w, 'cas_allocated_file_bytes', 5)) / 2**20:.2f}"
                   for e in (packed, "xet")]
        records.append((w, *values))
    table(("Workload", "Crova MiB/s", "Xet MiB/s", "Crova MiB", "Xet MiB"), records)


def reapi_summary():
    records = []
    for engine, label in engines.items():
        first = latency(samples(first_reapi, engine, "1048576", "bytestream_write", 12))
        repeat = latency(samples(repeat_reapi, engine, "1048576", "bytestream_write", 30))
        records.append((label, f"{first:.3f}", f"{repeat:.3f}", f"{1000 / repeat:.1f}"))
    table(("Endpoint", "12 rounds (ms)", "30 rounds (ms)", "30 rounds (MiB/s)"), records)


def paired_plot():
    for run, count in ((first_reapi, 12), (repeat_reapi, 30)):
        baseline = samples(run, "crova-baseline", "1048576", "bytestream_write", count)
        verified = samples(run, "nativelink-verified", "1048576", "bytestream_write", count)
        delta = {int(s["round"]): int(s["elapsed_ns"]) for s in verified}
        delta = [(delta[int(s["round"])] - int(s["elapsed_ns"])) / 1e6 for s in baseline]
        print(r"\medskip\textbf{" + str(count) + r" paired rounds}\par")
        print(r"\setlength{\unitlength}{1mm}\begin{picture}(120,27)")
        print(r"\put(5,7){\line(1,0){108}}")
        for tick in range(0, 61, 10):
            print(r"\put(" + f"{5 + tick * 1.8},5" + r"){\makebox(0,0)[t]{\scriptsize " + str(tick) + "}}")
        for index, value in enumerate(delta):
            print(r"\put(" + f"{5 + value * 1.8:.2f},{9 + (index % 6) * 2.7:.2f}"
                  + r"){{\color{crova}\circle*{1.35}}}")
        print(r"\end{picture}\par")
        print(f"Crova wins {sum(v > 0 for v in delta)}/{count}. Median paired advantage: {median(delta):.2f} ms.\\par")


def slate_table():
    comparisons = ("buildbarn", "nativelink", "nativelink-verified")
    operations = (("Write", "bytestream_write"), ("FindMissing", "find_missing_hit_and_miss"),
                  ("First read", "bytestream_first_read"), ("Repeat read", "bytestream_repeat_read"),
                  ("Range read", "bytestream_range_read"))
    records = []
    for size_name, size in (("4 KiB", "4096"), ("1 MiB", "1048576"), ("16 MiB", "16777216")):
        for label, operation in operations:
            count = 150 if label == "FindMissing" else 30
            base = latency(samples(repeat_reapi, "crova-baseline", size, operation, count))
            cells = []
            for engine in comparisons:
                group = samples(repeat_reapi, engine, size, operation, count)
                cells.append(r"\textemdash" if all(row.get("unsupported") == "true" for row in group)
                             else f"{latency(group) / base:.2f}")
            records.append((f"{size_name} {label}", f"{base:.3f}", *cells))
    table(("Operation", "Crova ms", "Buildbarn", "NL plain", "NL verified"), records)


def profile():
    for operation, label in (("hash_cpu", "SHA-256 CPU"), ("hash", "SHA-256 elapsed"),
                             ("write", "Staged file write"), ("setup", "Temp-file setup"),
                             ("schedule", "Worker scheduling")):
        bar(label, latency(samples(repeat_reapi, "crova", "1048576", operation, 30)), 10, ".3f")


with Path(sys.argv[2]).open("w") as output:
    sys.stdout = output
    for name, render in (("IngestBars", ingest_bars), ("IngestTable", ingest_table),
                         ("RevisionTable", revision_table), ("ReapiSummary", reapi_summary),
                         ("PairedPlot", paired_plot), ("SlateTable", slate_table), ("ProfileBars", profile)):
        macro(name, render)
