"""Offline, context-specific Mandarin reading review for teaching-video."""
import json
from pathlib import Path
import re

# These are review prompts, never an exhaustive inventory or automatic approvals.
RISK = set("长重行数量角曲调乐率相差参分解正应空转间传处为还得地着薄强单模系弹降种切折乘称便朝藏累给校和载背供看好教觉省将倒划难干露落似轴钻盛混血任舍更卷禁散结中度作都发大只少要了没会扁柏曾厦石区华刹鲜壳迫塞扎脏冠闷圈咽当横挑曝浅磨爪翘屏恶扇宁场炸创骨")
SUGGEST = dict(质量="zhi4 liang4", 测量="ce4 liang2", 重量="zhong4 liang4",
               重复="chong2 fu4", 曲线="qu1 xian4", 乐曲="yue4 qu3",
               行列式="hang2 lie4 shi4", 运行="yun4 xing2", 银行="yin2 hang2",
               长度="chang2 du4", 生长="sheng1 zhang3", 数学="shu4 xue2",
               角度="jiao3 du4", 角色="jue2 se4", 频率="pin2 lv4")

def review(text, path, voice):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig")) if path else {"entries":[]}
    if not isinstance(data,dict) or not isinstance(data.get("entries"),list):
        raise ValueError("词典需要 entries 数组，请按 voice.md 转换旧格式")
    rules = {}
    for rule in data["entries"]:
        if not isinstance(rule,dict) or set(rule)-{"context","pinyin","spoken","voice","heard","note"}:
            raise ValueError("词典条目字段错误，见 voice.md")
        word, reading = rule.get("context"), rule.get("pinyin")
        if (not isinstance(word,str) or not re.fullmatch(r"[一-鿿]{2,}",word)
                or not isinstance(reading,str) or len(reading.split()) != len(word)
                or not all(re.fullmatch("[a-zü]+[1-5]",s) for s in reading.split())):
            raise ValueError(f"请给出至少两字的中文语境和逐字带调拼音：{word}")
        speaker = rule.get("voice","")
        spoken = rule.get("spoken",word)
        if (not isinstance(speaker,str) or type(rule.get("heard",False)) is not bool
                or not isinstance(spoken,str) or not re.fullmatch("[一-鿿]+",spoken)
                or len(spoken)!=len(word) or ((spoken!=word or rule.get("heard")) and not speaker)):
            raise ValueError(f"替读须等长，替读或复听记录须指定音色：{word}")
        if (word,speaker) in rules:
            raise ValueError(f"同一语境和音色重复：{word}")
        rules[word,speaker] = rule
    active = {w:rules.get((w,voice),r) for (w,v),r in rules.items() if v in ("",voice)}
    index = {}
    for w in set(active)|set(SUGGEST):
        index.setdefault(w[0],[]).append(w)
    output, hits, pending = list(text), [], []
    end = hinted_until = 0
    for i,char in enumerate(text):
        matches = [w for w in index.get(char,()) if text.startswith(w,i)]
        word = max((w for w in matches if w in active),key=len,default=None)
        if i < end:
            if word and i+len(word)>end:
                raise ValueError(f"第 {i+1} 字词条交叉，请合并语境：{word}")
            continue
        if word:
            rule = active[word]
            end = i+len(word)
            output[i:end] = rule.get("spoken",word)
            hits.append(dict(rule,position=i+1))
        elif i >= hinted_until and (char in RISK or matches):
            hint = max(matches,key=len,default=char)
            hinted_until = i+len(hint)
            pending.append(dict(position=i+1,char=char,near=text[max(0,i-6):i+7],
                                hint=hint,reading=SUGGEST.get(hint,"")))
    return dict(original=text,spoken="".join(output),hits=hits,pending=pending,voice=voice)

def restore(rows, plan):
    if not plan or plan["spoken"]==plan["original"]:
        return rows
    # Only restore verified positions. Never globally replace homophones.
    positions = [(a,b) for a,b in zip(plan["spoken"],plan["original"]) if not a.isspace()]
    if rows and len(plan["spoken"])==len(plan["original"]):
        result, i = [], 0
        for row in rows:
            line = []
            for c in str(row["text"]):
                if not c.isspace():
                    if i>=len(positions) or c!=positions[i][0]:
                        raise ValueError("替读稿与回传文本不一致，须对照原稿重新对齐字幕")
                    c = positions[i][1]
                    i += 1
                line.append(c)
            result.append(dict(row,text="".join(line)))
        if i == len(positions):
            return result
    raise ValueError("替读稿未完整对齐，禁止发布自动字幕")
