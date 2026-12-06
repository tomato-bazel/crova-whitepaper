# Crova benchmark whitepaper

Crova is a content-addressed store for durable artifact ingest and remote build caching. The whitepaper explains the architecture, verification guarantees, and performance measured in the Boston benchmarks.

- [Download the current whitepaper (PDF)](https://github.com/tomato-bazel/crova-whitepaper/releases/download/whitepaper/crova-whitepaper.pdf)
- [Download the benchmark evidence for the results below (ZIP)](https://github.com/tomato-bazel/crova-whitepaper/releases/download/whitepaper/crova-benchmark-evidence-46e8a16773552809f9a2671ccdd009adfc1686434d7c7598115e6c38c259f1e2.zip)

The stable PDF can be refreshed. Each edition links to its exact evidence ZIP. The bundle above contains 6,780 sanitized benchmark samples, a protobuf schema, and methodology.

## Key results

| Boston workload | Crova | Comparison |
| --- | ---: | --- |
| Matched first ingest on XFS, four fixtures | **297.0–334.6 MiB/s** | Xet at 91.9–100.4 MiB/s. Crova exceeded the 190 MiB/s target on all four fixtures. |
| 1 MiB ByteStream writes, 30-round repeat | **11.930 ms** | Verified NativeLink at 22.377 ms and Buildbarn at 11.795 ms. |
| Paired 1 MiB writes with verification enabled on both engines | **42 wins in 42 rounds** | Crova versus verified NativeLink across both runs. |
| Full REAPI slate, 30-round repeat | **10–2 vs. Buildbarn** | Crova also went 11–4 versus plain NativeLink and 12–3 versus verified NativeLink. |

The ingest numbers are median logical throughput over five trials per fixture in the tested configurations. The REAPI score counts comparable operation-and-size medians, with unsupported cells excluded. Plain NativeLink accepted and published the wrong-digest probe. Crova and verified NativeLink rejected it before publication. The paper reports both NativeLink modes separately.

## Reproduce the charts

You need Python 3.9 or later, curl, unzip, shasum, and [Tectonic](https://tectonic-typesetting.github.io/). The evidence and reproduction files require no GitHub account or access to the Crova source repository. Tectonic may fetch its TeX bundle on the first build.

```sh
git clone https://github.com/tomato-bazel/crova-whitepaper.git
cd crova-whitepaper

digest=46e8a16773552809f9a2671ccdd009adfc1686434d7c7598115e6c38c259f1e2
curl -fL "https://github.com/tomato-bazel/crova-whitepaper/releases/download/whitepaper/crova-benchmark-evidence-${digest}.zip" -o evidence.zip
printf '%s  evidence.zip\n' "$digest" | shasum -a 256 -c -
unzip -o evidence.zip benchmarks.textproto -d evidence
python3 render.py evidence/benchmarks.textproto exhibits.tex
tectonic charts.tex
```

Open **`charts.pdf`** for the regenerated ingest bars, paired-write plot, profile bars, and tables. The generator uses the published per-trial samples and the same aggregation and plotting logic as the paper. The bundle's README defines the units, run numbers, and calculation methods.
