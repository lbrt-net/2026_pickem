exec(open("/private/tmp/claude-501/-Users-allan-PycharmProjects-2026-pickem/a485d236-d1ff-4095-80d9-54b6ac2bbf74/scratchpad/proj/grid.py").read().split("out = []")[0])
cands = {"current (25/75, last 4 cal. weeks)": current, "preseason only": lambda r: r["pre"],
         "season avg only": fam_C(0, 1, 1, 1),
         "C k15 N4 a.7": fam_C(15, 4, .7, 1), "C k10 N4 a.7": fam_C(10, 4, .7, 1), "C k15 N4 a.6": fam_C(15, 4, .6, 1),
         "B k4 lam.9": fam_B(4, .9)}
for name, f in cands.items():
    line = [name]
    for s in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        a = score(f, s); t = score(f, s, top=True)
        line.append(f"{s[-5:]}: best {a['bestMAE']:.2f} (top {t['bestMAE']:.2f}) avg {a['avgMAE']:.2f} bias {a['bestBias']:+.2f}")
    print(" | ".join(line), flush=True)
