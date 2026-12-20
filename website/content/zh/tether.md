# BlueROV2 脐带缆与绞车

水面导缆器上的张力达到设定值时，绞车松开制动器，开始放缆。即使 ROV 掉头返回，多余的缆绳也会留在水中，直到你发出收缆指令。

准备[两个终端](terminals.md)。在装有 Cargo 和 Rust 的 POSIM 工作空间中构建，并在每个终端加载工作空间的环境设置。

{{CODE:tether:0}}

## bluerov2 playground

BlueROV2 从水面下潜，着底后上浮到水深 2.32 m 处，悬停 4 秒，再次下潜并对准隧道入口。等艇尾完全驶出隧道后，ROV 才转向 180°，再向前驶过同一条隧道返回。返程时绞车不收缆，松弛的缆绳在 0.17 m/s 的横流作用下弯折。

`control.py` 中的 `stage` 表按阶段列出目标位置 (x, y, z)，采用 Gazebo 世界坐标系，单位为米。外部控制器对艇体坐标系下的速度进行积分来推算位置，并根据前视声呐的测距结果和缆绳状态判断何时进入下一阶段。控制器向 ArduSub SITL 发送 MAVLink `MANUAL_CONTROL` 指令，无需上传航点。ArduSub 驱动推进器，摄像机记录穿越过程。

三个演示的目标速度均为实时 1 倍速。Playground 的前视声呐保持 130° 的水平视场角，将垂直视场角缩小到 2°，并向上倾斜 5°，以免下缘波束掠过池底。

<figure><video controls preload="none" playsinline aria-label="BlueROV2 往返穿越同一条隧道" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/zh/tunnel.mp4"></video><figcaption>在同一次 POSIM 仿真中，同步录制了 Gazebo 外部相机、ROV 艇载相机和声呐的画面。外部相机看不到被池壁或隧道壁挡住的那部分缆绳。为便于观察，直径 7.6 mm 的缆绳在画面中按 14 mm 显示。</figcaption></figure>

两个示例都需要完整的 POSIM 环境，包括 ROS 2、`gz-sim10`、POSIM Underwater 和上面构建的 Rust 脐带缆软件包。原生插件在 macOS 上的扩展名为 `.dylib`，在 Linux 上为 `.so`。运行隧道示例前，请确保能通过 `PATH` 找到 `ardusub`，安装 Python 包 `numpy`、`Pillow` 和 `pymavlink`，并留出本地端口 9232。

{{CODE:tether:1}}

返程驶出隧道后，控制器首次检测到预警时会沿扭转的反方向修正目标航向，并在定点悬停期间保留该修正量。对比测试时，可在运行 `mission.py` 时加上 `--no-twist-avoidance`。预警和仿真自动停止功能仍然有效。

任务会自动在本机启动不带图形界面的 Gazebo 服务器。要实时观看，请在第二个终端加载同一工作空间的环境，将 `GZ_PARTITION` 设为第一个终端输出的值，将 `GZ_IP` 设为 `127.0.0.1`，然后运行 `gz sim -g`。运行目录中的 `nav.csv` 记录导航估计值，`cable.csv` 记录缆绳状态。缆绳触发安全保护时，任务会停止。

## 在 MOSAiC 海冰下方开展测量

