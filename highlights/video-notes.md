# Pinball-NN 収録メモ

学習の目的は1プレイで1,000万点を超えること。初めて達成した試合と、全100世代を通じた最高記録は別の試合です。時刻は各動画の先頭を 00:00 としたとき、表示点数が目標に到達した最初のフレームです。

| 得点 | 初突破 CEM 16 | 最高記録 CEM 8 |
|---|---:|---:|
| 300万 | 05:29.367 | 05:13.200 |
| 500万 | 08:11.667 | 06:32.733 |
| 750万 | 09:20.017 | 07:31.117 |
| 1,000万 | 13:07.250 | 09:06.300 |
| 1,500万 | — | 13:08.317 |
| 1,750万 | — | 13:36.200 |
| ゲームオーバー | 13:15.017 | 15:46.225 |
| 最終得点 | 10,648,000 | 17,993,500 |

- 初突破は第1世代の個体40、seed 1002。13分07秒のミッション達成で10,598,000点に到達します。引き継ぎ済みの重みを使った追加学習です。
- 最高記録は第64世代の個体38、seed 1129。最終得点にはゲームオーバー時の25,000点を含みます。
- 右欄の L と R はNNの出力です。点灯は押下、消灯は解放を表します。プレイ映像は等速60fps、無音で、末尾に最終画面を3秒間静止表示します。
- ローカルの runs/movies に MP4 と同名のタイムラインCSVがあります。frame は0始まり、tick は120Hzの物理更新回数です。静止表示はプレイ時間とCSVに含めません。
- 学習グラフには [progress.svg](progress.svg)、編集時の数値には [generations.csv](generations.csv) を使用できます。横軸は追加学習の世代数です。1世代当たりの試合数は方式ごとに128です。

## 再書き出し

```powershell
python export_video.py highlights/first-10m.json
python export_video.py highlights/best.json
```

共通シードで成長過程を並べる場合は、同じ番号のJSONを選びます。下記は CEM 32 の例です。第50・100世代の比較には、その世代までに最高点を出した個体を使っています。

```powershell
python export_video.py runs/comparison/reference/50001.json
python export_video.py runs/comparison/cem32-0001/50001.json
python export_video.py runs/comparison/cem32-0050/50001.json
python export_video.py runs/comparison/cem32-0100/50001.json
```
