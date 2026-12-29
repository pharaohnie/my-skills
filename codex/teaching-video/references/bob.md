# Bob 建模与动画

先核对教材、系列和用户指定工具。将教材尺寸、单位、剖切位置、静止件、运动件、约束及错误反例写入项目镜头清单。示意比例与真实尺寸分开标明。

| 教学需要 | 推荐路线 |
|---|---|
| 剖面、材质、光照、固定视角特写 | Bob 渲染 PNG，文字在合成层绘制 |
| 截面随时间变化、参数驱动的形变或相机环绕 | Bob 原生逐帧重建，输出 PNG 序列 |
| 装配、分解、高亮、跟踪标注、复用同一模型 | Bob 全场景 GLB，Three.js 按旁白时间轴驱动 |
| 纯曲线、抽象向量、读数 | 沿用 SVG、Canvas 或 Three.js，按需叠加实体 |

## 环境和建模

- 查看 [Bob 仓库](https://github.com/bndrwe/bob) 及本机版本。CLI 用 bob --version 和 bob spec，按需读 bob spec anim、scene、materials、sculta、cli。只有 MCP 时用 Bob spec、eval、render(preview=true)、inspect，按当前工具参数指定项目路径。无 Bob 时评估替代工具，明确指定 Bob 的任务须报告缺失。无需依赖 Claude 技能目录。
- 在项目保存 .pipe。米、Z 向上、旋转参数用度，形体默认居中。不同材质和运动件独立命名。布尔切刀用下划线前缀隐藏并穿透目标。用 group 和 pivot 定义关节。可用 --set 生成参数对照，除研究变量外保持视角和尺度一致。
- 逐件核对 eval 的体积、包围盒、连通分量、水密性、孔洞及警告。包围盒仅做初筛。用截面、间隙计算或交集验证实际接触。检查轴线、啮合方向、遮挡和全行程穿插。修正意外断件和漏切。设计间隙触发警告时独立验证并记录依据，改用手动导出。

## 可运行的实体示例

从项目目录运行，TV 指向技能绝对路径。示例仅演示绕偏置轴旋转，省略连接件。脚本要求全新输出目录，保留失败证据。--expect 可省略，指定时列全名称，默认每件一个连通分量，多分量写作 name=2。CPU 参数适用于本机 bob-metal 1.0.3 光追不可用时，其他版本先核实支持或省略。

```sh
python3 -B "$TV/scripts/bob_scene.py" "$TV/examples/hinge.pipe" trial --cpu --expect post panel
# 仅在已安装 three 的项目中运行以下两行
cp -n "$TV/examples/hinge.mjs" ./hinge.mjs
node hinge.mjs trial/scene.glb
```

检查 geometry.json、preview.png 和 scene.glb。脚本对非水密、非正体积、分量异常或警告停止导出。首帧检查不能证明动态正确。手动导出用 bob eval --scene --out scene.glb model.pipe，漏掉 --scene 默认只导出最后一件。

## 动画与验收

1. Bob 原生路线在 render 中设置 frames 和 fps，t 为秒。先用 --preview --frames 4 试成本，再检查关键时刻。正式用 bob eval --render frames/f.png model.pipe，预建空目录，按 f_%04d.png 从 0 编码。GLB 只导出初始帧。几何变化不能靠播放该 GLB 复现。
2. 按 [Three.js 场景索引](threejs.md) 核对加载、变换和投影 API。Three.js 用 GLTFLoader 加载并保留层级。Bob 已转为 Y 向上，点坐标从 (x,y,z) 到 (x,z,-y)，避免重复旋转。对照预览复核相机、灯光和材质。用帧号和旁白时间算绝对姿态，避免累计误差。参考 hinge.mjs 检查初态、中点、终态和回跳，另测反向、错误轴等反例。渲染前更新世界矩阵和相机投影。
3. 逐帧将标注锚点经世界矩阵、相机投影转到最终画幅，检查相机背面、近裁面及深度遮挡。用可见轮廓或独立遮罩核对屏幕边界，接入 [布局和合成检查](production.md)。保留版本、源文件、参数、预览和关键动作证据，按原流程完成预检和整片验收。
