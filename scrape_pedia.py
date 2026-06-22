# -*- coding: utf-8 -*-
"""
從 pedia.cloud.edu.tw 爬取康軒版 3~6 年級國語生字
輸出 grades_36.csv（char,grade）
"""
import re, time, subprocess
from pathlib import Path

# ── 設定 ──
GRADES   = [3, 4, 5, 6]
YEARS    = ["110_1", "110_2"]   # 上學期 + 下學期
SUBJECT  = "國語"
PRESS    = "康軒版"
DELAY    = 0.5   # 每次請求間隔（秒），避免被擋

BASE = "https://pedia.cloud.edu.tw"

def fetch(url):
    """用 curl 繞過 Python SSL 限制"""
    try:
        result = subprocess.run(
            ["curl", "-sk", "--max-time", "15",
             "-A", "Mozilla/5.0",
             "-H", "Accept-Language: zh-TW,zh;q=0.9",
             url],
            capture_output=True, text=True, timeout=20
        )
        return result.stdout
    except Exception as e:
        print(f"  ⚠️  {url} → {e}")
        return ""

def get_lesson_ids(year, grade):
    """從列表頁取得所有課的 TextNameId"""
    url = (f"{BASE}/Bookmark/Textword"
           f"?year={year}&degree={grade}"
           f"&subject=%E5%9C%8B%E8%AA%9E"
           f"&press=%E5%BA%B7%E8%BB%92%E7%89%88")
    html = fetch(url)
    # id 格式如 0103031100201
    ids = re.findall(r'id="(\d{13})"', html)
    # 去重保序
    seen = set()
    return [x for x in ids if not (x in seen or seen.add(x))]

def get_chars_in_lesson(text_name_id):
    """從單課頁面取出所有「生字」欄位的字"""
    url = f"{BASE}/Bookmark/TCollection?TextNameId={text_name_id}"
    html = fetch(url)
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.DOTALL)
    chars = []
    for row in rows:
        tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)
        clean = [re.sub(r'<[^>]+>', '', t).strip() for t in tds]
        if len(clean) >= 2 and clean[0] == "生字" and len(clean[1]) == 1:
            chars.append(clean[1])
    return chars

# ── 主流程 ──
char_grade = {}   # char -> grade（3~6）

for grade in GRADES:
    print(f"\n=== {grade} 年級 ===")
    all_ids = []
    for year in YEARS:
        ids = get_lesson_ids(year, grade)
        print(f"  {year}：{len(ids)} 課")
        all_ids.extend(ids)
        time.sleep(DELAY)

    # 去重
    seen = set(); all_ids = [x for x in all_ids if not (x in seen or seen.add(x))]
    print(f"  共 {len(all_ids)} 課，開始爬字...")

    grade_chars = set()
    for i, tid in enumerate(all_ids):
        chars = get_chars_in_lesson(tid)
        grade_chars.update(chars)
        if (i + 1) % 5 == 0:
            print(f"    {i+1}/{len(all_ids)} 課，目前 {len(grade_chars)} 字")
        time.sleep(DELAY)

    for ch in grade_chars:
        if ch not in char_grade:
            char_grade[ch] = grade

    print(f"  {grade} 年級共 {len(grade_chars)} 字")

# ── 輸出 ──
rows = ["char,grade"]
for ch, gr in sorted(char_grade.items(), key=lambda x: x[1]):
    rows.append(f"{ch},{gr}")

out = Path("grades_36.csv")
out.write_text("\n".join(rows), encoding="utf-8")
print(f"\n✅ 完成！共 {len(char_grade)} 字 → {out}")
print("接下來：把 grades_36.csv 和 grades.csv 合併，再重跑 build_data.py")
