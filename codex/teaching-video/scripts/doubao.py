"""Doubao V3 long-form synthesis. Python 3.9+, standard library only."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import urllib.request
import urllib.error
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pronunciation import review, restore

BASE = "https://openspeech.bytedance.com/api/v3/tts/"


def config(path=None):
    values = {}
    p = Path(path).expanduser() if path else Path.home()/".config/teaching-video/doubao.env"
    if not path and not p.exists() and not os.getenv("ARK_API_KEY"):
        p = Path.home()/".pi/agent/doubao-tts.env"  # optional legacy credentials only
    if path or p.is_file():
        for line in p.read_text(encoding="utf-8-sig").splitlines():
            k, sep, v = line.strip().partition("=")
            if sep and k.strip() in ("ARK_API_KEY","ARK_VOICE_ID","ARK_RESOURCE_ID"):
                values[k.strip()] = v.strip().strip("'\"")
    if not path:
        values.update({k: os.environ[k] for k in ("ARK_API_KEY","ARK_VOICE_ID","ARK_RESOURCE_ID") if os.getenv(k)})
    return values


def resource_for(voice):
    return "seed-icl-2.0" if voice.startswith("S_") else "seed-tts-2.0"


def stamp(ms):
    s, ms = divmod(ms,1000)
    m, s = divmod(s,60)
    h, m = divmod(m,60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def subtitle(sentences):
    previous, blocks = 0, []
    for row in sentences:
        a,b = [round(float(row[k])*1000) for k in ("startTime","endTime")]
        text = str(row["text"]).strip()
        if not text:
            continue
        if a < previous or a >= b:
            raise ValueError("时间戳异常，请核查原始句子数据")
        previous = b
        blocks.append(f"{len(blocks)+1}\n{stamp(a)} --> {stamp(b)}\n{text}\n")
    if not blocks:
        raise ValueError("服务未返回字幕，保留音频供对齐")
    return "\n".join(blocks)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def post(route, body, key, resource):
    req = urllib.request.Request(BASE+route, data=json.dumps(body).encode(), headers={
        "Content-Type":"application/json","X-Api-Key":key,"X-Api-Resource-Id":resource,
        "X-Api-Request-Id":str(uuid.uuid4())})
    with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as response:
        result = json.load(response)
    if result.get("code") != 20000000:
        raise ValueError(f"{route} 失败，服务码 {result.get('code')}，检查音色、资源权限及请求参数")
    return result["data"]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    src=p.add_mutually_exclusive_group(required=True)
    src.add_argument("--text")
    src.add_argument("--text-file",type=Path)
    src.add_argument("--resume",help="query an existing task without submitting again")
    p.add_argument("-o","--output",type=Path,required=True)
    p.add_argument("--env-file")
    p.add_argument("--voice")
    p.add_argument("--resource-id")
    p.add_argument("--speech-rate",type=int,default=0)
    p.add_argument("--timeout",type=int,default=900)
    p.add_argument("--dry-run",action="store_true")
    p.add_argument("--pronunciation",type=Path,help="本系列 pronunciation.json")
    p.add_argument("--trial",action="store_true",help="允许未决项，仅限试音")
    p.add_argument("--resume-plan",type=Path,help="原提交的 .reading.json")
    p.add_argument("--legacy-resume",action="store_true",help="仅限升级前无替读的任务")
    a=p.parse_args()
    if a.resume:
        if a.trial or a.pronunciation or bool(a.resume_plan)==a.legacy_resume:
            p.error("恢复需原 --resume-plan，旧版任务用 --legacy-resume，不能变更读法")
    elif a.resume_plan or a.legacy_resume:
        p.error("恢复参数需配合 --resume")
    cfg=config(a.env_file)
    voice=a.voice or cfg.get("ARK_VOICE_ID")
    if not voice:
        p.error("请指定 --voice 或 ARK_VOICE_ID")
    resource=a.resource_id or resource_for(voice)
    if resource != resource_for(voice):
        p.error("音色和资源不匹配")
    if not -50<=a.speech_rate<=100 or a.timeout<1:
        p.error("语速应在 -50 到 100 之间，超时应为正数")
    target=a.output.expanduser()
    fmt=target.suffix.lower().lstrip(".")
    if fmt not in ("mp3","pcm","ogg"):
        p.error("请使用 .mp3、.pcm 或 .ogg")
    srt,meta=[target.with_suffix(x) for x in (".srt",".json")]
    for path in (target,srt,meta):
        if path.exists():
            p.error(f"请换用新文件名，已存在 {path}")
    params={"format":"ogg_opus" if fmt=="ogg" else fmt,"sample_rate":48000,"enable_timestamp":True,
            "speech_rate":a.speech_rate}
    if fmt!="pcm":
        params["bit_rate"]=160000
    text=(a.text_file.read_text(encoding="utf-8-sig") if a.text_file else a.text or "").strip()
    if not a.resume and (not 0<len(text)<=100000 or any(ord(ch)<32 and ch not in "\n\t\r" for ch in text)):
        p.error("文本必须为 1 至 100000 字符且不含非法控制字符")
    print(f"chars={len(text)} resource={resource} format={fmt}",flush=True)
    sidecar=target.with_suffix(".reading.json")
    plan=None
    if a.resume_plan:
        plan=json.loads(a.resume_plan.read_text(encoding="utf8"))
        if (plan["task_id"],plan["voice"],plan["audio"])!=(a.resume,voice,params):
            p.error("恢复记录与任务、音色或音频参数不匹配")
        if plan.get("trial"):
            print("恢复试音任务，仅供复听")
    elif not a.resume:
        if sidecar.exists():
            p.error("已有读音记录，请换输出名或恢复原任务")
        plan=review(text,a.pronunciation,voice)
        plan.update(audio=params,trial=a.trial)
        for hit in plan["hits"]:
            print("命中",hit["position"],hit["context"],hit["pinyin"],
                  hit.get("spoken","原文"),"有复听记录" if hit.get("heard") else "待复听")
        for issue in plan["pending"]:
            print("待判",issue["position"],issue["char"],issue["near"],issue["hint"],issue["reading"])
        if plan["pending"] and not a.trial:
            p.error("存在未确认读音，请补充 --pronunciation，独立试音可用 --trial")
        text=plan["spoken"]
    if a.dry_run:
        return
    key=cfg.get("ARK_API_KEY","")
    if not key or "xxxx" in key.lower() or key.startswith("<"):
        p.error("缺少有效 ARK_API_KEY")
    target.parent.mkdir(parents=True,exist_ok=True)
    task=a.resume
    if not task:
        payload={"user":{"uid":"teaching-video","unique_id":str(uuid.uuid4())},
                 "req_params":{"speaker":voice,"text":text,"audio_params":params}}
        task=post("submit",payload,key,resource)["task_id"]
    print("task_id="+task,flush=True)
    if not a.resume:
        plan["task_id"]=task
        with sidecar.open("x",encoding="utf8") as f:
            json.dump(plan,f,ensure_ascii=False,indent=2)
    deadline=time.monotonic()+a.timeout
    while True:
        if time.monotonic()>deadline:
            raise ValueError("轮询超时，请用 --resume 和原任务 ID 查询，不要重复提交")
        time.sleep(3)
        result=post("query",{"task_id":task},key,resource)
        if result["task_status"]==2:
            break
        if result["task_status"]!=1:
            raise ValueError("合成任务失败，请核对音色权限和文本")
    url=result["audio_url"]
    if not url.startswith("https://"):
        raise ValueError("下载地址必须是 HTTPS")
    with urllib.request.urlopen(url,timeout=180) as response:
        content=response.read()
    if not content:
        raise ValueError("音频为空")
    with target.open("xb") as f:
        f.write(content)
    sentences=result.get("sentences") or []
    record={"voice":voice,"resource":resource,"audio":params,"resumed":bool(a.resume),"sentences":sentences,"pronunciation":plan}
    with meta.open("x",encoding="utf8") as f:
        json.dump(record,f,ensure_ascii=False,indent=2)
    data=subtitle(restore(sentences,plan))
    with srt.open("x",encoding="utf8") as f:
        f.write(data)
    print(f"完成 {target}，{len(sentences)} 句")

if __name__=="__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}，检查鉴权与资源。已获得任务 ID 时用 --resume。")
    except (OSError,ValueError,KeyError,TypeError,OverflowError) as e:
        sys.exit(f"失败 {type(e).__name__} "+(str(e) if type(e)==ValueError else "请核对网络、文件和响应；有任务 ID 时用 --resume"))
