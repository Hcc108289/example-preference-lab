"""Replay original fictional workshop notices through the project's actual CLI."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys

from walkthrough import html

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).resolve().parent / "fixtures" / "notices.json"
ORDER = ("sample-one", "sample-two", "clarify", "next-notice", "exception", "other",
         "one-off", "conflict")
AGREE = {"sample-one", "sample-two", "exception", "other"}
FEATURES = ("when-where-first", "numbered-list")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def raw(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def put(path, body):
    with path.open("xb") as f:
        f.write(body)
    return path


def dump(path, body):
    return put(path, raw(body))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def cli(*args, rc=0):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONNOUSERSITE="1")
    env.pop("PYTHONPATH", None)
    p = subprocess.run([sys.executable, "-B", "-m", "chiron_preferences", *map(str, args)],
                       cwd=ROOT, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=25)
    check(p.returncode == rc, "unexpected " + str(args[0]) + ": " + p.stderr.decode())
    if rc:
        check(not p.stdout and bool(p.stderr), "expected an explicit refusal")
        return None
    check(not p.stderr, "unexpected diagnostic: " + p.stderr.decode())
    return json.loads(p.stdout)


def exemplar(story, name, layout):
    title, time_place, action = story["literals"][name]
    early, numbered = story["layouts"][layout]
    parts = (time_place, action) if early else (action, time_place)
    if numbered:
        parts = tuple(f"{i}. {text}" for i, text in enumerate(parts, 1))
    return {"title": title, "body": "\n".join(parts), "tags": [early, numbered]}


def story_options(story):
    pairs = {}
    for name in ORDER:
        tags = ("first-numbered", "late-plain") if name in AGREE else ("first-plain", "late-numbered")
        pairs[name] = [exemplar(story, name, x) for x in tags]
    return pairs


def profile(project, pairs):
    return {"schema": "chiron.profile.v1", "project": project,
            "catalog": [{"id": q, "a": pair[0]["title"] + "\n" + pair[0]["body"],
                         "b": pair[1]["title"] + "\n" + pair[1]["body"]} for q, pair in pairs.items()],
            "hypotheses": {
                FEATURES[0]: {q: "A" for q in pairs},
                FEATURES[1]: {q: ("A" if q in AGREE else "B") for q in pairs},
            },
            "exceptions": ["exception"]}


def make_demo(project, question, source, answer="A", context=None):
    return {"schema": "chiron.demo.v1", "project": project, "question": question, "source": source,
            "answer": answer, "context": context, "authorized": True}


def make_case(project, task, context=None, exception=False):
    return {"schema": "chiron.case.v1", "project": project, "task": task,
            "context": context, "exception": exception}


def prepare(out, pairs):
    originals, receipts, traces = (out / name for name in ("originals", "receipts", "traces"))
    for path in (originals, receipts, traces):
        path.mkdir()
    put(originals / "notices.json", FIX.read_bytes())
    workshop, exhibit = out / "workshop-local", out / "exhibit-local"
    profiles = {x: dump(originals / (x + ".profile.json"), profile(x, pairs)) for x in ("workshop", "exhibit")}
    sample = {q: dump(originals / (q + ".demo.json"), make_demo("workshop", q, "example-" + q))
              for q in ORDER[:2]}
    cases = {}
    sample_cases = {
        "first": make_case("workshop", "one-off"),
        "next": make_case("workshop", "next-notice"),
        "exception": make_case("workshop", "exception", exception=True),
        "exhibit": make_case("exhibit", "next-notice"),
        "only-this": make_case("workshop", "one-off", context="one-limited-event"),
    }
    for name, obj in sample_cases.items():
        cases[name] = dump(originals / (name + ".case.json"), obj)
    return originals, receipts, traces, workshop, exhibit, profiles, sample, cases


def decision(obj):
    return obj.get("decision", obj.get("advice", obj))


def status(obj):
    return decision(obj)["status"]


def request_id(obj):
    return obj["request"]


def question_id(obj):
    return decision(obj)["question"]


def answer_source(obj):
    return obj["recorded_source"]


def check_suggestion(obj, choice="A"):
    got = decision(obj)
    check(got["status"] == "SUGGEST" and got["choice"] == choice, "selected notice changed")


def replay(out, pairs):
    originals, receipts, traces, workshop, exhibit, profiles, sample, cases = prepare(out, pairs)

    def emit(slot, result):
        dump(receipts / (slot + ".json"), result)
        return result

    def init(ws, project="workshop", cases_to_load=True):
        cli("init", profiles[project], ws)
        if cases_to_load:
            for p in sample.values():
                cli("ingest", ws, project, p)

    def advise(ws, case, name=None, project="workshop", rc=0):
        result = cli("advise", ws, project, cases[case], rc=rc)
        return emit(name, result) if name else result

    def answer(ws, asked, reply, scope="project", name=None, rc=0):
        args = (ws, "workshop", request_id(asked), question_id(asked), reply, "--scope", scope)
        a = cli("answer", *args, rc=rc)
        return emit(name, a) if name else a

    init(workshop)
    init(exhibit, "exhibit", False)
    opening = advise(workshop, "first", "01-one-question")
    check(status(opening) == "ASK" and question_id(opening) == "clarify", "expected the informative pair")
    actual = decision(opening)["options"]
    check([actual["a"], actual["b"]] == [p["title"] + "\n" + p["body"] for p in pairs["clarify"]],
          "the offered pair differs from the displayed source")
    chosen = answer(workshop, opening, "A", name="02-scripted-answer")
    check_suggestion(chosen)
    source = answer_source(chosen)
    check(isinstance(source, str), "no traceable answer source was returned")
    answer(workshop, opening, "B", rc=2)

    current = advise(workshop, "next", "03-future-notice")
    check_suggestion(current)
    check(request_id(current) != request_id(opening) and current["reused"] is False,
          "the later advice is not a new task")
    check(source in decision(current)["sources"], "the decisive source is not cited")
    shown = pairs["next-notice"][0]
    check(decision(current)["selected_text"] == shown["title"] + "\n" + shown["body"],
          "selected candidate differs from the displayed report")
    reference = cli("source", workshop, "workshop", source)
    check(reference["source"]["question"] == "clarify" and reference["source"]["answer"] == "A"
          and reference["source"]["context"] is None and len(reference["sha256"]) == 64,
          "the source doesn't match the scripted clarification")
    dump(traces / "decisive-example.json", reference)
    dump(traces / "starting-examples.json", [cli("source", workshop, "workshop", "example-" + q)
                                           for q in ORDER[:2]])

    export = out / "fictional-snapshot"
    migrated = out / "migrated-workshop"
    emit("04-original-check", cli("verify", workshop, "workshop"))
    emit("05-export", cli("freeze", workshop, "workshop", export))
    cli("restore", export, "exhibit", out / "wrong-project", rc=2)
    emit("06-import", cli("restore", export, "workshop", migrated))
    restored = advise(migrated, "next", "07-restored-choice")
    same = ("status", "choice", "selected_text", "sources", "compatible")
    check(all(decision(restored)[k] == decision(current)[k] for k in same),
          "migration changed advice or its source")
    emit("08-restored-check", cli("verify", migrated, "workshop"))

    exception = advise(workshop, "exception", "09-exception")
    check(status(exception) == "HUMAN" and decision(exception)["reason"] == "exception", "exception did not stop advice")
    other = advise(exhibit, "exhibit", "10-other-project", project="exhibit")
    check(status(other) == "HUMAN" and not decision(other)["sources"]
          and not any(k in decision(other) for k in ("question", "choice", "options")),
          "empty project must abstain without reusing a preference or asking")
    advise(exhibit, "exhibit", project="workshop", rc=2)

    contra = dump(originals / "opposite.demo.json", make_demo("workshop", "clarify", "example-opposite", "B"))
    cli("ingest", workshop, "workshop", contra)
    conflict = advise(workshop, "next", "11-conflict")
    check(status(conflict) == "HUMAN" and decision(conflict)["reason"] == "conflict_or_unmodeled",
          "contradictory evidence was treated like a vote")
    cli("withdraw", workshop, "workshop", "example-opposite")
    check_suggestion(advise(workshop, "next", "12-after-conflict-withdrawal"))
    emit("13-withdraw-answer", cli("withdraw", workshop, "workshop", source))
    cli("source", workshop, "workshop", source, rc=2)
    cleared = advise(workshop, "next", "14-answer-withdrawn")
    check(status(cleared) in ("ASK", "HUMAN") and source not in decision(cleared)["sources"],
          "withdrawn preference continued to drive advice")
    if status(cleared) == "ASK":
        check(question_id(cleared) != "clarify", "an answered question was asked again")
    emit("15-readback", cli("verify", workshop, "workshop"))

    alternatives = {}
    for reply in ("BOTH", "NEITHER", "UNCERTAIN"):
        ws = out / ("branch-" + reply.lower())
        init(ws)
        probe = advise(ws, "next")
        check(question_id(probe) == "clarify", "different teaching question across equal ledgers")
        resolved = answer(ws, probe, reply, name="branch-" + reply.lower() + "-answer")
        check(status(resolved) == "HUMAN", "a nonbinary answer produced actionable advice")
        later = advise(ws, "next", "branch-" + reply.lower() + "-later")
        check(status(later) != "SUGGEST", "a nonbinary answer was generalized")
        alternatives[reply] = {"current": status(resolved), "future": status(later)}

    limited = out / "branch-limited"
    init(limited)
    one = advise(limited, "only-this", "branch-limited-ask")
    check(status(one) == "ASK", "expected an explicit one-off context to ask rather than adopt")
    context_reply = answer(limited, one, "A", scope="context", name="branch-limited-answer")
    context_source = answer_source(context_reply)
    cli("source", limited, "workshop", context_source, rc=2)
    scoped = cli("source", limited, "workshop", context_source, "--context", "one-limited-event")
    check(scoped["source"]["context"] == "one-limited-event", "context metadata did not survive")
    dump(traces / "context-limited-example.json", scoped)
    cli("withdraw", limited, "workshop", context_source, rc=2)
    limited_history = advise(limited, "only-this", "branch-limited-within")
    check_suggestion(limited_history)
    later = advise(limited, "next", "branch-limited-outside")
    check(status(later) != "SUGGEST", "one-off input was generalized")
    alternatives["CONTEXT"] = {"current": status(limited_history), "future": status(later)}

    raw_inputs = sorted(originals.glob("*.json"))
    evidence = {"fixture_sha256": sha(FIX), "synthetic": True, "real_model_or_people": False,
                "question": question_id(opening), "opening": status(opening), "answer_source": source,
                "next": status(current), "new_request": request_id(current), "first_request": request_id(opening),
                "exception": status(exception), "conflict": status(conflict),
                "other_project": status(other), "after_withdraw": status(cleared),
                "restored": status(restored), "branches": alternatives,
                "input_sha256": {p.name: sha(p) for p in raw_inputs},
                "receipt_sha256": {p.name: sha(p) for p in sorted(receipts.glob("*.json"))}}
    dump(out / "demo-evidence.json", evidence)
    return evidence


def page(evidence, pairs):
    after = "需重新澄清" if evidence["after_withdraw"] == "ASK" else "交还人工"
    other = "没有本项目证据，交还人工"
    labels = {"BOTH": "两稿都可", "NEITHER": "两稿都不行", "UNCERTAIN": "我还不确定"}
    paths = [(labels[a], "当前交还人工", "下一次没有沿用 A 或 B。") for a in labels]
    paths.append(("只适用于这一次", "只在这个上下文沿用", "另一份公告不沿用这条选择。"))
    return html({
        "result": "一次澄清后，同范围的下一稿可给建议。",
        "result_note": "示范脚本选稿 A。下一稿没有再向人追问；提交前仍由助教过目。",
        "options": pairs["clarify"],
        "question": "同一内容，你更愿意用哪一稿？稿 A 提前时间地点，稿 B 保留编号。两种可能的偏好在这里会给出不同答案。",
        "choice_note": "走查回答 A，并明确允许用于这个工作坊项目。由于两份旧示范都兼容两种解释，区分来自这次对照，不来自多数表决。",
        "next_heading": "保留时间地点在前，不强制编号",
        "selected": pairs["next-notice"][0],
        "next_note": "程序只在已有的两稿中提出一个选择，没有自动写稿或发送公告，也没有替人解释实际审美偏好。",
        "boundaries": [
            ("已标明例外", "临时变更，交还人工", "地点时间未定，建议先核对事实。偏好不能替代确认。"),
            ("互相矛盾", "保留冲突，交还人工", "同一判别对有相反证据；不取最近一票强行压过去。"),
            ("另一个项目", other, "新项目没有获准示范：不借用旧项目的选择，也不主动提问。"),
        ],
        "withdraw_note": "撤回分辨两种解释的那次回答后，旧选择不再生效："+after+"。审计历史仍保留；这不等于擦除原件。",
        "alternatives": paths,
        "sources": [
            ("本次澄清回放：引擎为什么选这对稿", "receipts/01-one-question.json"),
            ("决定性回答的原始记录与来源", "traces/decisive-example.json"),
            ("两条起始示范的来源", "traces/starting-examples.json"),
            ("下一稿的建议与来源 ID", "receipts/03-future-notice.json"),
            ("迁移后的建议", "receipts/07-restored-choice.json"),
            ("撤回后的建议状态", "receipts/14-answer-withdrawn.json"),
            ("只限当前情境的示范出处", "traces/context-limited-example.json"),
            ("可复算的试例清单与文件摘要", "demo-evidence.json"),
        ],
        "receipts_note": "迁移到同项目的新目录后，建议与来源列表相同。详细回执中的项目 ID 用来防止不小心串库，不代替操作系统的访问控制。",
        "privacy_note": "本页链接的是可公开的虚构样本。自己的工作区、真实示范和带旧记录的快照都应保存在仓库之外的私有目录，不要与源码一起上传。",
    })


def main():
    argv = ArgumentParser(description=__doc__)
    argv.add_argument("new_directory", type=Path)
    args = argv.parse_args()
    try:
        out = args.new_directory.resolve()
        out.mkdir()
        pairs = story_options(json.loads(FIX.read_bytes()))
        proof = replay(out, pairs)
        put(out / "00-start.html", page(proof, pairs).encode())
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        argv.exit(2, f"Demo did not finish: {error}\n")
    print("Demo complete. Open 00-start.html in the new output directory.")


if __name__ == "__main__":
    main()
