"""Run C4 on an initially unlabeled finite table. See README.md."""

import argparse
import csv
import fcntl
import hashlib
import io
import json
import math
from pathlib import Path
import secrets
import tempfile

import policy
import audit
import live_io
import laws
from learn import ROOT, PILOT, ACTIONS, batches, pilot

if not __debug__:
    raise RuntimeError("Enable assertions")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(obj):
    return hashlib.sha256(live_io.dump(obj).encode()).hexdigest()


def implementation():
    files = [
        "live.py",
        "live_io.py",
        "policy.py",
        "learn.py",
        "smooth.py",
        "audit.py",
        "laws.py",
        "local.py",
        "fit.cpp",
        "ard.hpp",
        "round4.py",
        "active.py",
        "expanded.py",
        "value.py",
        "archive4.jsonl",
        "crossfit.jsonl",
    ]
    return digest({k: live_io.sha(ROOT / k) for k in files})


def table(s, ids, values=None, source=None):
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["index", *s["columns"], "value"] + (["source"] if source else []))
    for i in ids:
        w.writerow(
            [i, *s["X"][i], "" if values is None else values[i]]
            + ([source[i]] if source else [])
        )
    return buf.getvalue()


def read_batch(path, s):
    ids = s["next"]
    vals = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, strict=True)
        require(
            next(rows, None) == ["index", *s["columns"], "value"], "wrong CSV header"
        )
        pending = set(ids)
        for row in rows:
            require(len(row) == len(s["columns"]) + 2, "wrong number of fields")
            i = int(row[0])
            require(i in pending, "unexpected or duplicate index")
            pending.remove(i)
            require(list(map(float, row[1:-1])) == s["X"][i], "changed coordinates")
            vals[i] = live_io.number(float(row[-1]))
    require(not pending, "incomplete batch; keep all readings and finish this batch")
    return [[i, vals[i]] for i in ids]


def payments(s):
    paid = {}
    for batch in s["ledger"]:
        for i, v in batch["readings"]:
            require(
                i not in paid and 0 <= i < len(s["X"]), "duplicate or invalid charge"
            )
            paid[i] = live_io.number(v)
    return paid


def summary(s):
    n = len(s["X"])
    counts = {b["phase"]: len(b["readings"]) for b in s["ledger"]}
    out = dict(
        phase=s["phase"],
        version=s["version"],
        n=n,
        paid=len(payments(s)),
        counts=counts,
        requested=len(s["next"]),
        tolerance=s["tol"],
    )
    if "plan" in s:
        p = s["plan"]
        options = [
            dict(k=k, forecast=f)
            for k, f in zip(batches(n), p["estimates"], strict=True)
        ]
        out["immediate"] = p["immediate"]
        f = options[p["pick"]]["forecast"]
        out.update(
            route=ACTIONS[p["pick"]],
            options=options,
            forecast=f,
            gain_over_now=f - options[0]["forecast"],
            interval=[p["lo"], p["hi"]],
            paid_if_rejected=n,
        )
        if "terms" in s:
            a = s["terms"]
            out.update(audit_terms=a, paid_if_pass=n - a["M"] + a["m"])
    if "lock" in s:
        out.update(pool_hash=digest(s["lock"]), model=s["lock"]["kind"])
    if "hits" in s:
        out.update(
            hits=s["hits"],
            passed=s["passed"],
            upper_misses=s["upper_misses"],
            audit_alpha=0.05,
            max_miss_fraction=0.10,
        )
    if s["phase"] == "done":
        out.update(saved=n - out["paid"], saved_fraction=(n - out["paid"]) / n)
    return out


