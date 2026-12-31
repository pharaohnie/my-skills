# 火山方舟 Seed Audio 1.5 调用手册

先读 [提示词写作](seed-prompts.md)，按分镜在用户项目里写声音脚本，再用 [内置调用器](../scripts/seed-audio.mjs) 执行。不要从零写另一个客户端。模型为 `doubao-seed-audio-1-5-261128`，地址固定为 `https://ark.cn-beijing.volces.com/api/v3/contents/generations`。调用的是火山方舟 Content Generation API。依赖 Node.js 22.9+，本地参考文件需 ffprobe，试听、混音与视频检查需 FFmpeg。

## 密钥和文件位置

- 把 `--project` 指向本次项目根目录，省略时是命令当前工作目录。输入、输出和 `--env-file` 的相对路径均按项目根目录解析，绝对路径也可用。技能安装目录只存工具和模板。
- 显式指定 `--env-file` 时只读这个文件。否则先读进程环境变量 `ARK_API_KEY`，再读项目根目录的 `.env.local` 同名变量。不向父目录搜索，不拿其他项目的密钥兜底。已有共享密钥文件时用绝对路径显式指定，避免复制。
- 未配置时只指出缺少的变量与应放位置。不要要求用户把密钥粘贴到对话，勿打印文件内容、鉴权头、原始请求或带签名的下载地址。用忽略规则排除实际密钥与临时文件。素材和脚本只发送给已获授权的服务。
- 默认命令仅本地预检，显示密钥来源而不显示密钥。`keySource: null` 表示凭证未就绪。只优化提示词、只做调研或审片时不提交请求。用户已要求实际生成时，在已授权范围内预检后加 `--run`，无需重复确认。一次执行最多提交一次生成请求，按平台计费。

## 最小流程

在项目根目录执行。若技能放在仓库中，按实际位置设置 `SKILL_DIR`。先写项目声音脚本，下面的六秒样例仅供用户要求试音时使用。

```sh
SKILL_DIR="${CODEX_HOME:-$HOME/.codex}/skills/exhibition-video"
ENGINE="$SKILL_DIR/scripts/seed-audio.mjs"
PROJECT="$PWD"
node "$ENGINE" --project "$PROJECT" --mode mix \
  --script "$SKILL_DIR/assets/seed-demo.txt" --out audio/demo-01
```

真实制作命令示例，各条独立，按任务选用。使用项目自己的 `audio/score.txt` 等文件。不要把所有示例批量执行。

```sh
# 一次生成旁白、原创背景音乐与效果声的混音
node "$ENGINE" --project "$PROJECT" --mode mix --script audio/score.txt --out audio/take-01 --run

# 同一音色补录。脚本中写 @音频1
node "$ENGINE" --project "$PROJECT" --mode voice --script audio/line.txt \
  --ref audio/voice.wav --out audio/pickup-01 --run

# 将已有的授权混音分为独立音轨
node "$ENGINE" --project "$PROJECT" --mode separate --input audio/take-01/audio.wav \
  --script "$SKILL_DIR/assets/seed-tracks.txt" --out audio/tracks-01 --run

# 仅在已有 .pending 且下载未完成时执行，沿用原密钥，绝不重新生成
node "$ENGINE" --project "$PROJECT" --out audio/take-01 --resume
```

## 任务参数

| --mode | 使用方式 | 实际请求 |
|---|---|---|
| mix | 完整声音脚本，指定对白、场景、原创配乐和动作音的关系 | 文本生成一条混音，可加参考，默认请求两种字幕 |
| voice | 干声配音、角色对白和补录 | 附加干声约束，默认请求两种字幕 |
| music / ambience / sfx | 分别为原创器乐、环境底声、动作音写单独的脚本 | 每次仅生成一个目标，用提示词控制，无字幕 |
| separate | `--input` 加分轨要求脚本 | `separate_audio`，最多六轨，不能传入其他参考或调节语速等参数 |
| dub | `--video` 加 `--language`，如 zh、en、ja | `dubbing_video`，不传脚本和参考音色，返回译配音频及可用字幕，仍须合成视频 |

混音、配音、音乐、环境声和音效模式都需要 `--script`。含模式指令不超过 10000 字符，单次时长按 360 秒内设计。单次请求体上限 128 MB，脚本对本地文件按十进制 MB 保守预检。生成模式可用 `--speed` 与 `--gain`（−50 至 100）、`--pitch`（−12 至 12）。用 `--rate` 选择 WAV 采样率，默认 48000。需要片尾音频标识时用 `--watermark`，并核对适用的标识要求。

- `--ref` 可重复使用，最多六个，按实参顺序引用。可用本地 WAV、MP3（每段 2 至 30 秒且不超过 15 MB），或平台的 `speaker://`、`file://` 音色 ID。素材仅用于有权使用的说话人音色。分轨输入为单个本地 WAV 或 MP3，2 至 360 秒，不超过 90 MB。
- `--video` 用已授权可访问的 HTTPS 或 TOS 地址。配脚本时作为 `reference_video`，可同时加参考音色。翻配则使用 dub。脚本不上传本地视频，也不检查远程文件本身，提交前按文档确认格式、权限、分辨率和时长。
- `--image` 仅支持本地人物 PNG、JPEG、WebP，用于匹配说话人音色，不与视频或音色混用。不要用产品截图匹配音乐。

## 返回与恢复

每次用新的 `--out` 目录。常规输出为 `audio.wav`，旁白任务另取 `audio.srt`、`audio.jsonl`。分轨输出按实际返回类型保存为 `track-序号-类型.wav`，不能假定顺序等于提示词中的编号。`manifest.json` 记录模型、任务、哈希、用量、返回文件及缺失的字幕。检查 `missing` 与实际音频，未返回字幕时按实听重新对齐。视频翻配的 JSONL 可能为句级。输出文件不自动等于最终交付文件。

请求失败或超时时先检查服务端用量与状态。不要为同一任务自动重复 POST。生成已成功但下载失败时，目录中的 `.pending` 持有以原密钥加密的临时响应。尽快用 `--resume` 只下载缺少的产物。下载地址通常 24 小时内有效，完整保存后临时凭据自动删除。恢复前不要手工替换该目录的文件。未拿到原始响应或地址已失效时无法本地恢复。

最后按 [审片规程](review.md) 先听声音，再对照批准稿、数字和角色。音轨分离后检查串音、轨长和相位。将实际听到的台词、时间与原视频事件对齐，交付前再听一次编码后的作品。可用 `node --test "$SKILL_DIR/tests/seed-audio.test.mjs"` 做离线回归，无真实请求。

官方参考为 [生成音频 API](https://docs.volcengine.com/docs/ark/generate-audio-api?lang=zh)、[模型教程](https://console.volcengine.com/ark/region%3Acn-beijing/docs/seed-audio-1-5) 和 [提示词指南](https://console.volcengine.com/ark/region%3Acn-beijing/docs/seed-audio-1-5-prompt-guide)。接口变化时先核对上述文档。
