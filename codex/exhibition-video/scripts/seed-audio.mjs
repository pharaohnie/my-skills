#!/usr/bin/env node
// Node 22.9+, no npm dependencies. Only the fixed Ark endpoint receives the API key.
import fs from "node:fs";
import path from "node:path";
import { parseArgs, parseEnv } from "node:util";
import { fileURLToPath } from "node:url";
import {
  createHash,
  randomBytes,
  createCipheriv,
  createDecipheriv,
} from "node:crypto";
import { execFileSync } from "node:child_process";
import https from "node:https";
import { setTimeout as sleep } from "node:timers/promises";

const api = "https://ark.cn-beijing.volces.com/api/v3/contents/generations";
const model = "doubao-seed-audio-1-5-261128";
const modes = {
  mix: "",
  voice:
    "只输出近讲人声干声，台词严格按引号内的内容朗读。不要音乐、环境音、音效或额外对白。",
  music: "只生成原创器乐配乐，无人声、无对白、无音效。",
  ambience: "只输出连续环境底声，无对白、无配乐。",
  sfx: "只输出指定动作音效，保留声音的自然衰减，无配乐、无人声。",
  separate: "",
  dub: "",
};
const help =
  "node seed-audio.mjs --project DIR --mode mix|voice|music|ambience|sfx|separate|dub --script score.txt --out audio/take01 [--ref voice.wav] [--video HTTPS_OR_TOS] [--image portrait.png] [--input mix.wav] [--language en] [--env-file FILE] [--rate 48000] [--speed 0] [--pitch 0] [--gain 0] [--watermark] [--run | --resume]\nDefault: local preflight only. --run submits one paid request. --resume downloads only.";
