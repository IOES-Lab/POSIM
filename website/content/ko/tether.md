# BlueROV2 테더와 윈치

수면에 고정된 가이드에 걸리는 장력이 설정값에 이르면 윈치의 브레이크가 풀리고 테더가 사출됩니다. ROV가 출발점으로 돌아와도 회수를 명령하기 전까지 여분의 줄은 물속에 남습니다.

[터미널 두 개](terminals.md)를 준비하세요. Cargo와 Rust를 사용할 수 있는 POSIM 작업 공간에서 빌드합니다. 터미널마다 작업 공간의 환경 설정을 불러오세요.

{{CODE:tether:0}}

## bluerov2 playground

BlueROV2는 수면에서 출발해 바닥에 안착한 뒤 수심 2.32 m까지 올라옵니다. 이 수심에서 4초간 머문 다음 다시 내려가 터널 입구에 정렬합니다. 기체 꼬리까지 터널을 완전히 빠져나오면 180° 선회한 뒤 전진으로 같은 터널을 통과해 돌아옵니다. 이때 윈치가 테더를 회수하지 않아 느슨해진 줄이 0.17 m/s의 횡류에 밀려 접힙니다.

`control.py`의 `stage`에 단계별 목표 위치 (x, y, z)를 지정합니다. 좌표는 Gazebo 월드 좌표계를 따르며 단위는 m입니다. 외부 제어기는 기체 좌표계의 속도를 적분해 위치를 추정하고 전방 소나로 잰 거리와 테더 상태를 확인해 다음 단계로 넘어갑니다. 경유점을 업로드하지 않고 ArduSub SITL에 MAVLink `MANUAL_CONTROL` 명령을 보냅니다. ArduSub가 추진기를 구동하고 카메라는 통과 과정을 기록합니다.

세 데모 모두 실시간 1배속을 목표로 합니다. Playground의 전방 소나는 수평 시야각 130°를 유지하고 수직 시야각을 2°로 좁혔습니다. 아래쪽 빔이 바닥을 스치지 않도록 소나를 위로 5° 기울였습니다.

<figure><video controls preload="none" playsinline aria-label="BlueROV2가 같은 터널을 왕복하는 모습" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/ko/tunnel.mp4"></video><figcaption>POSIM에서 한 번 주행하면서 Gazebo 외부 카메라, ROV 전방 카메라, 소나 영상을 동시에 녹화했습니다. 외부 화면에서는 수조 벽이나 터널 벽이 테더의 일부를 가립니다. 지름 7.6 mm인 테더가 잘 보이도록 화면에서는 14 mm로 표시합니다.</figcaption></figure>

두 데모 모두 ROS 2와 `gz-sim10`, POSIM Underwater를 포함한 POSIM 전체 환경과 앞에서 빌드한 Rust 테더 패키지가 필요합니다. 네이티브 플러그인의 확장자는 macOS에서 `.dylib`, Linux에서 `.so`입니다. 터널 데모를 실행하려면 `PATH`에서 `ardusub`를 찾을 수 있게 설정하고 Python 패키지 `numpy`, `Pillow`, `pymavlink`를 설치하세요. 로컬 포트 9232도 비워 두세요.

{{CODE:tether:1}}

복귀 중 터널을 빠져나온 뒤 첫 경고를 받으면 제어기는 테더가 비틀린 방향과 반대로 목표 방위각을 조정합니다. 정점 유지 중에도 이 보정값을 적용합니다. 비교하려면 `mission.py` 실행 명령에 `--no-twist-avoidance`를 추가하세요. 경고와 자동 정지는 그대로 작동합니다.

미션을 시작하면 로컬에서 Gazebo 서버가 화면 없이 실행됩니다. 실시간으로 보려면 두 번째 터미널에서 같은 작업 공간의 환경 설정을 불러오세요. 첫 번째 터미널에 출력된 값을 `GZ_PARTITION`에 설정하고 `GZ_IP`를 `127.0.0.1`로 지정한 뒤 `gz sim -g`를 실행합니다. 실행 폴더의 `nav.csv`에는 항법 추정값이, `cable.csv`에는 테더 상태가 기록됩니다. 테더 안전 한계를 넘으면 미션이 중단됩니다.

## MOSAiC 해빙 아래 탐사

