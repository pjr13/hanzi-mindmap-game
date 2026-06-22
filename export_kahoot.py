# -*- coding: utf-8 -*-
"""
從 data.json 產生 Kahoot 匯入用的 Excel 檔
題型：「下列哪個字和『Ｘ』同部首/同部件？」四選一
"""
import json, random
from pathlib import Path

try:
    import openpyxl
except ImportError:
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "openpyxl", "-q"])
    import openpyxl

DATA_FILE = "data.json"
OUT_FILE  = "kahoot_questions.xlsx"

# ── 設定 ──────────────────────────────────────────
MODE        = "byRadical"   # "byRadical" 或 "byComponent"
GRADE       = None          # None=全部, 1=一年級, 2=二年級
MAX_Q       = 100           # 最多幾題（Kahoot 免費版上限 100）
TIME_LIMIT  = 20            # 每題秒數
# ────────────────────────────────────────────────

data   = json.load(open(DATA_FILE, encoding="utf-8"))
chars  = data["chars"]
groups = data[MODE]
label  = "部首" if MODE == "byRadical" else "部件"

def grade_ok(ch):
    if GRADE is None:
        return True
    return GRADE in chars.get(ch, {}).get("grades", [])

# 每個群組的中心字和正確答案清單
questions = []
all_chars = list(chars.keys())

for center, members in groups.items():
    correct_pool = [c for c in members if c != center and grade_ok(c)]
    if not correct_pool:
        continue
    wrong_pool = [c for c in all_chars if c not in members and c != center and grade_ok(c)]
    if len(wrong_pool) < 3:
        continue

    for ans in correct_pool:
        distractors = random.sample(wrong_pool, 3)
        options = [ans] + distractors
        random.shuffle(options)
        correct_idx = options.index(ans) + 1  # 1-based

        zhuyin = chars.get(center, {}).get("zhuyin", "")
        q_text = f"哪個字和「{center}」（{zhuyin}）同{label}？"

        questions.append({
            "question": q_text,
            "options": options,
            "correct": correct_idx,
        })

random.shuffle(questions)
questions = questions[:MAX_Q]
print(f"共產生 {len(questions)} 題")

# ── 寫入 Kahoot Excel 格式 ──────────────────────
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Kahoot Questions"

# Kahoot 官方 Excel 匯入欄位（KahootTemplate 格式）
headers = [
    "Question - max 120 characters",
    "Answer 1 - max 75 characters",
    "Answer 2 - max 75 characters",
    "Answer 3 - max 75 characters",
    "Answer 4 - max 75 characters",
    "Time limit (Seconds) - 5, 10, 20, 30, 60, 90, 120, 240",
    "Correct answer(s) - choose at least one from the list of Answer columns e.g. Answer 1",
]
ws.append(headers)

for q in questions:
    correct_label = f"Answer {q['correct']}"
    ws.append([
        q["question"],
        q["options"][0],
        q["options"][1],
        q["options"][2],
        q["options"][3],
        TIME_LIMIT,
        correct_label,
    ])

# 欄寬
ws.column_dimensions["A"].width = 50
for col in ["B","C","D","E"]:
    ws.column_dimensions[col].width = 15

wb.save(OUT_FILE)
print(f"✅ 已輸出 {OUT_FILE}（{len(questions)} 題，{label}模式）")
print(f"\n匯入步驟：")
print(f"  1. 開啟 kahoot.com → 建立新 Kahoot")
print(f"  2. 右上角選「Import spreadsheet」")
print(f"  3. 上傳 {OUT_FILE}")
