# BlueROV2 のテザーとウインチ

水面のガイドにかかる張力が設定値に達すると、ウインチのブレーキが外れてテザーが繰り出されます。ROV が引き返しても、巻き取りを指示するまで余ったテザーは水中に残ります。

[端末を 2 つ](terminals.md)用意します。Cargo と Rust が使える POSIM ワークスペースでビルドし、各端末でワークスペースの環境設定を読み込みます。

{{CODE:tether:0}}

## bluerov2 playground

BlueROV2 は水面から潜って着底した後、水深 2.32 m まで浮上します。その深さで 4 秒間待機し、再び潜ってトンネルの入口に機体を合わせます。機体の後端がトンネルを完全に抜けてから 180° 旋回し、前進して同じトンネルを通って戻ります。ウインチはテザーを巻き取らないため、たるんだ部分が 0.17 m/s の横流れを受けて折り返します。

`control.py` の `stage` には、各段階の目標位置 (x, y, z) を Gazebo のワールド座標系に合わせてメートル単位で指定します。外部の制御器は機体座標系の速度を積分して位置を推定し、前方監視ソナーの測距値とテザーの状態を確認して次の段階に進みます。経由点はアップロードせず、ArduSub SITL に MAVLink の `MANUAL_CONTROL` コマンドを送ります。ArduSub がスラスターを駆動し、カメラが通過の様子を記録します。

3 つのデモはすべて実時間の 1 倍速を目標とします。Playground の前方ソナーは水平視野角を 130° に保ち、垂直視野角を 2° に絞っています。下端のビームが底面をかすめないようにソナーを 5° 上に向けています。

<figure><video controls preload="none" playsinline aria-label="BlueROV2 が同じトンネルを往復する様子" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/ja/tunnel.mp4"></video><figcaption>POSIM の同じ航行シミュレーションで、Gazebo の外部カメラ、ROV の機体カメラ、ソナーの映像を同時に記録しました。外部カメラには、水槽やトンネルの壁に隠れた部分のテザーは映りません。直径 7.6 mm のテザーを見やすいように 14 mm で表示します。</figcaption></figure>

どちらのデモにも、ROS 2、`gz-sim10`、POSIM Underwater を含む POSIM 一式と、上でビルドした Rust 製テザーパッケージが必要です。ネイティブプラグインの拡張子は macOS では `.dylib`、Linux では `.so` です。トンネルのデモでは `ardusub` に `PATH` を通し、Python パッケージの `numpy`、`Pillow`、`pymavlink` をインストールしてください。ローカルポート 9232 も空けておきます。

{{CODE:tether:1}}

復路でトンネルを抜けた後、最初の警告を検出すると、制御器はねじれと逆の向きに目標方位を補正します。定点保持中もその補正量を維持します。比較するには `mission.py` の実行時に `--no-twist-avoidance` を指定します。警告と自動停止は引き続き有効です。

ミッションを開始すると、ローカルの Gazebo サーバーが GUI なしで起動します。映像を見るには、別の端末で同じワークスペースの環境設定を読み込みます。最初の端末に表示された値を `GZ_PARTITION` に設定し、`GZ_IP` を `127.0.0.1` にして `gz sim -g` を実行します。実行ディレクトリの `nav.csv` に航法の推定値、`cable.csv` にテザーの状態が記録されます。テザーの安全限界を超えるとミッションは停止します。

## MOSAiC の海氷下を調査する