해빙의 아랫면은 2020년 5월 5일 [MOSAiC 해빙 관측 자료](https://doi.org/10.1594/PANGAEA.971872)(Anhaus 외, 2024, CC BY 4.0)에서 99 × 99개 격자점을 골라 만들었습니다. 수면에서 얼음 아랫면까지의 깊이와 관측점 간격은 원자료 그대로입니다. 관측점 간격은 약 0.5 m이며 위치에 따라 조금씩 다릅니다. 얼음의 색과 질감은 시각화를 위해 설정했습니다. 데모와 영상 모두 기체와 소나 하우징에 같은 물리 기반 재질을 씁니다.

<figure><video controls preload="none" playsinline aria-label="BlueROV2 Heavy의 해빙 아랫면 탐사" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>BlueROV2 Heavy가 수심 5.45 m에서 해빙 능선 아래를 지난 뒤 4초간 멈췄다가 1.4 m 후진합니다. 기수 방향을 유지한 채 다시 전진하면서 수심 3.85 m까지 올라갑니다. 멀티빔 소나는 해빙을 향합니다.</figcaption></figure>

{{CODE:tether:2}}

`ice` 월드에서 테더 사출구는 해빙 밑면에서 30 cm 아래인 수심 1.87 m에 있습니다. 외경 3 mm, 질량 8.2 g/m인 피복 광섬유를 가정했습니다. 밀도가 1,025 kg/m³인 해수에서 부력을 뺀 무게는 약 0.0094 N/m입니다. 기체가 멀어질수록 줄이 아래로 처집니다. 릴 쪽 장력이 0.35 N에 이르면 줄이 풀리기 시작하며, 사출 중에는 0.28 N의 마찰 저항이 작용합니다. 후진할 때는 줄을 자동으로 감지 않아 느슨해진 부분이 천천히 가라앉습니다. 화면에서는 줄이 잘 보이도록 지름을 16 mm로 표시합니다. 사출 길이와 장력은 `/ice/tether`에서 확인하세요.

## 윈치 데모 실행

[예제 월드](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf)에서는 무게추를 단 BlueROV2가 자중으로 가라앉으며 줄을 당깁니다. 윈치 동작을 따로 살펴볼 수 있도록 기체를 하나의 강체로 구성했습니다. 터널과 자동조종장치, 소나는 포함하지 않습니다.

Gazebo를 실행합니다. 기체가 내려갈 때 꼬리 끝의 주황색 연결부에서 수면까지 이어진 줄이 길어지는지 확인합니다.

{{CODE:tether:3}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="하강하는 BlueROV2의 꼬리 끝과 수면 가이드를 잇는 노란 테더"></figure>

기체가 바닥에 닿을 때까지 기다립니다. 두 번째 터미널에서 상태를 한 번 읽고 회수를 시작합니다. 기체가 올라오는 동안 상태를 다시 확인합니다.

{{CODE:tether:4}}

`mode`가 `min`이 될 때까지 기다립니다. 회수를 해제하면 기체가 다시 가라앉습니다.

{{CODE:tether:5}}

## SDF 템플릿

기체의 `<model>` 안에 다음 플러그인을 넣습니다. `anchor`는 월드 좌표계에서, `attachment`와 `hull_center`는 `link_name`으로 지정한 링크의 좌표계에서 정합니다. 위치 단위는 모두 m입니다. 두 끝점은 서로 떨어져 있어야 하며 `initial_length`는 그 거리를 잇기에 충분해야 합니다. 300 m는 사출할 수 있는 최대 길이입니다. 연결점은 선체 충돌 상자 바깥에 두고 상자 표면에서 테더 반지름보다 멀리 떨어뜨리세요.

bluerov2 playground처럼 `<spacing>0.05</spacing>`으로 절점 사이의 목표 간격을 m 단위로 설정합니다. 간격을 절반으로 줄이면 같은 길이에서 요소 수가 약 두 배가 됩니다. 사출하거나 회수하면 절점 수가 자동으로 바뀝니다. `cable.csv`의 `nodes`에서 실제 절점 수를, `solver_us`에서 한 단계의 계산 시간(μs)을 확인하세요. 해빙 데모는 `<spacing>0.06</spacing>`을 사용합니다.

테더 밝기만 조절하려면 bluerov2 playground처럼 `<visual_brightness>1.55</visual_brightness>`를 지정하세요. 해빙 데모와 윈치 데모에서는 `1.25`를 사용합니다. 기본값은 1이고 범위는 0부터 2까지입니다. 0으로 설정하면 화면에서만 줄이 사라지고 동역학 계산은 계속됩니다. 줄에는 수중 조명이 그대로 적용됩니다. `visual_diameter`는 화면에 그릴 굵기(m)를 정합니다. 두 설정 모두 항력, 부력, 소나에 영향을 주지 않습니다.

{{CODE:tether:6}}

예제는 물에 가라앉는 줄을 가정합니다. 실제로 쓸 테더에 맞춰 물성값을 교정하세요. 물리 계산에는 `diameter`를 사용합니다. `visual_diameter`를 양수로 설정하면 Gazebo의 `MarkerManager`가 테더를 그립니다. 직접 만든 월드에도 이 GUI 플러그인을 넣으세요.

## 테더가 기체에 가하는 힘과 토크

- **무게와 부력** — 단위 길이당 아래로 작용하는 힘은 `(mass_per_m − density × displaced_area) × 9.81` N/m입니다. 값이 음수이면 줄이 뜹니다. 줄 1 m의 건조 질량과 물에 잠겼을 때 밀어낸 물의 부피를 따로 측정하세요. 유체 부가 질량은 단위 길이당 `added_mass × density × displaced_area` kg/m입니다.
- **해류** — Rust 해석기는 움직이는 줄을 기준으로 물의 상대 속도를 줄에 수직인 성분과 나란한 성분으로 나눕니다. 각 성분의 속력 제곱에 비례하는 항력에 `cd_normal`과 `cd_tangent`를 각각 적용합니다. 월드 좌표계의 유속(m/s)을 `current`에 지정합니다. 실행 중에는 `/ocean_current`에 `gz.msgs.Vector3d`를 발행해 유속을 바꿀 수 있습니다.
- **신장과 굽힘** — 가이드 쪽에서 줄 요소를 추가하거나 제거합니다. 축 강성 `ea`(N)을 반영한 삼중대각 연립방정식으로 길이 변화를 풀고 굽힘 강성 `ei`(N·m²)도 고려합니다. `spacing`(m)을 줄이면 급한 굽힘을 더 세밀하게 표현할 수 있지만 계산량이 늘어납니다. 긴 줄을 사용하기 전에 간격과 `substep`(초)을 줄여 최대 장력과 접촉 결과가 얼마나 달라지는지 확인하세요.
- **비틀림** — 줄을 따라 기준 좌표계를 옮기면서 끝단 연결부가 이 좌표계에 대해 얼마나 회전했는지 추적합니다. 마지막 요소의 축 방향으로 작용하는 복원 토크는 `−gj × twist / length`(N·m)입니다. 기체가 180° 선회해도 줄이 정확히 반 바퀴 비틀린다고 볼 수는 없습니다.

[Gazebo 어댑터](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc)는 물리 상태를 갱신하기 전에 연결부의 위치와 자세를 [Rust 해석기](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src)에 전달합니다. 해석기가 돌려준 힘과 토크를 `AddWorldWrench`로 기체 연결점에 적용합니다.

## 윈치와 접촉 상태 읽기

`status` 토픽의 메시지 형식은 `gz.msgs.Param`입니다. 모델 이름을 바꿨다면 명령의 `bluerov2`도 같은 이름으로 바꾸세요.

| 신호 | 의미 |
| --- | --- |
| `mode`, `length` | 장력이 `payout_on`(N)에 이르면 사출을 시작합니다. `payout_off` 아래로 떨어지면 드럼이 감속하다 멈춥니다. `max`는 줄이 전부 풀린 상태입니다. 길이 단위는 m입니다. |
| `anchor_N`, `peak_N` | 물리 계산 한 스텝 동안의 가이드 평균 장력과 전체 요소 중 최대 장력입니다. 장력이 클수록 회수가 느려지고 `retrieve_limit`에 이르면 멈춥니다. 장력이 낮아지면 회수를 재개해 `min_length`에서 끝냅니다. |
| `floor_drag_N`, `self_N`, `hull_N` | 각각 해저면 마찰력, 줄의 자기접촉력, 선체 접촉력입니다. `floor_z`에 해저면 높이를 지정하고 `hull_size`로 기체를 따라 움직이는 충돌 상자의 크기를 정합니다. |
| `twist`, `wrap` | 각각 방향을 구분하는 축 비틀림각과 장애물에 닿은 구간의 굽힘 정도입니다. 두 값 모두 라디안이며 이 값만으로 매듭이 생겼는지 판별할 수 없습니다. |
| `twist_ratio`, `twist_warning` | 비틀림 비율은 `abs(twist) / max_twist`입니다. 이 값이 경고 기준 이상이면 경고 신호가 `true`가 됩니다. Playground에서는 두 값을 `cable.csv`에 기록합니다. |

터널은 삼각형 메시 충돌 형상을 가진 `tunnel`이라는 정적 모델로 만들고 플러그인에 `<mesh_model>tunnel</mesh_model>`을 추가합니다. 정적 원기둥은 `<cylinder_model>post</cylinder_model>`처럼 지정합니다. 장애물마다 모델 이름을 명시해야 합니다. 화면에 보이는 형상만으로는 테더가 벽을 통과하는 것을 막을 수 없습니다.

기본 설정에서는 줄이 자기 자신과 접촉하면 시뮬레이션을 중지합니다. 템플릿에서는 `resolve_self_contact`를 켜서 여분의 줄이 접히고 서로 닿아 마찰을 받으며 미끄러질 수 있습니다. 접촉을 계산한 뒤에도 깊게 겹치면 중지될 수 있습니다. `event`에서 원인을 확인하세요. `max_tension`(N), `max_twist`(라디안 절댓값), `max_wrap`(라디안) 중 하나에 도달해도 Gazebo가 멈춥니다.

`max_twist`로 비틀림 정지 각도를 지정합니다. 기본값은 4π rad(두 바퀴)이고 Playground에서는 3.14 rad(약 반 바퀴)입니다. 플러그인 SDF에서 `<twist_warning_ratio>0.8</twist_warning_ratio>`로 경고 기준을 설정합니다. 기본값은 0.8이며 0보다 크고 1보다 작은 값만 허용합니다. 릴은 비틀림을 자동으로 풀지 않습니다.