def save(root, s, seq, preceding):
    """Append one complete immutable snapshot. A crash never publishes half a batch."""
    phase = s["phase"]
    path = root / f"{seq:02d}-{phase}"
    require(not path.exists(), "snapshot already exists")
    obs = payments(s)
    pending = set(s["next"])
    require(
        len(pending) == len(s["next"]) and not pending & obs.keys(),
        "duplicate or already paid request",
    )
    report = summary(s)
    files = {}
    if pending:
        files["next.csv"] = table(s, s["next"])
    if "plan" in s and seq == 1:
        files["plan.json"] = live_io.dump(s["plan"]) + "\n"
    if phase == "locked":
        pool = s["lock"]["pool"]
        files["frozen.csv"] = table(
            s, pool, dict(zip(pool, s["lock"]["pred"], strict=True))
        )
    if phase == "done":
        ids = range(len(s["X"]))
        pred = dict(zip(s["lock"]["pool"], s["lock"]["pred"], strict=True))
        skipped = set(pred) - set(s["sample"]) if s["passed"] else set()
        require(
            set(ids) - obs.keys() == skipped and len(obs) + len(skipped) == len(ids),
            "delivery or billing mismatch",
        )
        values = {**pred, **obs}
        src = {i: "measured" if i in obs else "predicted" for i in ids}
        files["completed.csv"] = table(s, ids, values, src)
        files["receipt.json"] = (
            live_io.dump(
                dict(
                    **report,
                    ledger=s["ledger"],
                    completed_sha256=hashlib.sha256(
                        files["completed.csv"].encode()
                    ).hexdigest(),
                    audit_seed=s["audit_seed"],
                    sample=s["sample"],
                    previous=preceding,
                    plan_hash=digest(s["plan"]),
                    code=s["code"],
                    request=s["request"],
                )
            )
            + "\n"
        )
    with tempfile.TemporaryDirectory(dir=root, prefix=".partial-") as tmp:
        d = Path(tmp)
        for name, text in files.items():
            (d / name).write_bytes(text.encode())
        block = dict(
            seq=seq,
            previous=preceding,
            state=s,
            files={name: live_io.sha(d / name) for name in files},
        )
        token = digest(block)
        (d / "state.json").write_text(
            live_io.dump(dict(block=block, hash=token)) + "\n"
        )
        d.rename(path)
    show(path, token, s)


def show(path, token, s):
    print(live_io.dump(dict(**summary(s), snapshot=str(path), hash=token)))


def restore(root, expect):
    prev = None
    stages = sorted(root.glob("[0-9][0-9]-*"))
    require(stages, "no snapshots")
    for i, d in enumerate(stages):
        record = json.loads((d / "state.json").read_text())
        block = record["block"]
        s = block["state"]
        require(
            d.name == f"{i:02d}-" + s["phase"]
            and block["seq"] == i
            and block["previous"] == prev
            and digest(block) == record["hash"],
            "snapshot chain changed",
        )
        for k, v in block["files"].items():
            require(live_io.sha(d / k) == v, "modified frozen file: " + str(d / k))
        prev = record["hash"]
    require(expect is None or expect == prev, "stale or unexpected snapshot hash")
    require(s["code"] == implementation(), "source or training archive changed")
    if "audit_seed" in s:
        sample = audit.audit_subset(
            s["lock"]["pool"], s["terms"]["m"], s["audit_seed"], s["plan"]
        )
        require(sample == s["sample"], "audit draw does not match the frozen pool")
    return s, prev, stages


def fit4(s, learner, obs):
    """Fix the discovery budget on the pilot. Price the pool once that budget is spent."""
    import active
    import round4

    if s["phase"] == "pilot":
        p = round4.decide4(learner, obs, s["tol"])
        p.update(task=s["request"], seed=s["seed"], scale="abs")
        s["plan"] = p
        k = batches(p["n"])[p["pick"]]
        if k:
            s.update(phase="fill", next=p["extra"][:k])
            return None
        s["terms"] = dict(p["immediate"], forecast=p["estimates"][0])
        M = s["terms"]["M"]
        return dict(pool=p["order"][:M], pred=p["mu"][:M], kind=p["kind"])
    p = s["plan"]
    first = active.fit(learner, {i: obs[i] for i in p["pilot"]}, p["tol"])
    require(
        first["indices"] == p["order"] and first["prediction"] == p["mu"],
        "C4 pilot model no longer reproduces",
    )
    terms, pool = round4.stage4(learner, obs, p, p["pick"], first)
    require(terms["k"] == len(obs) - PILOT, "C4 discovery budget changed")
    s["terms"] = terms
    return pool