海冰底面的几何形状取自 2020 年 5 月 5 日的 [MOSAiC 海冰观测数据](https://doi.org/10.1594/PANGAEA.971872)（Anhaus 等，2024，CC BY 4.0）。这片区域共有 99 × 99 个测点。网格保留了海冰吃水深度的实测值和原始测点间距。间距约为 0.5 m，各处略有不同。冰面的颜色和纹理仅用于示意。实时演示和视频中的艇体和声呐外壳采用相同的物理渲染材质。

<figure><video controls preload="none" playsinline aria-label="BlueROV2 Heavy 在海冰下方测量冰层底面" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>BlueROV2 Heavy 在水深 5.45 m 处从冰脊下方通过，停留 4 秒，再后退 1.4 m。随后保持艏向，再次前进并上浮至水深 3.85 m。多波束声呐朝向海冰。</figcaption></figure>

{{CODE:tether:2}}

在 `ice` 世界中，出缆口位于冰底下方 30 cm，水深 1.87 m。演示假设使用外径 3 mm、每米质量 8.2 g 的带护套光纤。在密度为 1,025 kg/m³ 的海水中，扣除浮力后，每米光纤受到约 0.0094 N 的向下净力。ROV 离得越远，缆绳下垂越明显。卷筒端张力达到 0.35 N 时开始放缆，放缆时的摩擦阻力为 0.28 N。ROV 后退时卷筒不会自动收缆，松弛的部分会缓慢下沉。为便于观察，画面中的缆绳直径为 16 mm。通过 `/ice/tether` 可查看放缆长度和张力。

## 运行绞车示例

在[示例场景](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf)中，装有压载物的 BlueROV2 靠自重下沉，从导缆器拉出缆绳。这个示例用单个刚体演示绞车的工作过程，无需隧道、自动驾驶仪或声呐。

启动 Gazebo。随着 ROV 下沉，艇尾橙色连接件与水面之间的缆绳逐渐伸长。

{{CODE:tether:3}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="黄色脐带缆连接水面导缆器和正在下潜的 BlueROV2 艇尾"></figure>

等待 ROV 着底。在第二个终端读取状态，启动收缆，在 ROV 上升时再次读取状态。

{{CODE:tether:4}}

等待 `mode` 变为 `min`。解除收缆指令后，ROV 会再次下沉。

{{CODE:tether:5}}

## SDF 模板

将以下插件放在 ROV 的 `<model>` 内。用世界坐标系指定 `anchor`，用 `link_name` 所指连杆的坐标系指定 `attachment` 和 `hull_center`。三个位置都以米为单位。初始时两端不能重合，`initial_length` 要足以连接两端。300 m 是放缆长度上限。连接点应位于艇体碰撞盒外，与盒面的距离须大于缆绳半径。

bluerov2 playground 用 `<spacing>0.05</spacing>` 设置节点的目标间距，单位为米。放缆长度相同时，间距减半，单元数约为原来的两倍。节点数随收放缆自动调整。`cable.csv` 中的 `nodes` 记录实际节点数，`solver_us` 记录每步计算耗时（μs）。 海冰演示使用 `<spacing>0.06</spacing>`。

如需单独调节系绳的亮度，可像 bluerov2 playground 一样设置 `<visual_brightness>1.55</visual_brightness>`。冰下测量和绞车示例均使用 `1.25`。默认值为 1，范围为 0 到 2。设为 0 时仅隐藏系绳，动力学计算继续运行。系绳仍受场景光照影响。`visual_diameter` 指定绘制的直径（米）。两项设置均不影响阻力、浮力或声呐。

{{CODE:tether:6}}

示例参数对应会下沉的缆绳。请根据实际使用的缆绳标定参数。物理计算采用 `diameter`。将 `visual_diameter` 设为正值后，Gazebo 的 `MarkerManager` 会绘制缆绳。请在自定义场景中保留这个 GUI 插件。

## 缆绳如何向 ROV 传递力和力矩

- **重力与浮力** — 单位长度上向下的载荷为 `(mass_per_m − density × displaced_area) × 9.81` N/m。结果为负时，缆绳上浮。分别测量每米缆绳的干质量和排水体积。单位长度的附加质量为 `added_mass × density × displaced_area` kg/m。
- **海流** — Rust 求解器将水相对于运动缆绳的速度分解为法向和切向分量。两个方向的阻力分别与对应速度分量的平方成正比，阻力系数为 `cd_normal` 和 `cd_tangent`。用 `current` 指定世界坐标系中的流速（m/s），也可以向 `/ocean_current` 发布 `gz.msgs.Vector3d` 来更新流速。
- **拉伸与弯曲** — 求解器在导缆器一端增减缆段，用轴向刚度 `ea`（N）建立三对角线性方程组来求解轴向约束，同时考虑弯曲刚度 `ei`（N·m²）。减小 `spacing`（m）可以更细致地模拟急弯，也会增加计算量。使用更长的缆绳前，先缩小间距并缩短 `substep`（秒），再检查峰值张力和接触情况。
- **扭转** — 求解器沿缆绳传递参考坐标系，跟踪末端连接件相对于该坐标系的转角。沿最后一段缆绳轴向的回复力矩为 `−gj × twist / length`（N·m）。ROV 转向 180° 并不一定会使缆绳扭转半圈。

每次更新物理状态前，[Gazebo 适配器](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc)将连接件的位置和姿态传给 [Rust 求解器](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src)，再调用 `AddWorldWrench` 将返回的力和力矩施加在连接点上。

## 读取绞车和接触状态

`status` 话题的消息类型是 `gz.msgs.Param`。如果更改模型名称，请将命令中的 `bluerov2` 换成对应名称。

| 信号 | 含义 |
| --- | --- |
| `mode`、`length` | 张力达到 `payout_on`（N）时开始放缆，低于 `payout_off` 时卷筒减速直至停止。`max` 表示缆绳已全部放出。长度以米为单位。 |
| `anchor_N`、`peak_N` | 一个物理步长内导缆器的平均载荷和所有缆段中的最大张力。负载越大，收缆越慢。负载达到 `retrieve_limit` 时绞车停转，负载降低后继续收缆，缆长达到 `min_length` 时停止。 |
| `floor_drag_N`、`self_N`、`hull_N` | 分别表示海底摩擦力、缆绳自接触力和艇体接触力。用 `floor_z` 指定海底高度，用 `hull_size` 设置随艇体移动的碰撞盒尺寸。 |
| `twist`、`wrap` | 分别表示有正负之分的轴向扭转角和障碍物接触区域的局部弯曲程度，单位均为弧度。仅凭这两个角度无法判断缆绳是否打结。 |
| `twist_ratio`、`twist_warning` | 扭转比例为 `abs(twist) / max_twist`。当比例达到或超过阈值时，预警标志为 `true`。Playground 将这两个值写入 `cable.csv`。 |

要模拟隧道，请创建名为 `tunnel` 的静态模型，为它配置三角网格碰撞几何体，并在插件内添加 `<mesh_model>tunnel</mesh_model>`。静态圆柱体可以用 `<cylinder_model>post</cylinder_model>` 指定。需要逐一列出障碍物。仅用于显示的几何体无法阻挡缆绳。

默认情况下，缆绳接触自身时仿真会停止。模板启用了 `resolve_self_contact`，松弛的缆绳可以弯折、相互接触并在摩擦作用下滑动。如果求解后仍有较深的重叠，仿真可能停止。可通过 `event` 查看原因。达到 `max_tension`（N）、`max_twist`（弧度的绝对值）或 `max_wrap`（弧度）中的任一阈值时，插件也会停止 Gazebo。

用 `max_twist` 设置扭转停止角。默认值为 4π rad（两圈），Playground 设为 3.14 rad（约半圈）。在插件的 SDF 中用 `<twist_warning_ratio>0.8</twist_warning_ratio>`（默认值）设置预警阈值。该值必须大于 0 且小于 1。卷筒不会自动消除扭转。
