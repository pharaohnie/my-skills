// Strictly offline. The fake service never receives a real project or a real key.
import test from "node:test";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { main, request } from "../scripts/seed-audio.mjs";
const key = "unit-test-value-only",
  env = { ARK_API_KEY: key };
function setup(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "exhibition-voice-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const put = (n, v) => fs.writeFileSync(path.join(root, n), v);
  const script = "line.txt";
  put(script, "[0s:4s] 旁白说：“两小时。”");
  const args = ["--project", root, "--out", "take"];
  const run = [...args, "--script", script, "--run"];
  return { root, put, script, args, run };
}
function wave() {
  const b = Buffer.alloc(96044);
  b.write("RIFF");
  b.writeUInt32LE(b.length - 8, 4);
  b.write("WAVEfmt ", 8);
  b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20);
  b.writeUInt16LE(1, 22);
  b.writeUInt32LE(24000, 24);
  b.writeUInt32LE(48000, 28);
  b.writeUInt16LE(2, 32);
  b.writeUInt16LE(16, 34);
  b.write("data", 36);
  b.writeUInt32LE(b.length - 44, 40);
  return b;
}
test("project root, override isolation, no submission or output on preflight", async (t) => {
  const { root, put, args, run } = setup(t);
  const preview = [...args, "--script", "line.txt"];
  assert.equal((await main(preview, {})).keySource, null);
  await assert.rejects(main(run, {}), /ARK_API_KEY/);
  put(".env.local", "ARK_API_KEY=" + key);
  assert.equal((await main(preview, {})).keySource, ".env.local");
  assert.equal((await main(preview, env)).keySource, "ARK_API_KEY");
  put("other.env", 'ARK_API_KEY="explicit-other"');
  assert.equal(
    (await main([...preview, "--env-file", "other.env"], env)).keySource,
    "--env-file",
  );
  await assert.rejects(main([...run, "--env-file", "missing"], env), /不存在/);
  assert.ok(!fs.existsSync(path.join(root, "take")));
  await assert.rejects(
    main([...run, "--env-file", "other.env"], env, async (_, k) => {
      assert.equal(k, "explicit-other");
      throw Error("sent once");
    }),
    /sent once/,
  );
});
test("mode routing and incompatible combinations", (t) => {
  const { root, script, put } = setup(t);
  const build = (o) => request(root, { script, ...o });
  for (const mode of ["mix", "music", "voice", "ambience", "sfx"]) {
    const req = build({ mode });
    assert.equal(req.output_format, "wav");
    assert.equal(Boolean(req.include), ["voice", "mix"].includes(mode));
  }
  const v = build({
    video: "tos://bucket/sample.mp4",
    ref: ["speaker://demo", "file://voice1"],
    pitch: "-1",
  });
  assert.deepEqual(
    v.content.map((c) => c.role),
    [undefined, "reference_video", "reference_audio", "reference_audio"],
  );
  assert.equal(v.audio_config.pitch_rate, -1);
  const dub = request(root, {
    mode: "dub",
    video: "https://example.invalid/x.mov",
    language: "en",
  });
  assert.equal(dub.content[0].role, "dubbing_video");
  assert.equal(dub.content.length, 1);
  assert.equal(dub.dubbing_config.target_language, "en");
  for (const o of [
    { mode: "dub", language: "en", video: "tos://b/file.mp4" },
    { mode: "separate" },
    { video: "/tmp/in.mp4" },
    { image: "pic.png", ref: ["speaker://x"] },
    { rate: "12000" },
    { pitch: "22" },
    { ref: Array(7).fill("speaker://v") },
  ]) {
    assert.throws(() => build(o));
  }
  for (const input of [
    "",
    "[3s:2s] 问好",
    "[0s:401s] 太长",
    "@音频2",
    "a".repeat(10001),
  ]) {
    put(script, input);
    assert.throws(() => build({}));
  }
});
test("local reference, separation, distinct returned tracks", async (t) => {
  const { root, put, script, run } = setup(t);
  put("in.wav", wave());
  const r = request(root, { script, ref: ["in.wav"] });
  assert.equal(r.content[1].role, "reference_audio");
  assert.match(r.content[1].audio_url.url, /^data:audio\/wav;base64,/);
  const result = await main(
    [...run, "--mode", "separate", "--input", "in.wav"],
    env,
    async (body) => {
      assert.equal(body.content[1].role, "separate_audio");
      assert.equal(body.include, undefined);
      return {
        content: {
          audios: ["speaker", "speaker", "sfx", "bgm"].map((type) => ({
            type,
            url: "https://example.invalid/a",
          })),
        },
      };
    },
    async () => wave(),
  );
  assert.equal(new Set(result.artifacts.map((f) => f.name)).size, 4);
});
test("download failure, wrong-key rejection, download-only recovery and duplicate guard", async (t) => {
  const { root, args, run } = setup(t);
  let count = 0;
  const url = "https://example.invalid/data?signature=fake-signature";
  const submit = async () => {
    count++;
    return {
      content: {
        audios: [{ url }],
        subtitles: [{ url: url + "S", format: "srt" }],
      },
    };
  };
  const dst = path.join(root, "take");
  await assert.rejects(
    main(run, env, submit, async (u) =>
      u === url ? wave() : Buffer.from("bad"),
    ),
    /resume/,
  );
  const b = fs.readFileSync(path.join(dst, ".pending"));
  for (const secret of [key, url]) assert.ok(!b.includes(secret));
  const resume = [...args, "--resume"];
  await assert.rejects(
    main(resume, { ARK_API_KEY: "incorrect" }, submit),
    /原密钥/,
  );
  const meta = await main(resume, env, submit, async (u) => {
    assert.equal(u, url + "S");
    return Buffer.from("1\n00:00:00,000 --> 00:00:01,000\n测试");
  });
  assert.deepEqual(meta.missing, ["subtitles.jsonl"]);
  for (const secret of [url, key])
    assert.ok(!JSON.stringify(meta).includes(secret));
  assert.ok(!fs.existsSync(path.join(dst, ".pending")));
  await assert.rejects(main(run, env, submit), /已存在/);
  assert.equal(count, 1);
});
test("CLI help never leaks an unknown flag value", () => {
  try {
    execFileSync(
      process.execPath,
      [
        fileURLToPath(new URL("../scripts/seed-audio.mjs", import.meta.url)),
        "--api-key",
        key,
      ],
      { stdio: "pipe" },
    );
    assert.fail();
  } catch (e) {
    assert.match(e.stderr.toString(), /--help/);
    assert.ok(!e.stderr.includes(key));
  }
});