def fit(s):
    """Choose once after 48 readings. Fit only the selected continuation."""
    obs = payments(s)
    with tempfile.TemporaryDirectory() as d:
        learner = laws.Learner(laws.build(Path(d) / "fit"), s["columns"], s["X"])
        try:
            locked = fit4(s, learner, obs)
            if locked is None:
                return
        finally:
            learner.close()
    a = s["terms"]
    M, m, e = a["M"], a["m"], a["e"]
    require(policy.cert(M, m, e) if M else (m, e) == (0, -1), "uncertified audit")
    require(len(locked["pool"]) == len(locked["pred"]) == M, "invalid pool")
    require(
        len(set(locked["pool"])) == M and not obs.keys() & set(locked["pool"]),
        "pool must contain distinct unpaid conditions",
    )
    require(all(math.isfinite(v) for v in locked["pred"]), "nonfinite prediction")
    s.update(phase="locked", next=[], lock=locked)


def finish_audit(s):
    a = s["terms"]
    pred = dict(zip(s["lock"]["pool"], s["lock"]["pred"], strict=True))
    obs = payments(s)
    hits = sum(abs(obs[i] - pred[i]) > s["tol"] for i in s["sample"])
    passed = hits <= a["e"]
    upper = audit._upper(a["M"], a["m"], hits, 0.05) - hits if a["M"] else None
    require(not passed or 10 * upper <= a["M"] - a["m"], "unsafe release")
    omit = pred.keys() - obs.keys() if passed else set()
    remaining = sorted(set(range(len(s["X"]))) - obs.keys() - omit)
    s.update(
        phase="completion" if remaining else "done",
        next=remaining,
        hits=hits,
        passed=passed,
        upper_misses=upper,
    )


def act(args):
    root = args.session
    if args.command == "init":
        cols, X, tol, req = live_io.request(args.request)
        require(
            len(X) >= 160 and tol > 0, "need >=160 conditions and positive tolerance"
        )
        seed = args.seed if args.seed is not None else secrets.randbits(52)
        version = "C4"
        s = dict(
            phase="pilot",
            columns=cols,
            X=X,
            tol=tol,
            seed=seed,
            request=req,
            next=pilot(len(X), seed),
            version=version,
            code=implementation(),
            ledger=[],
        )
        root.mkdir(parents=True, exist_ok=False)
    with (root / ".lock").open("a") as fp:
        fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.command == "init":
            return save(root, s, 0, None)
        s, prev, stages = restore(root, args.expect)
        phase = s["phase"]
        if args.command == "status":
            return show(stages[-1], prev, s)
        if args.command == "draw":
            require(phase == "locked", "draw only once, after freezing the pool")
            seed = secrets.token_hex(32)
            sample = audit.audit_subset(
                s["lock"]["pool"], s["terms"]["m"], seed, s["plan"]
            )
            s.update(phase="audit", audit_seed=seed, sample=sample, next=sample)
            if not sample:
                finish_audit(s)
        else:
            require(
                phase in ("pilot", "fill", "audit", "completion"),
                "no open batch; use status",
            )
            pairs = read_batch(args.readings, s)
            s["ledger"].append(dict(phase=phase, readings=pairs))
            if phase in ("pilot", "fill"):
                fit(s)
            elif phase == "audit":
                finish_audit(s)
            else:
                s.update(phase="done", next=[])
        save(root, s, len(stages), prev)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "submit", "draw", "status"):
        sub = subs.add_parser(command)
        sub.add_argument("session", type=Path)
        if command == "init":
            sub.add_argument("request", type=Path)
            sub.add_argument("--seed", type=int)
        else:
            sub.add_argument("--expect", help="last externally saved snapshot hash")
        if command == "submit":
            sub.add_argument("readings", type=Path)
    try:
        act(parser.parse_args())
    except (ValueError, KeyError, OSError, csv.Error) as err:
        parser.error(str(err))
