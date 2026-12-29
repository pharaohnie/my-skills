# 首片与系列管理

以下命令以技能目录为基准。将 ROOT、ID 和路径替换为实际值，项目路径建议用绝对路径。先扫描，再由制作人或代理根据证据判定。扫描不会写档或自动选择。

```sh
python3 -B scripts/series.py scan ROOT ID
python3 -B scripts/series.py show ROOT ID
```

## 选择规则

- 仅接受本书、本系列。参考样例只作启发。先确定最先制作并采用的完整单元，再找该单元的获选版本。优先级为用户当前指定、已核实档案、历史明确选择、同书唯一可靠正片。无历史且多集同风格时可暂以目录中最早的正片为推断，说明依据。若多版差异显著且无采用记录，给出候选差别，询问一次。
- 检查原工程、课名、标识、字幕、片尾和实际演示。时长相同也要比较典型画面。scan 标出的文件需复核，试配、无声中间渲染、下载示例、不同版次不能仅凭文件名决定。扫描跳过隐藏目录、符号链接和依赖目录。无效文件或缺少 ffprobe 时先诊断，不能据此判断无首片。
- matched 表示内容指纹一致。重命名时按匹配路径读取。missing_or_changed 表示可能迁移或被替换，按档案和候选对照，保留原基准直到确认。unbound 仅表示没有对应档案，仍要先检查已有视频。
- 分别查看封面、讲解、演示、停顿、单行/双行字幕、无字幕和结尾，按同类镜头对照。工程与成片不一致时以实际采用的版本为准。仅有 MP4 可测字高占比、颜色、区域、停顿和响度。记录时间码、采样依据和不确定性。不能从 MP4 确定字体文件、源字号、TTS ID 或克隆许可。未获准复刻声音时只使用可用的授权声音，说明近似结果。
- 视觉可以跨语言共享，语速、术语发音和换行分别保存。若用户指定独立语言系列，分设 ID。读写限本系列；脚本中的 ID 可用汉字、字母、数字、下划线和连字符。

## 保存

将实际观察结果写为项目内 style.json。以下仅展示字段形状，值须替换。可增加用户指定的其他字段，禁止保存密钥、授权头和下载链接。

```json
{
  "visual": {"cover":"构图与标题层级","palette":"颜色与语义","font":"字体与比例","motion":"镜头与转场","end":"片尾规则","assets":"共享资源相对路径"},
  "narration": {"language":"语言","voice":"已知音色或未知","rate":"参数或实测语速","delivery":"讲解口吻、停顿、响度"},
  "captions": {"placement":"边距与避让区","type":"字体与字高","backdrop":"背景、阴影、描边","wrap":"断行规则"},
  "teaching": {"audience":"受众","structure":"叙事和互动习惯","constraints":"时长等正式要求"},
  "evidence": {"book":"书名、版次与用途","confirmed":"用户选择与工程依据","estimated":"估计项、时间码和误差"}
}
```

首片通过检查后可登记为当前工作基准，注明是 AI 首次设计或用户已确认，不能虚构用户批准。后续命令各自独立使用。文件路径按终端当前目录解析，视频必须在 ROOT 内。

```sh
python3 -B scripts/series.py adopt ROOT ID --unit 单元名 --video VIDEO --release release.json --style STYLE --reason 选用依据
python3 -B scripts/series.py episode ROOT ID --unit 后续单元 --video VIDEO --release release.json --reason 本集说明
python3 -B scripts/series.py revise ROOT ID --style UPDATED_STYLE --reason 系列变更依据
```

revise 要传保留未变字段的完整新风格。仅当首片本身换版时追加 --video NEW_FIRST --release release.json。保留旧文件和历史。单集例外用 episode 的说明记录。一本书首次批量生产时先完成首片，再展开后续工作，同一档案串行写入。风格版本保存在 ROOT/.teaching-video/ID/series.json，禁止直接抹掉旧记录。

按需在同级维护 curriculum.json（单元、页码、先修、易错点、已讲和待讲）、[pronunciation.json](voice.md#中文多音字预检)（语境、朗读法、音色与复听结果）、共享资源和渲染代码。不强制移动现有文件。用户要求只调研或预览时不登记为正式首片。

所有带视频的写档动作都重新执行[四代理整片验收](release.md)，核对实际视频指纹并保存证据摘要。历史记录仍可读，但不作为新视频的验收凭证。
