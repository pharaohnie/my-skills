# Three.js 教学镜头索引

## 第一层 · 选型和时间轴

按本集教学目标选下表的一行或几行。实体精度由 [Bob](bob.md) 检查，Three.js 接收完整 GLB 并控制视角和运动。曲线、向量和粒子可直接参数化生成。定量比较优先正交投影，空间深度演示可用透视投影。继承首片的构图、配色和节奏。

先确认项目实际 three 版本、渲染后端与插件来源。核心库和 addons 用同一个版本。已有项目不因缓存版本而升级。脚本从 --project 逐级向上查 node_modules/three，默认从当前目录开始。无安装时按锁文件传 --version，未指定则以 0.188.0 为参考。非标准依赖布局需自行核对实际解析路径。新项目可选与离线库匹配的版本。

## 第二层 · 按类查 API，按问题查教程

TV 指技能绝对路径，在教材项目目录执行。只用 Python 标准库，无需联网。api 优先读项目包内的官方 JSDoc，找不到安装包才使用同版内置源码。省略成员名可看签名列表，继承成员查基类。manual 读官方英文教程正文。省略文档名可列目录。--limit 和 --start 控制每次读取行数。

```sh
python3 -B "$TV/scripts/threejs_docs.py" api GLTFLoader parseAsync
python3 -B "$TV/scripts/threejs_docs.py" api Vector3 project --limit 10
python3 -B "$TV/scripts/threejs_docs.py" manual scenegraph --version 0.188.0
```

## 第三层 · 官方示例源码

用最接近的示例核实接口组合。可指定代码关键词，显示首次命中附近的源代码。示例 HTML 供阅读，外部模型、纹理及运行依赖未打包。保留示例适用的初始化步骤，替换资源、交互循环和时钟。不得把示例演示数值当作教材依据。

```sh
python3 -B "$TV/scripts/threejs_docs.py" example webgl_clipping_stencil stencilWrite
python3 -B "$TV/scripts/threejs_docs.py" example css2d_label CSS2DObject
```

| 镜头 | api 类或成员 | manual | example |
|---|---|---|---|
| Bob 零件加载与层级 | GLTFLoader、Object3D.getObjectByName、Group | load-gltf、scenegraph | webgl_loader_gltf |
| 关节、装配和爆炸图 | Quaternion、Matrix4、Object3D.updateMatrixWorld | matrix-transformations | webgl_animation_keyframes |
| 旁白驱动关键帧 | AnimationMixer.setTime、AnimationClip | animation-system | webgl_animation_keyframes |
| 正交测量、透视、三视图 | OrthographicCamera、PerspectiveCamera、WebGLRenderer.setViewport | cameras | webgl_camera、webgl_multiple_views |
| 剖切、切面封口 | Plane、Material.clippingPlanes、WebGLRenderer.localClippingEnabled | materials | webgl_clipping、webgl_clipping_stencil |
| 跟踪标签与遮挡 | Vector3.project、CSS2DRenderer、Raycaster | align-html-elements-to-3d、picking | css2d_label、webgl_interactive_cubes |
| 灯光、阴影和颜色 | MeshStandardMaterial、DirectionalLight、WebGLRenderer | lights、shadows、color-management | webgl_shadowmap |
| 场、波、粒子 | ShaderMaterial、BufferGeometry、InstancedMesh | rendering-on-demand | webgl_shader、webgl_points_waves、webgl_instancing_dynamic |
| 轮廓拉伸 | ExtrudeGeometry、Shape | scenegraph | webgl_geometry_extrude_shapes |

## 接回制作流程

- 以帧号除以帧率得到秒数，映射到旁白区间。每帧从初态计算绝对变换，动画混合器核实时间缩放与循环边界。测试回跳、停顿、终帧和错误方向反例。
- Bob 导出已是 Y 向上。检查节点、轴心、单位、材质和光照。平面裁剪只改变可见性，封口另验模板缓冲，实体截面尺寸回到几何模型核查。
- 更新相机、世界矩阵和投影，按最终像素换算锚点。CSS2D 属于 DOM，单独导出 WebGL 画布会漏标签。合成时捕获完整图层或在画面层绘制。检查深度遮挡、字幕安全区和全帧边界，接回 [制作与验收](production.md)。

## 版本与来源

[离线库](threejs/r188/) 来自 [three 0.188.0](https://www.npmjs.com/package/three/v/0.188.0) 的 src 与 examples/jsm 官方源码，以及 [r188 仓库](https://github.com/mrdoob/three.js/tree/r188) 的 manual/pages 和 examples 选篇。保留 LICENSE 和 package.json。可直接搜索源文件、跟踪调用和继承关系。例如从 [GLTFLoader.js](threejs/r188/examples/jsm/loaders/GLTFLoader.js) 查看加载逻辑，从 [Object3D.js](threejs/r188/src/core/Object3D.js) 查看坐标变换。运行项目仍使用 npm 包 three。

版本不匹配时脚本拒绝套用缓存。查项目包源码及对应发布标签的手册和示例，核实补丁差异。在线 [API](https://threejs.org/docs/)、[教程](https://threejs.org/manual/) 和 [示例](https://threejs.org/examples/) 可用于发现条目，使用前对照目标版本。缺少对应资料时标明未验证项。