海氷の下面には、2020 年 5 月 5 日の [MOSAiC の海氷観測データ](https://doi.org/10.1594/PANGAEA.971872)（Anhaus ほか、2024 年、CC BY 4.0）から 99 × 99 点を切り出して使っています。水面から氷の下面までの深さと観測点の間隔は原データのままです。観測点の間隔は約 0.5 m で、場所によって少しずつ異なります。氷の色や質感は表示用に設定しています。デモと動画では、機体とソナーの筐体に同じ物理ベースのマテリアルを使っています。

<figure><video controls preload="none" playsinline aria-label="BlueROV2 Heavy による海氷下面の調査" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>BlueROV2 Heavy は水深 5.45 m で氷の隆起部の下を通過し、4 秒間停止してから 1.4 m 後退します。機首の向きを変えずに再び前進しながら、水深 3.85 m まで浮上します。マルチビームソナーは上向きです。</figcaption></figure>

{{CODE:tether:2}}

`ice` ワールドのテザーの繰り出し口は海氷の下面から 30 cm 下、水深 1.87 m にあります。外径 3 mm、質量 8.2 g/m の被覆付き光ファイバーを想定しています。密度 1,025 kg/m³ の海水中では浮力を差し引くと約 0.0094 N/m の力が下向きに働き、機体が離れるにつれてたわみが大きくなります。リール側の張力が 0.35 N に達すると繰り出しが始まり、動摩擦による抵抗は 0.28 N です。後退時に自動で巻き取らないため、緩んだ部分がゆっくり沈みます。画面上の直径は 16 mm です。`/ice/tether` で繰り出し長と張力を確認できます。

## ウインチのデモを実行する

[サンプルワールド](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf)では、バラストを載せた BlueROV2 が自重で沈みながらテザーを引き出します。ウインチの動作を確認するための単一剛体モデルです。トンネル、オートパイロット、ソナーは使いません。

Gazebo を起動します。機体が沈むにつれて、後端のオレンジ色の取付部から水面に向かってテザーが伸びていきます。

{{CODE:tether:3}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="下降中の BlueROV2 の後端と水面のガイドを結ぶ黄色のテザー"></figure>

機体が着底するまで待ちます。別の端末で状態を読み取り、巻き取りを開始します。機体が上昇している間に、もう一度状態を確認します。

{{CODE:tether:4}}

`mode` が `min` になるまで待ちます。巻き取りを解除すると機体が再び沈みます。

{{CODE:tether:5}}

## SDF テンプレート

機体の `<model>` 内にこのプラグインを配置します。`anchor` はワールド座標系で、`attachment` と `hull_center` は `link_name` で指定したリンクの座標系で設定します。位置の単位はすべて m です。両端は別々の位置に置き、`initial_length` は両端を結べる長さにします。300 m は繰り出せる長さの上限です。取付点を船体の衝突判定用の箱の外側に置き、箱の表面からテザーの半径を超える距離を確保します。

bluerov2 playground では `<spacing>0.05</spacing>` で節点間隔の目標値をメートル単位で指定します。同じ長さで間隔を半分にすると、要素数は約 2 倍になります。節点数は繰り出しや巻き取りに応じて変わります。`cable.csv` の `nodes` は実際の節点数、`solver_us` は 1 ステップの計算時間（μs）です。 海氷のデモでは `<spacing>0.06</spacing>` を使います。

テザーの明るさだけを調整するには、bluerov2 playground と同じく `<visual_brightness>1.55</visual_brightness>` を指定します。海氷下の調査とウインチのデモでは `1.25` を使います。既定値は 1、範囲は 0～2 です。0 にすると線だけが非表示になり、動力学の計算は続きます。テザーにはシーンの照明が反映されます。`visual_diameter` は描画する太さ（m）です。どちらも抗力、浮力、ソナーには影響しません。

{{CODE:tether:6}}

この設定ではテザーが水中で沈みます。使用するテザーに合わせて物性値を校正してください。物理計算には `diameter` を使います。`visual_diameter` を正の値にすると、Gazebo の `MarkerManager` がテザーを描画します。独自のワールドにもこの GUI プラグインを組み込んでください。

## テザーから機体に伝わる力とトルク

- **重力と浮力** — 1 m あたりの下向きの荷重は `(mass_per_m − density × displaced_area) × 9.81` N/m です。負の値ならテザーは浮きます。単位長さあたりの乾燥質量と排水体積は個別に測定します。付加質量は単位長さあたり `added_mass × density × displaced_area` kg/m です。
- **海流** — Rust ソルバーは動くテザーに対する水の相対速度を法線成分と接線成分に分けます。各成分の速さの二乗に比例する抗力を、それぞれ `cd_normal` と `cd_tangent` で計算します。ワールド座標系での流速（m/s）を `current` に指定します。実行中は `/ocean_current` に `gz.msgs.Vector3d` を送信して変更できます。
- **伸びと曲げ** — ガイド側で要素を追加または削除します。軸剛性 `ea`（N）を使って軸方向の拘束を三重対角行列の連立方程式として解き、曲げ剛性 `ei`（N·m²）も考慮します。`spacing`（m）を小さくすると急な曲がりを細かく表現できますが、計算量は増えます。長いテザーを使う前に、要素間隔と `substep`（秒）を小さくして最大張力と接触の変化を確認してください。
- **ねじれ** — 基準座標系をテザーに沿って移動させ、取付部の相対回転を追跡します。末端要素の軸に沿った復元トルクは `−gj × twist / length`（N·m）です。機体が 180° 旋回しても、テザーが半回転ねじれるとは限りません。

[Gazebo アダプター](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc)は物理計算の更新前に取付部の位置と姿勢を [Rust ソルバー](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src)に渡し、返された力とトルクを `AddWorldWrench` で取付点に加えます。

## ウインチと接触の状態を読み取る

`status` トピックの型は `gz.msgs.Param` です。モデル名を変えた場合は、コマンドの `bluerov2` も置き換えてください。

| 信号 | 意味 |
| --- | --- |
| `mode`、`length` | 張力が `payout_on`（N）に達すると繰り出しが始まります。`payout_off` を下回るとドラムが減速して止まります。`max` は全長を繰り出した状態です。長さの単位は m です。 |
| `anchor_N`、`peak_N` | 物理計算の 1 ステップにおけるガイドの平均荷重と、全要素の最大張力です。負荷が高まると巻き取りが遅くなり、`retrieve_limit` で停止します。負荷が下がると再開し、`min_length` で終了します。 |
| `floor_drag_N`、`self_N`、`hull_N` | 海底との摩擦力、テザー同士の接触力、船体との接触力です。海底の高さは `floor_z`、機体とともに動く衝突判定用の箱の寸法は `hull_size` で設定します。 |
| `twist`、`wrap` | 符号付きの軸回りのねじれ角と、障害物に接触した区間での曲がり具合です。どちらもラジアンで表し、この値だけでは結び目の有無は判定できません。 |
| `twist_ratio`、`twist_warning` | ねじれの比率は `abs(twist) / max_twist` です。比率がしきい値以上になると警告が `true` になります。Playground では両方の値を `cable.csv` に記録します。 |

トンネルには、三角形メッシュの衝突形状を持つ静的モデル `tunnel` を用意し、プラグイン内に `<mesh_model>tunnel</mesh_model>` を追加します。静的な円柱には `<cylinder_model>post</cylinder_model>` を使います。障害物ごとにモデル名を明示してください。表示用の形状だけではテザーが通り抜けます。

既定では自己接触を検出するとシミュレーションが停止します。このテンプレートでは `resolve_self_contact` を有効にし、たるんだテザーが折れ曲がり、互いに接触して摩擦を受けながら滑る動きを計算します。深い重なりが残ると停止することがあります。原因は `event` で確認できます。`max_tension`（N）、`max_twist`（ラジアンの絶対値）、`max_wrap`（ラジアン）のいずれかに達しても Gazebo は停止します。

`max_twist` でねじれによる停止角を指定します。既定値は 4π rad（2 回転）、Playground では 3.14 rad（約半回転）です。警告のしきい値はプラグインの SDF で `<twist_warning_ratio>0.8</twist_warning_ratio>`（既定値）のように設定します。0 より大きく 1 より小さい値を指定してください。リールはねじれを自動では解消しません。
