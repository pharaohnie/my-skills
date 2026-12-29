# 分阶段研究和预检

以下命令在项目工作区执行。TV 为技能的绝对路径。所有文件都在项目内。每次导出新建预检目录，示例用 pre。JSON 内的路径相对该 JSON 所在目录，指纹一律 SHA-256。脚本仅需 Python 标准库、ffmpeg 和 ffprobe。写出的回执不可覆盖。

## 1. 独立研究

正式制作和修订均执行。新建四个独立代理，尽量用空上下文，限制在用户指定范围。共享原件、版次、受众和明确要求。先不提供其他人的结论，要求各自看原页，按角色写独立文件。并发不足分批新建。所有角色使用工具返回的唯一身份，禁止代写。

| 文件及 role | 任务 |
|---|---|
| text.json / text | 标出原文、图表、例外和引用位置 |
| logic.json / logic | 复算推导或核实因果与适用条件，给出可判错的反例 |
| learn.json / learn | 判断先修要求、易误解之处、演示与练习顺序 |
| view.json / view | 选择表现方式、静态关系、运动极值和应放大检查的部位 |

每份含 role、agent、source_sha256、locator、finding、risk 六个字符串。主代理核实原件，疑点请新代理独立复核。把核实依据 basis 和采纳决定 decision 写入同目录 synthesis.json。原件或范围变化须重做。修复轮次中原件和范围均未变可引用同一研究目录。

```sh
python3 -B "$TV/scripts/preflight.py" study book.pdf research
```

成功生成 research/study.json。随后按 [教材核查](fidelity.md) 设计 plan.json。把逐句旁白、画内文字、镜头 ID、时间和预期动作写入 brief.txt。

## 2. 在首次绘制时验证

从原页确定各对象的关系。在制作前为每个镜头登记所有关键组件，使用稳定 ID。核对镜头表、工程实际调用及最终清单，重复出现的对象沿用 ID。按状态拆开，记录正常状态、过渡、极值、停留、反向和例外。检查类别如下。

| kind | 从渲染结果检查 |
|---|---|
| connection / isolation | 沿路径追踪是否连续，交点是否误接，内部与外部是否隔离 |
| boundary / contact | 有无越界、缝隙、穿透、重合或者错位 |
| direction / motion | 方向、目标、运动约束、先后和反转 |
| state / occlusion | 切换是否正确，描边、蒙版、覆盖层是否改变图意 |
| meaning | 文字、限定条件、归属、因果与指代 |

首次绘制按输出比例放大看局部，同时看全景。按最终屏幕坐标计算有效轮廓，纳入线宽、线帽、连接样式、阴影、裁切、相机和变换。共用的边界从同一几何基准生成。对象应接触时检查接触面，应分离时检查间隔。避免把合理遮挡、故意的错误示范或真实状态变化当成缺陷。布局框无法验证内部关系。

**同一组件跨镜头使用之前**，将首绘样本及验证写入 spec.json。含 component、expect、forbid、observation、status（核实后为 verified）、sample（可解码首绘文件），另附下述 rule 和 negative 或 method 和 limitation。先修复、复测后再推广到其他镜头。

```sh
python3 -B "$TV/scripts/preflight.py" component spec.json first.json
```

### 可计算关系

先用独立的几何数据、遮罩或渲染局部推导检测条件。对可以用固定区域表达的关系，在记录内附 rule 对象和 negative 路径。negative 为同构、同时间轴、故意违反该条关系的短片或预演副本。控制其他变量。实际预演为正例，两者都要复看，不能用损坏文件充当反例。

- rect 为 [左,上,宽,高]，单位为解码后的像素。frames 为 [起始帧,结束帧)，从零起算。每条仅覆盖所列镜头内部，关键动作连续检查。首绘可用局部时轴。预演和成片用同一成片时轴、帧率、尺寸。
- low、high 为 RGB 三整数数组，各通道含端点。metric 取 count 时统计区域中符合阈值的像素数，可测禁入区域、缺失或越界。horizontal 或 vertical 检验符合条件的像素能否以四邻接从左到右或从上到下贯通，输出 0 或 1。range 为每一帧允许值的闭区间 [最小,最大]。缩小区域排除绕行路径，分开检查通路、边缘及不应连通的位置。
- 单项调试用下列命令，rule.json 仅保存 rule 对象。发现不符合的帧会返回非零并指出首帧。解码或范围错误必须另行处理。
- 动态位置、复杂遮罩或文字语义无法由内置检测可靠判定时，改用独立轨迹检查、专项检测程序、逐帧局部或读听复查。在 method 写方法、范围、正反验证结果与证据路径，在 limitation 写限制。不得以填字段代替可执行检测。不得单凭颜色或同源动画变量确认教学含义。

```sh
python3 -B "$TV/scripts/preflight.py" test preview.mp4 rule.json
```

## 3. 制作中专项复查

每个专项独立新建代理，同一代理可按阶段追加本专项观察，无需每镜重启。优先验证高风险组件。预演合成后复查所有使用位置，专项报告绑定实际检查的输入。各角色写 pre 下同名 JSON。

| role | 时点与输入 | 覆盖 |
|---|---|---|
| content | 分镜完成，读原件及 brief | 所有镜头的讲解、条件、顺序和指代 |
| geometry | 核心图形首绘开始，最后核对 preview | 所有镜头的可见结构、边界、文字和复用 |
| motion | 关键动作预演，连续看 preview | 全部且仅 motion 镜头，记录前中后至少三个数字时刻及实际变化 |
| sync | 音画初合成，听看 preview 并读 srt | 所有镜头，记录实际语音、字幕、动作和静默 |

报告含 role、agent、input_sha256（content 绑定 brief，其余绑定 preview）、shots（镜头 ID 映射到实际观察字符串）、issues（字符串数组，无问题为 []）。sync 另填 srt_sha256。主代理先核实，有疑点请新代理。误报在 production.json 的 dismissed 中按「角色/从1起的问题序号」映射到含原文 issue 与依据 basis 的对象。可确认问题都要修复，在新目录复查，保留旧证据。保持各报告独立，任何参与研究、制作、复核的代理不得担任终审。

## 4. 预检和交付

pre/production.json 结构如下。用实际文件与内容替换占位值。每个镜头至少一条关系，多个状态或组件逐条记录。跨镜头复用时在 components 中按组件 ID 指向首绘清单和回执。

```json
{
  "study":"../research","brief":"brief.txt","plan":"plan.json",
  "preview":"preview.mp4","srt":"film.srt",
  "components":{"part":{"spec":"spec.json","receipt":"first.json"}},
  "relations":[
    {"id":"check1","shot":"s1","component":"part","kind":"meaning",
     "expect":"<预期>","forbid":"<错误反例>","observation":"<所见>",
     "method":"<实际方法>","limitation":"<局限>","status":"verified"}
  ]
}
```

```sh
python3 -B "$TV/scripts/preflight.py" check book.pdf pre
```

成功生成 ready.json 后才正式导出。检查容器题名、章节、音轨及字幕是否混入旧素材。每一轮按 [终审要求](release.md) 交给四名全新代理，release 和系列登记都会再次验证制作证据，在最终交付版上重跑内置规则。被退回的旧版按问题和下一版证据追溯。文件改变须重做受影响的检查并重新绑定。脚本可拒绝缺失、过期和不一致的证据，不能证明代理真实行为、发现未登记的对象或替代学科判断。主代理须核对实际调度、检查范围和问题处置。
