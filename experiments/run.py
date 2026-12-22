"""Generate the capacity and energy-price variants, solve them with Fast Downward and validate them with VAL."""
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path("experiments")
FD = os.environ.get("FD", str(Path.home() / "downward/fast-downward.py"))
VAL = os.environ.get("VAL", str(Path.home() / "VAL/build/bin/Validate"))
LMCUT, BLIND = "astar(lmcut())", "astar(blind())"


def replace_once(text, pattern, new):
    text, count = re.subn(pattern, lambda _: new, text, flags=re.S)
    assert count == 1, pattern
    return text


def small_with_capacity(capacity):
    text = Path("problem-small.pddl").read_text()
    tables = [f"(max-level b{capacity})"]
    tables += [f"(next-level b{i} b{i + 1})" for i in range(capacity)]
    tables += [f"(battery-after b{i} b1 b{i - 1})" for i in range(1, capacity + 1)]
    text = replace_once(text, r"b0 b1 b2 b3 b4 - level", " ".join(f"b{i}" for i in range(capacity + 1)) + " - level")
    text = replace_once(text, r"\(max-level b4\).*\(battery-after b4 b1 b3\)", "\n    ".join(tables))
    return replace_once(text, r"\(battery droneA b4\)", f"(battery droneA b{capacity})")


def small_without_battery():
    text = small_with_capacity(1)
    text = replace_once(text, r"b0 b1 - level", "b0 - level")
    text = replace_once(text, r"\(max-level b1\).*\(battery-after b1 b1 b0\)", "(max-level b0)\n    (battery-after b0 b0 b0)")
    text = replace_once(text, r"\(battery droneA b1\)", "(battery droneA b0)")
    return re.sub(r"(\(flight-cost \S+ \S+) b1\)", r"\1 b0)", text)


def exhaustive(text):
    """Add a contradictory goal so that blind search expands every reachable state."""
    text = replace_once(text, r"s2 s1 depot charging s3 - location", "s2 s1 depot charging s3 sink - location")
    text = replace_once(text, r"\(has-charger charging\)", "(has-charger charging)\n    (unlocks-by-inspection s2 sink)")
    return replace_once(text, r"\(:goal \(and", "(:goal (and\n    (not (accessible sink))")


def energy_priced_domain():
    text = Path("domain-A.pddl").read_text()
    text = replace_once(text, r"\(total-cost\) - number", "(total-cost) - number\n    (restored ?current ?full - level) - number")
    head, recharge = text.split("(:action recharge")
    recharge = replace_once(recharge, r"\(increase \(total-cost\) 1\)", "(increase (total-cost) (restored ?current ?full))")
    return head + "(:action recharge" + recharge


def energy_priced_problem(instance):
    text = Path(f"problem-{instance}.pddl").read_text()
    top = int(re.search(r"\(max-level b(\d+)\)", text)[1])
    costs = "\n    ".join(f"(= (restored b{i} b{top}) {top - i})" for i in range(top + 1))
    return replace_once(text, r"\(= \(total-cost\) 0\)", "(= (total-cost) 0)\n    " + costs)


def solve(name, domain, problem, search, solvable=True):
    plan, log = OUT / "plans" / name, OUT / "logs" / f"{name}.log"
    with tempfile.TemporaryDirectory() as tmp:
        command = [FD, "--overall-time-limit", "5m", "--sas-file", f"{tmp}/output.sas",
                   "--plan-file", str(plan if solvable else f"{tmp}/plan"), str(domain), str(problem), "--search", search]
        output = subprocess.run(command, capture_output=True, text=True).stdout
    log.write_text(output)
    expanded = int(re.search(r"Expanded (\d+) state", output)[1])
    if not solvable:
        assert "no plan exists" in output, name
        return expanded, None
    report = subprocess.run([VAL, "-v", str(domain), str(problem), str(plan)], capture_output=True, text=True).stdout
    (OUT / "validation" / f"{name}.txt").write_text(report)
    cost = int(re.search(r"Plan cost: (\d+)", output)[1])
    assert "Plan valid" in report and f"Final value: {cost}" in report, name
    return expanded, cost


def main():
    os.chdir(ROOT)
    for folder in ("problems", "plans", "logs", "validation"):
        (OUT / folder).mkdir(exist_ok=True)

    def write(name, text):
        path = OUT / "problems" / name
        path.write_text(text)
        return path

    print("Small instance by battery capacity: reachable states, A* expansions, optimal cost")
    for label, text in [("nobattery", small_without_battery())] + [(f"b{c}", small_with_capacity(c)) for c in (4, 5, 6, 8, 10)]:
        problem = write(f"problem-small-{label}.pddl", text)
        everything = write(f"problem-small-{label}-exhaustive.pddl", exhaustive(text))
        for model in "AB":
            domain = f"domain-{model}.pddl"
            states, _ = solve(f"small-{label}-{model}-exhaustive", domain, everything, BLIND, solvable=False)
            expanded, cost = solve(f"small-{label}-{model}-astar", domain, problem, LMCUT)
            print(f"  {label:9} {model}  {states:4} {expanded:4} {cost:3}")

    print("Model A with recharge priced per level restored: optimal cost")
    domain = write("domain-A-energy.pddl", energy_priced_domain())
    for instance in ("small", "medium", "large", "large-1drone"):
        problem = write(f"problem-{instance}-energy.pddl", energy_priced_problem(instance))
        print(f"  {instance:13} {solve(f'{instance}-A-energy-astar', domain, problem, LMCUT)[1]:3}")


if __name__ == "__main__":
    main()
