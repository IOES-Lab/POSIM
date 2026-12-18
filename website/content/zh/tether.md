# BlueROV2 脐带缆与绞车

水面导缆器上的张力达到设定值时，绞车松开制动器，开始放缆。即使 ROV 掉头返回，多余的缆绳也会留在水中，直到你发出收缆指令。

<figure><video controls preload="none" playsinline aria-label="BlueROV2 往返穿越隧道" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/zh/tunnel.mp4"></video><figcaption>这段 Gazebo 回放记录了启用 ArduSub SITL 和多波束声呐的航行过程。艇尾完全驶出隧道后，ROV 转向 180°，再向前驶过同一条隧道。观察绞车停止收缆时，黄色缆绳如何在横流作用下弯折回绕。</figcaption></figure>

## 运行绞车示例

在[示例场景](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf)中，装有压载物的 BlueROV2 靠自重下沉，从导缆器拉出缆绳。这个示例用单个刚体演示绞车的工作过程，无需隧道、自动驾驶仪或声呐。

准备[两个终端](terminals.md)。在装有 Cargo 和 Rust 的 POSIM 工作空间中构建，并在每个终端加载工作空间的环境设置。

{{CODE:tether:0}}

启动 Gazebo。随着 ROV 下沉，艇尾橙色连接件与水面之间的缆绳逐渐伸长。

{{CODE:tether:1}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="黄色脐带缆连接水面导缆器和正在下潜的 BlueROV2 艇尾"></figure>

等待 ROV 着底。在第二个终端读取状态，启动收缆，在 ROV 上升时再次读取状态。

{{CODE:tether:2}}

等待 `mode` 变为 `min`。解除收缆指令后，ROV 会再次下沉。

{{CODE:tether:3}}

## SDF 模板

将以下插件放在 ROV 的 `<model>` 内。用世界坐标系指定 `anchor`，用 `link_name` 所指连杆的坐标系指定 `attachment` 和 `hull_center`。三个位置都以米为单位。初始时两端不能重合，`initial_length` 要足以连接两端。300 m 是放缆长度上限。连接点应位于艇体碰撞盒外，与盒面的距离须大于缆绳半径。

{{CODE:tether:4}}

示例参数对应会下沉的缆绳。请根据实际使用的缆绳标定参数。物理计算采用 `diameter`。将 `visual_diameter` 设为正值后，Gazebo 的 `MarkerManager` 会绘制缆绳。请在自定义场景中保留这个 GUI 插件。

## 缆绳如何向 ROV 传递力和力矩

- **重力与浮力** — 单位长度上向下的载荷为 `(mass_per_m − density × displaced_area) × 9.81` N/m。结果为负时，缆绳上浮。分别测量每米缆绳的干质量和排水体积。单位长度的附加质量为 `added_mass × density × displaced_area` kg/m。
- **海流** — Rust 求解器将水相对于运动缆绳的速度分解为法向和切向分量。两个方向的阻力分别与对应速度分量的平方成正比，阻力系数为 `cd_normal` 和 `cd_tangent`。用 `current` 指定世界坐标系中的流速（m/s），也可以向 `/ocean_current` 发布 `gz.msgs.Vector3d` 来更新流速。
- **拉伸与弯曲** — 求解器在导缆器一端增减缆段，用轴向刚度 `ea`（N）建立三对角线性方程组来求解轴向约束，同时考虑弯曲刚度 `ei`（N·m²）。减小 `spacing`（m）可以更细致地模拟急弯，也会增加计算量。使用更长的缆绳前，先缩小间距并缩短 `substep`（秒），再检查峰值张力和接触情况。
- **扭转** — 求解器沿缆绳传递参考坐标系，跟踪末端连接件相对于该坐标系的转角。沿最后一段缆绳轴向的回复力矩为 `−gj × twist / length`（N·m）。ROV 转向 180° 并不一定会使缆绳扭转半圈。

每次更新物理状态前，[Gazebo 适配器](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc)将连接件的位置和姿态传给 [Rust 求解器](https://github.com/IOES-Lab/POSIM/tree/main/gazebo/posim_gz_tether/src)，再调用 `AddWorldWrench` 将返回的力和力矩施加在连接点上。

## 读取绞车和接触状态

`status` 话题的消息类型是 `gz.msgs.Param`。如果更改模型名称，请将命令中的 `bluerov2` 换成对应名称。

| 信号 | 含义 |
| --- | --- |
| `mode`、`length` | 张力达到 `payout_on`（N）时开始放缆，低于 `payout_off` 时卷筒减速直至停止。`max` 表示缆绳已全部放出。长度以米为单位。 |
| `anchor_N`、`peak_N` | 一个物理步长内导缆器的平均载荷和所有缆段中的最大张力。负载越大，收缆越慢。负载达到 `retrieve_limit` 时绞车停转，负载降低后继续收缆，缆长达到 `min_length` 时停止。 |
| `floor_drag_N`、`self_N`、`hull_N` | 分别表示海底摩擦力、缆绳自接触力和艇体接触力。用 `floor_z` 指定海底高度，用 `hull_size` 设置随艇体移动的碰撞盒尺寸。 |
| `twist`、`wrap` | 分别表示有正负之分的轴向扭转角和障碍物接触区域的局部弯曲程度，单位均为弧度。仅凭这两个角度无法判断缆绳是否打结。 |

要模拟隧道，请创建名为 `tunnel` 的静态模型，为它配置三角网格碰撞几何体，并在插件内添加 `<mesh_model>tunnel</mesh_model>`。静态圆柱体可以用 `<cylinder_model>post</cylinder_model>` 指定。需要逐一列出障碍物。仅用于显示的几何体无法阻挡缆绳。

默认情况下，缆绳接触自身时仿真会停止。模板启用了 `resolve_self_contact`，松弛的缆绳可以弯折、相互接触并在摩擦作用下滑动。如果求解后仍有较深的重叠，仿真可能停止。可通过 `event` 查看原因。达到 `max_tension`（N）、`max_twist`（弧度的绝对值）或 `max_wrap`（弧度）中的任一阈值时，插件也会停止 Gazebo。
