# -*- coding: utf-8 -*-
"""
漢字心智圖遊戲 - 資料前處理
合併 moedict-data + cjkvi-ids + 分級字表 -> data.json
本版讀取本地已下載的檔案，避免 SSL 問題。
"""
import csv, json, re
from pathlib import Path

GRADES_CSV      = "grades.csv"
IDS_FILE        = "ids.txt"
MOEDICT_FILE    = "dict-revised.json"
OUT             = "data.json"

# 1) 載入分級字表
grades = {}
with open(GRADES_CSV, encoding="utf-8") as f:
    for row in csv.DictReader(f):
        ch = row["char"].strip()
        if not ch:
            continue
        gr = int(row["grade"])
        grades.setdefault(ch, set()).add(gr)
target = set(grades.keys())
print(f"分級字表共 {len(target)} 字")

# 2) 載入 IDS
IDC_BINARY  = set("⿰⿱⿴⿵⿶⿷⿸⿹⿺⿻")
IDC_TERNARY = set("⿲⿳")
IDC = IDC_BINARY | IDC_TERNARY

def ids_direct_children(seq):
    """Parse IDS string tree and return only DIRECT leaf children of the root operator.
    e.g. ⿰氵⿱几口 → ['氵']  (⿱几口 is a sub-expression, not a leaf)
         ⿸虍几    → ['虍','几']  (both are leaves)
         ⿱木几    → ['木','几']  (both are leaves)
    This prevents sub-expression characters from being falsely included."""
    def consume(i):
        if i >= len(seq):
            return None, i
        c = seq[i]
        if c in IDC_BINARY:
            _, i1 = consume(i + 1)
            _, i2 = consume(i1)
            return None, i2
        elif c in IDC_TERNARY:
            _, i1 = consume(i + 1)
            _, i2 = consume(i1)
            _, i3 = consume(i2)
            return None, i3
        else:
            return c, i + 1

    if not seq or seq[0] not in IDC:
        return [c for c in seq if c not in IDC]
    arity = 3 if seq[0] in IDC_TERNARY else 2
    results, i = [], 1
    for _ in range(arity):
        char, i = consume(i)
        if char:
            results.append(char)
    return results

ids_raw = {}
print("解析 IDS 部件資料...")
for line in Path(IDS_FILE).read_text(encoding="utf-8").splitlines():
    if line.startswith("#") or "\t" not in line:
        continue
    parts = line.split("\t")
    if len(parts) < 3:
        continue
    ch, seq = parts[1], parts[2]
    # Strip region tags like [GK] and pick first alternative
    seq = re.sub(r"\[[A-Z]+\]", "", seq.split("\t")[0])
    ids_raw[ch] = [c for c in ids_direct_children(seq) if c != ch]
print(f"IDS 載入完成，共 {len(ids_raw)} 字")

def decompose(ch, seen=None, depth=0):
    """只展開 1 層：字本身 + 直接可見的部件，不再往下遞迴拆解部件的子部件。"""
    seen = seen or set()
    if ch in seen or depth > 1:
        return set()
    seen.add(ch)
    comps = {ch}
    for sub in ids_raw.get(ch, []):
        if re.match(r"[一-鿿㐀-䶿]", sub):
            comps |= decompose(sub, seen, depth + 1)
    return comps

# 3) 載入 moedict
print("解析 moedict 資料...")
moe_list = json.loads(Path(MOEDICT_FILE).read_text(encoding="utf-8"))
moe_map = {}
for entry in moe_list:
    t = entry.get("title", "")
    if len(t) != 1:
        continue
    het = (entry.get("heteronyms") or [{}])[0]
    defs = het.get("definitions") or [{}]
    # 清理注音：移除「（語音）」「（讀音）」等前綴
    zhuyin = het.get("bopomofo", "")
    zhuyin = re.sub(r"^（[^）]+）", "", zhuyin).strip()
    moe_map[t] = {
        "radical": entry.get("radical", ""),
        "strokes": entry.get("stroke_count", 0),
        "zhuyin":  zhuyin,
        "def":     (defs[0].get("def", "") or "").strip()[:40],
    }
print(f"moedict 載入完成，共 {len(moe_map)} 個字")

# 4) 合併輸出
chars, by_radical, by_component, by_grade = {}, {}, {}, {}
missing = []
for ch in sorted(target):
    base = moe_map.get(ch)
    if not base:
        missing.append(ch)
        base = {"radical": "", "strokes": 0, "zhuyin": "", "def": ""}
    comps = sorted(decompose(ch) - {ch})
    chars[ch] = {**base, "components": comps, "grades": sorted(grades[ch])}
    if base["radical"]:
        by_radical.setdefault(base["radical"], []).append(ch)
    for c in comps:
        by_component.setdefault(c, []).append(ch)
    for g in grades[ch]:
        by_grade.setdefault(str(g), []).append(ch)

# 純筆畫部件（無語義，排除在同部件模式之外）
STROKE_ONLY = set("一丨丿丶乙亅亠丷乚二八亻氵扌忄讠纟艹")

# 只保留有 2+ 成員的群組，且部件本身不是純筆畫
by_radical   = {k: sorted(v) for k, v in by_radical.items()   if len(v) >= 2}
by_component = {k: sorted(v) for k, v in by_component.items()
                if len(v) >= 2 and k not in STROKE_ONLY}

data = {
    "chars": chars,
    "byRadical": by_radical,
    "byComponent": by_component,
    "byGrade": by_grade,
}
Path(OUT).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"\n✅ 完成！輸出 {OUT}")
print(f"   字數：{len(chars)}　moedict 找不到：{len(missing)} 字 {missing[:10]}")
print(f"   同部首群組：{len(by_radical)} 組")
print(f"   同部件群組：{len(by_component)} 組")