const check = (cond, msg) => {
  if (!cond) throw new Error(msg);
};
const hash = (x) => createHash("sha256").update(x).digest();
const read = (f) => fs.readFileSync(f, "utf8");
const exists = (f) => fs.existsSync(f);
const json = (x) => JSON.stringify(x, null, 2) + "\n";
function options(args) {
  const opts = {};
  for (const k of [
    "mode",
    "script",
    "project",
    "out",
    "env-file",
    "input",
    "language",
    "video",
    "image",
    "rate",
    "speed",
    "pitch",
    "gain",
  ])
    opts[k] = { type: "string" };
  for (const k of ["run", "resume", "watermark", "help"])
    opts[k] = { type: "boolean" };
  opts.ref = { type: "string", multiple: true };
  try {
    return parseArgs({ args, options: opts }).values;
  } catch {
    throw new Error(
      "未知选项或缺少参数。请用 --help。密钥只能通过环境或文件提供。",
    );
  }
}
function credentials(root, o, env) {
  if (!o["env-file"] && env.ARK_API_KEY?.trim())
    return [env.ARK_API_KEY.trim(), "ARK_API_KEY"];
  const file = path.resolve(root, o["env-file"] || ".env.local");
  check(!o["env-file"] || exists(file), "指定密钥文件不存在");
  const token = exists(file) ? parseEnv(read(file)).ARK_API_KEY?.trim() : "";
  return [token || "", o["env-file"] ? "--env-file" : ".env.local"];
}
function number(s, min, max, flag) {
  const n = Number(s);
  check(
    s !== "" && Number.isInteger(n) && n >= min && n <= max,
    flag + " 取值超出范围",
  );
  return n;
}
function localMedia(root, src, kind) {
  const file = path.resolve(root, src);
  const ext = path.extname(src).slice(1).toLowerCase().replace(/^jpg$/, "jpeg");
  const picture = kind === "image",
    split = kind === "separate";
  const types = picture ? ["png", "jpeg", "webp"] : ["wav", "mp3"];
  check(types.includes(ext), "支持的本地格式为 " + types.join(", "));
  const stat = fs.statSync(file);
  check(
    stat.isFile() &&
      stat.size > 0 &&
      stat.size <= (picture ? 10 : split ? 90 : 15) * 1000000,
    "本地媒体为空、过大或不是普通文件",
  );
  let info;
  try {
    info = JSON.parse(
      execFileSync(
        "ffprobe",
        [
          "-v",
          "error",
          "-protocol_whitelist",
          "file,pipe",
          "-show_entries",
          "format=duration:stream=codec_type,width,height,codec_name",
          "-of",
          "json",
          file,
        ],
        { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] },
      ),
    );
  } catch {
    throw new Error("无法读取媒体。检查 ffprobe 和文件格式。");
  }
  if (picture) {
    const { width: w, height: h } = info.streams[0] || {};
    check(
      w >= 300 &&
        w <= 6000 &&
        h >= 300 &&
        h <= 6000 &&
        w / h >= 0.4 &&
        w / h <= 2.5,
      "参考人像尺寸或宽高比超限",
    );
  } else {
    const d = Number(info.format.duration);
    check(
      info.streams.some((t) => t.codec_type === "audio") &&
        d >= 2 &&
        d <= (split ? 360 : 30),
      "参考声音需 2–30 秒，分轨输入需 2–360 秒",
    );
  }
  return (
    "data:" +
    (picture ? "image" : "audio") +
    "/" +
    ext +
    ";base64," +
    fs.readFileSync(file).toString("base64")
  );
}
export function request(root, o) {
  const mode = o.mode || "mix";
  check(Object.hasOwn(modes, mode), "不支持此模式");
  const dub = mode === "dub",
    split = mode === "separate",
    refs = o.ref || [];
  const content = [];
  const add = (type, role, url) =>
    content.push({ type, role, [type]: { url } });
  check(refs.length <= 6, "最多 6 个参考音色");
  check(
    !o.image || (!o.video && !refs.length),
    "人像参考不能与视频或音色参考混用",
  );
  check(split === Boolean(o.input), "分轨必须且只有分轨能用 --input");
  check(dub === Boolean(o.language), "翻配必须且只有翻配能用 --language");
  check(
    !(dub || split) ||
      (!refs.length &&
        !o.image &&
        ![o.speed, o.pitch, o.gain].some((v) => v !== undefined)),
    "分轨或翻配不能传音色、人像和人声参数",
  );
  check(!split || !o.video, "分轨不能混用视频");
  const body = {
    model,
    content,
    output_format: "wav",
    audio_config: { sample_rate: Number(o.rate ?? 48000) },
  };
  check(
    [8000, 16000, 24000, 32000, 44100, 48000].includes(
      body.audio_config.sample_rate,
    ),
    "无效 WAV 采样率",
  );
  if (o.watermark) body.watermark = true;
  if (dub) {
    check(!o.script && o.video, "翻配需 --video，不传 --script");
    check(
      "zh en ja ko pt-BR de fr id ru es-ES es-MX it tr ms hi vi ar th pl nl sv el ro fil jv fi cs hu da he"
        .split(" ")
        .includes(o.language),
      "不支持此翻配语言",
    );
    body.dubbing_config = { target_language: o.language };
  } else {
    check(o.script, "缺少 --script 声音脚本文件");
    const raw = read(path.resolve(root, o.script)).trim();
    check(
      raw && !/ARK_API_KEY\s*=|-----BEGIN .*PRIVATE KEY-----/i.test(raw),
      "声音脚本为空或疑似包含密钥",
    );
    const text = [modes[mode], raw].filter(Boolean).join("\n");
    check([...text].length <= 10000, "含模式指令超出 10000 字符，请按场景分段");
    for (const hit of text.matchAll(/\[(\d+(?:\.\d+)?)s?:(\d+(?:\.\d+)?)s?\]/g))
      check(
        +hit[1] < +hit[2] && +hit[2] <= 360,
        "时间轴应为递增的起止秒数，单次最多 360 秒",
      );
    for (const m of text.matchAll(/@音频\s*(\d+)/g))
      check(+m[1] > 0 && +m[1] <= refs.length, "脚本 @音频 编号缺少对应 --ref");
    content.push({ type: "text", text });
  }
  if (o.video) {
    check(
      /^(https|tos):\/\/[^\s/]+\/\S+$/i.test(o.video),
      "视频需要已授权的 HTTPS 或 TOS 地址，本脚本不上传本地视频",
    );
    add("video_url", dub ? "dubbing_video" : "reference_video", o.video);
  }
  if (o.image)
    add("image_url", "reference_image", localMedia(root, o.image, "image"));
  if (split)
    add("audio_url", "separate_audio", localMedia(root, o.input, "separate"));
  for (const ref of refs) {
    const url = /^(speaker|file):\/\/[\w.-]+$/.test(ref)
      ? ref
      : localMedia(root, ref, "voice");
    add("audio_url", "reference_audio", url);
  }
  for (const [k, param, lo, hi] of [
    ["speed", "speech_rate", -50, 100],
    ["pitch", "pitch_rate", -12, 12],
    ["gain", "loudness_rate", -50, 100],
  ])
    if (o[k] !== undefined) body.audio_config[param] = number(o[k], lo, hi, k);
  if (["mix", "voice", "dub"].includes(mode))
    body.include = ["subtitles.srt", "subtitles.jsonl"];
  check(Buffer.byteLength(JSON.stringify(body)) < 128000000, "请求体超出限制");
  return body;
}

