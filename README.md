# Example Preference Lab

An offline workbook for small A/B layout decisions. Start with two draft options for each notice and explicitly state a few competing explanations for the same choices. After recording approved examples, the workbook can suggest one of the prepared drafts, propose one clarifying pair, or return the decision to a person. It preserves the scope and source of a choice so another editor can check it.

This candidate does not write new documents, ask a live person, infer unseen preferences, train or call a model, or publish material. It uses Python and SQLite from the standard library. [中文快速开始](QUICKSTART.zh-CN.md) · [Release notes](RELEASE_NOTES.md) · [Boundaries](BOUNDARIES.md) · [MIT License](LICENSE).

## Try the fictional workbook

Use Python 3.12 or 3.13. From the trusted, extracted source directory:

```sh
python -B examples/demo.py CHIRON_DEMO
```

Open `CHIRON_DEMO/00-start.html` locally. The command uses a new directory and refuses an existing one. It runs the actual CLI against original, invented workshop notices. It shows two plausible explanations, one discriminating question, the next notice, a hard exception, a separate project, contradictory evidence, a withdrawal, and recovery into a second local workspace. Three nonbinary answers and a context-only answer are replayed separately. The report links back to the candidate text, example source, and replay records.

A project with no active, authorized A/B evidence returns the decision to a person without proposing a follow-up. The scripted answer is an example. There is no measured change in reviewer time or agreement, no claim about real users, and no demonstration of a model learning style.

## Work outside the source tree

Use the workbook only with allowed material and a trusted local private working directory **outside any Git checkout**. Keep your source examples, returned receipts, database and snapshots there. Do not upload that directory. Ignoring files in Git is not a privacy boundary. Remove a demonstration from future advice with `withdraw`; the audit history and snapshots still retain prior records. Project matching prevents accidental mixing, not access by someone who can open your files.

To make a portable executable archive, from the trusted checkout run:

```sh
python -B tools/portable.py build . Chiron.pyz
python -B tools/portable.py install Chiron.pyz TRUSTED_SHA256 NEW_INSTALL_DIR
```

Use the printed local build digest for `TRUSTED_SHA256` or a digest independently verified from a known source. The installer refuses an existing destination, does not change PATH, and does not run the archive. From a private working directory outside the checkout, run `python -B /absolute/new-install-dir/Chiron.pyz --help` with your actual installed path. No registry package is used. To remove the installation, remove only the installation folder after preserving any private data you still need.

For the full set of arguments, use `python -B -m chiron_preferences --help` from the trusted source tree or the installed archive's `--help`. In particular:

- `init` locks a project workbook with a finite catalog of option pairs and their declared hypothesis predictions.
- `ingest` accepts authorized, project-matching example records. `advise` returns `SUGGEST`, `ASK`, or `HUMAN`. A suggestion names one provided option.
- `answer` requires the returned request and question IDs and an explicit project or named-context scope. “Both”, “neither” and “uncertain” are not evidence for either option.
- `source` exposes an active source record and its digest. `withdraw` removes its active influence. A contextual record requires the matching `--context` when inspected or withdrawn. `verify` replays the recorded state. `freeze` and `restore` move private history to a new workspace of the same project. See the [Chinese walkthrough](QUICKSTART.zh-CN.md) for direct commands.

```sh
python -B -m unittest discover -s tests -v
```

This source prerelease is distributed under the MIT License.
