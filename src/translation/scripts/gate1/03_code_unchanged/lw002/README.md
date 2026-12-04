# UFMT-LW-002 第1段階 検証パッケージ

内容: lw002_stage1_check.py（標準ライブラリのみ。Phase B のコードは import しない）、lw002_stage1_results.json（期待結果）、SHA256SUMS.txt。

## 実行手順（初心者向け）
1. ZIP を展開する。
2. 展開したフォルダでターミナル（Windows は PowerShell）を開く。
3. `python3 lw002_stage1_check.py out.json` を実行（Windows は `python`）。約2秒。
4. 画面に `"n_failures": 0` と出れば成功。
5. `out.json` が同梱の `lw002_stage1_results.json` と同じ内容であることを確認する
   （Mac/Linux: `diff out.json lw002_stage1_results.json` で何も表示されなければ一致）。

## 注意
- すべて有限モデルの全数検査です。一般定理の証明は文書側（手証明）にあります。
- 再実行はすべて同一環境でのもので、独立再実行ではありません。
- Lewin 原典は未確認です。