function post(body, key) {
  const bytes = JSON.stringify(body);
  return new Promise((resolve, reject) => {
    const req = https.request(
      api,
      {
        method: "POST",
        headers: {
          Authorization: "Bearer " + key,
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(bytes),
        },
        signal: AbortSignal.timeout(900000),
      },
      (r) => {
        let text = "";
        r.setEncoding("utf8");
        r.on("data", (chunk) => (text += chunk));
        r.on("error", () =>
          reject(new Error("响应中断，先核实方舟用量，勿自动重发。")),
        );
        r.on("end", () => {
          let data;
          try {
            data = JSON.parse(text);
          } catch {}
          if (r.statusCode !== 200 || !data?.content) {
            const c = String(data?.error?.code || "");
            const tag = /^[\w.-]{1,80}$/.test(c) && !c.includes(key) ? c : "";
            return reject(
              new Error(
                "方舟生成未完成，HTTP " +
                  r.statusCode +
                  " " +
                  tag +
                  "。请检查模型权限、参数及用量。",
              ),
            );
          }
          resolve(data);
        });
      },
    );
    req.on("error", () =>
      reject(
        new Error("请求中断或超时，处理状态未知，请查方舟用量，勿自动重发。"),
      ),
    );
    req.end(bytes);
  });
}
// Recovery data contains signed download URLs. Seal it locally, never log it.
function seal(data, key) {
  const iv = randomBytes(12),
    c = createCipheriv("aes-256-gcm", hash(key), iv);
  const bytes = Buffer.concat([c.update(json(data)), c.final()]);
  return Buffer.concat([iv, c.getAuthTag(), bytes]);
}
function unseal(bytes, key) {
  try {
    const d = createDecipheriv("aes-256-gcm", hash(key), bytes.subarray(0, 12));
    d.setAuthTag(bytes.subarray(12, 28));
    return JSON.parse(Buffer.concat([d.update(bytes.subarray(28)), d.final()]));
  } catch {
    throw new Error("无法读取下载凭据，需原密钥和未损坏的 .pending。");
  }
}
async function download(url) {
  check(new URL(url).protocol === "https:", "拒绝非 HTTPS 下载");
  for (let i = 0; i < 3; i++) {
    try {
      const r = await fetch(url, {
        signal: AbortSignal.timeout(180000),
        redirect: "error",
      });
      if (r.ok) return Buffer.from(await r.arrayBuffer());
      if (r.status < 500 && r.status !== 429) break;
    } catch {}
    if (i < 2) await sleep(600 * (i + 1));
  }
  throw new Error("下载失败");
}
function products(content, mode) {
  const files = [];
  const audios = content.audios || [];
  check(audios.length >= 1 && audios.length <= 6, "未返回有效音轨");
  for (const [i, a] of audios.entries()) {
    const kind = ["speaker", "sfx", "bgm", "composite"].includes(a.type)
      ? a.type
      : "audio";
    files.push({
      name:
        mode === "separate" || audios.length > 1
          ? "track-" + (i + 1) + "-" + kind + ".wav"
          : "audio.wav",
      url: a.url,
    });
  }
  for (const sub of content.subtitles || []) {
    const ext = String(sub.format).split(".").pop();
    if (["srt", "jsonl"].includes(ext))
      files.push({ name: "audio." + ext, url: sub.url });
  }
  return files;
}
function validate(name, b) {
  check(b.length > 0, "文件为空");
  if (name.endsWith(".wav")) {
    check(
      b.toString("ascii", 0, 4) === "RIFF" &&
        b.toString("ascii", 8, 12) === "WAVE" &&
        b.length > 44,
      "无效 WAV",
    );
  } else if (name.endsWith(".jsonl")) {
    const lines = b.toString().trim().split(/\r?\n/);
    for (const line of lines) JSON.parse(line);
  } else check(b.toString().includes("-->"), "无效 SRT");
}
export async function main(
  args,
  env = process.env,
  submit = post,
  obtain = download,
) {
  const o = options(args);
  if (o.help) return { help };
  const root = path.resolve(o.project || ".");
  check(fs.statSync(root).isDirectory(), "项目目录无效");
  check(!o.run || !o.resume, "--run 与 --resume 互斥");
  if (o.resume)
    check(
      Object.keys(o).every((k) =>
        ["project", "env-file", "out", "resume"].includes(k),
      ),
      "恢复仅需原输出目录和原密钥",
    );
  const [key, source] = credentials(root, o, env);
  check(o.out, "请指定独立的 --out 目录");
  const out = path.resolve(root, o.out);
  const pending = path.join(out, ".pending");
  let job;
  if (o.resume) {
    check(key && exists(pending), "找不到待下载结果，或未提供原密钥");
    job = unseal(fs.readFileSync(pending), key);
  } else {
    const body = request(root, o),
      mode = o.mode || "mix";
    const info = {
      model,
      mode,
      keySource: key ? source : null,
      roles: body.content.map((c) => c.role || c.type),
      sampleRate: body.audio_config.sample_rate,
      promptChars: [...(body.content[0].text || "")].length,
      subtitles: body.include || [],
    };
    check(
      !exists(out),
      "输出目录已存在，请更换版本目录。若下载中断，使用 --resume。",
    );
    if (!o.run) return { preflight: true, ...info, submitted: false };
    check(key, "未找到 ARK_API_KEY，未发出请求");
    check(!JSON.stringify(body).includes(key), "请求内容中检测到密钥，已中止");
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.mkdirSync(out, { mode: 0o700 });
    const result = await submit(body, key);
    job = {
      info: {
        ...info,
        requestSHA256: hash(JSON.stringify(body)).toString("hex"),
        usage: result.usage,
      },
      content: result.content,
    };
    fs.writeFileSync(pending, seal(job, key), { flag: "wx", mode: 0o600 });
  }
  const artifacts = [];
  for (const { name, url } of products(job.content, job.info.mode)) {
    const dst = path.join(out, name);
    try {
      const prior = exists(dst);
      const b = prior ? fs.readFileSync(dst) : await obtain(url);
      validate(name, b);
      if (!prior) fs.writeFileSync(dst, b, { flag: "wx", mode: 0o600 });
      artifacts.push({
        name,
        bytes: b.length,
        sha256: hash(b).toString("hex"),
      });
    } catch {
      throw new Error(
        "生成已完成，文件 " +
          name +
          " 下载或校验未完成。请用同一 --out 和 --resume 恢复，勿重发生成。",
      );
    }
  }
  const missing = job.info.subtitles.filter(
    (x) => !artifacts.some((a) => a.name === "audio." + x.split(".").pop()),
  );
  const meta = { ...job.info, artifacts, missing, review: "pending" };
  fs.writeFileSync(path.join(out, "manifest.json"), json(meta), {
    mode: 0o600,
    flag: "wx",
  });
  fs.unlinkSync(pending);
  return meta;
}
if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  main(process.argv.slice(2))
    .then((x) => console.log(x.help || json(x)))
    .catch((e) => {
      console.error(
        e.message
          .replace(/https?:\/\/\S+/g, "[URL]")
          .replace(/Bearer\s+\S+/gi, "[redacted]"),
      );
      process.exitCode = 1;
    });
}
