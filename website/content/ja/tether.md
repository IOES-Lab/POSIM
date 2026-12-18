# BlueROV2 のテザーとウインチ

水面のガイドにかかる張力が設定値に達すると、ウインチのブレーキが外れてテザーが繰り出されます。ROV が引き返しても、巻き取りを指示するまで余ったテザーは水中に残ります。

<figure><video controls preload="none" playsinline aria-label="BlueROV2 によるトンネルの往復" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/ja/tunnel.mp4"></video><figcaption>ArduSub SITL とマルチビームソナーを使った航行の Gazebo リプレイです。機体後端がトンネルを抜けてから 180° 旋回し、再び前進して同じトンネルを通ります。巻き取りを止めた状態で、黄色いテザーが横流れを受けて折り返す様子に注目してください。</figcaption></figure>

## ウインチのデモを実行する

[サンプルワールド](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf)では、バラストを載せた BlueROV2 が自重で沈みながらテザーを引き出します。ウインチの動作を確認するための単一剛体モデルです。トンネル、オートパイロット、ソナーは使いません。

[端末を 2 つ](terminals.md)用意します。Cargo と Rust が使える POSIM ワークスペースでビルドし、各端末でワークスペースの環境設定を読み込みます。

{{CODE:tether:0}}

Gazebo を起動します。機体が沈むにつれて、後端のオレンジ色の取付部から水面に向かってテザーが伸びていきます。

{{CODE:tether:1}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="下降中の BlueROV2 の後端と水面のガイドを結ぶ黄色のテザー"></figure>

機体が着底するまで待ちます。別の端末で状態を読み取り、巻き取りを開始します。機体が上昇している間に、もう一度状態を確認します。

{{CODE:tether:2}}

`mode` が `min` になるまで待ちます。巻き取りを解除すると機体が再び沈みます。

{{CODE:tether:3}}

## SDF テンプレート

機体の `<model>` 内にこのプラグインを配置します。`anchor` はワールド座標系で、`attachment` と `hull_center` は `link_name` で指定したリンクの座標系で設定します。位置の単位はすべて m です。両端は別々の位置に置き、`initial_length` は両端を結べる長さにします。300 m は繰り出せる長さの上限です。取付点を船体の衝突判定用の箱の外側に置き、箱の表面からテザーの半径を超える距離を確保します。

{{CODE:tether:4}}

この設定ではテザーが水中で沈みます。使用するテザーに合わせて物性値を校正してください。物理計算には `diameter` を使います。`visual_diameter` を正の値にすると、Gazebo の `MarkerManager` がテザーを描画します。独自のワールドにもこの GUI プラグインを組み込んでください。

## テザーから機体に伝わる力とトルク

- **重力と浮力** — 1 m あたりの下向きの荷重は `(mass_per_m − density × displaced_area) × 9.81` N/m です。負の値ならテザーは浮きます。単位長さあたりの乾燥質量と排水体積は個別に測定します。付加質量は単位長さあたり `added_mass × density × displaced_area` kg/m です。
- **海流** — Rust ソルバーは動くテザーに対する水の相対速度を法線成分と接線成分に分けます。各成分の速さの二乗に比例する抗力を、それぞれ `cd_normal` と `cd_tangent` で計算します。ワールド座標系での流速（m/s）を `current` に指定します。実行中は `/ocean_current` に `gz.msgs.Vector3d` を送信して変更できます。
- **伸びと曲げ** — ガイド側で要素を追加または削除します。軸剛性 `ea`（N）を使って軸方向の拘束を三重対角行列の連立方程式として解き、曲げ剛性 `ei`（N·m²）も考慮します。`spacing`（m）を小さくすると急な曲がりを細かく表現できますが、計算量は増えます。長いテザーを使う前に、要素間隔と `substep`（秒）を小さくして最大張力と接触の変化を確認してください。
- **ねじれ** — 基準座標系をテザーに沿って移動させ、取付部の相対回転を追跡します。末端要素の軸に沿った復元トルクは `−gj × twist / length`（N·m）です。機体が 180° 旋回しても、テザーが半回転ねじれるとは限りません。

[Gazebo アダプター](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc)は物理計算の更新前に取付部の位置と姿勢を [Rust ソルバー](https://github.com/IOES-Lab/POSIM/tree/main/gazebo/posim_gz_tether/src)に渡し、返された力とトルクを `AddWorldWrench` で取付点に加えます。

## ウインチと接触の状態を読み取る

`status` トピックの型は `gz.msgs.Param` です。モデル名を変えた場合は、コマンドの `bluerov2` も置き換えてください。

| 信号 | 意味 |
| --- | --- |
| `mode`、`length` | 張力が `payout_on`（N）に達すると繰り出しが始まります。`payout_off` を下回るとドラムが減速して止まります。`max` は全長を繰り出した状態です。長さの単位は m です。 |
| `anchor_N`、`peak_N` | 物理計算の 1 ステップにおけるガイドの平均荷重と、全要素の最大張力です。負荷が高まると巻き取りが遅くなり、`retrieve_limit` で停止します。負荷が下がると再開し、`min_length` で終了します。 |
| `floor_drag_N`、`self_N`、`hull_N` | 海底との摩擦力、テザー同士の接触力、船体との接触力です。海底の高さは `floor_z`、機体とともに動く衝突判定用の箱の寸法は `hull_size` で設定します。 |
| `twist`、`wrap` | 符号付きの軸回りのねじれ角と、障害物に接触した区間での曲がり具合です。どちらもラジアンで表し、この値だけでは結び目の有無は判定できません。 |

トンネルには、三角形メッシュの衝突形状を持つ静的モデル `tunnel` を用意し、プラグイン内に `<mesh_model>tunnel</mesh_model>` を追加します。静的な円柱には `<cylinder_model>post</cylinder_model>` を使います。障害物ごとにモデル名を明示してください。表示用の形状だけではテザーが通り抜けます。

既定では自己接触を検出するとシミュレーションが停止します。このテンプレートでは `resolve_self_contact` を有効にし、たるんだテザーが折れ曲がり、互いに接触して摩擦を受けながら滑る動きを計算します。深い重なりが残ると停止することがあります。原因は `event` で確認できます。`max_tension`（N）、`max_twist`（ラジアンの絶対値）、`max_wrap`（ラジアン）のいずれかに達しても Gazebo は停止します。
