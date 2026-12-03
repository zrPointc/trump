# トランプゲーム コレクション (Pygame / WebAssembly)

Pygame（`pygame-ce`）と `pygbag` で制作したトランプゲーム集です。ブラウザ上でインストール不要のまま遊べます。

- **ブラウザで遊ぶ**: https://zrpointc.github.io/trump/

## 収録ゲーム
- **大富豪**（4人対戦 / CPU 3人）
  - 革命・8切り・階段・スート縛り・スペ3返し・都落ち・反則上がり・カード交換（ルールはタイトル画面で ON/OFF 可能）
- **ソリティア**（クロンダイク / 1人用）
  - ドラッグ＆ドロップ・クリック移動・ダブルクリック／右クリック自動移動・1枚/3枚引き切替・無制限 Undo・ヒント・自動完成
- **ブラックジャック**（21 / ディーラー対戦）
  - 6デッキシュー・チップ賭け・ヒット・スタンド・ダブルダウン・スプリット・3:2 ブラックジャック配当

各ゲーム画面の上部にある **「? ルール」** ボタン（または `F1` キー）から、いつでもそのゲームのルールと操作方法を確認できます。

## ローカル実行方法

```powershell
# 依存パッケージのインストール
uv venv
uv pip install pygame-ce pygbag

# デスクトップ版を起動
.venv\Scripts\python.exe main.py

# ローカルでブラウザ版を確認 (http://localhost:8000)
.venv\Scripts\python.exe -m pygbag --width 1280 --height 800 .

# 自動テストを実行
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## ライセンス・クレジット

### フォント
本プロジェクトでは、WebAssembly 環境での日本語表示のために **M PLUS 1p** を同梱しています。

- **M PLUS 1p** (`assets/fonts/MPLUS1p-Regular.ttf`)
  - Copyright 2016 The M+ Project Authors.
  - Licensed under the **SIL Open Font License, Version 1.1** — 全文は [assets/fonts/OFL.txt](assets/fonts/OFL.txt) を参照してください。
