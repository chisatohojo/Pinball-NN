# Phase 2.5　動画編集用素材

プロジェクト直下の `37_phase25_preview.cmd` でプレビューを開けます。編集担当には `out25/Pinball-NN_Editor` をフォルダごと渡してください。コピー先では `index.html` を開くと映像を切り替えて見どころへ移動できます。ネット接続やPythonは必要ありません。

[引き渡し資料](guide.txt) ・ [完成動画の検査記録](quality.txt) ・ [ライセンス案内](credits.txt) ・ [素材一覧](results/catalog.csv) ・ [見どころ](results/markers.csv)

| フォルダ | 内容 |
|---|---|
| 01_video | 14本。学習段階4本、F0・F1・F2と3面比較、歴代記録3本、1億点到達、最高記録全編、終了前後 |
| 02_stills | フルHDのプレイ画面・得点画面19枚 |
| 03_graphs | 得点分布、Phase 1とF2の学習推移。各フルHD・4K、元のCSV |
| 04_shorts | 初の1,000万点、500万点加算、ミッション達成、1億点突破、終了場面の短尺5本 |
| 05_info | 素材一覧・見どころ時刻、実験条件、検査結果 |
| 06_license | Open Cadet のCC0資料、エンジンのMITライセンス、出典表記例 |

動画は短尺も含め1920×1080、60 fps、H.264、効果音のみ。Phase 2.4の最高記録ノーカット版と初突破クリップは再圧縮せずに格納しました。全編で最終得点が確定するのは最終フレームです。編集時には14番の終了後4秒を含むカットも使えます。

## 作成と検査

- `36_phase25_prepare.cmd` で完成動画の検査、既存リプレイからの書き出し、資料作成、検査を実行します。準備済みの同じ動画は再利用します。新規学習やseed探索は行いません。
- `38_phase25_monitor.cmd` は日本語進捗モニターです。閉じても書き出しは継続します。
- `39_phase25_verify.cmd` はハッシュ、プレビューの参照先、ファイル形式、フレーム数、解像度を検査します。

作成環境は既存のWindows作業ディレクトリです。ローカルに保存済みの `runs/baseline`、`runs/comparison`、`out2/experiment`、`out21/fast`、`out23/aligned.pack`、`out24/media`、`out24/render/928940/part0`、既存のネイティブビルド、FFmpeg、PyAV、NumPy、Node.js と phase2 の canvas を使います。Gitには素材の作成・検査コード、資料、軽量の一覧と検査結果を収録します。ローカルの大容量素材一式はGit管理外です。
