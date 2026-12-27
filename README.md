# Desklink

Windows 11 のデスクトップをブラウザーで表示し、キーボードとマウスで操作する個人用のリモートデスクトップです。GitHub Pages が接続画面を配信します。画面と操作データは、接続する端末から Tailscale の HTTPS 経由で Windows PC に送受信されます。

## GitHub Pages を公開する

1. この変更を `main` に反映します。
2. GitHub リポジトリの **Settings → Pages → Build and deployment** で、Source に **GitHub Actions** を選びます。
3. **Actions → Publish Desklink** で公開結果を確認します。初回に必要なら **Run workflow** を選びます。公開先は通常 `https://deernn03.github.io/remotedesktop/` です。

## Windows 11 でセットアップする

1. Windows PC に [Python 3.12](https://www.python.org/downloads/windows/) をインストールし、インストーラーの Python Launcher（`py`）を有効にします。
2. Windows PC と接続元端末に [Tailscale](https://tailscale.com/download) をインストールし、同じプライベートな tailnet にサインインします。tailnet で MagicDNS と HTTPS 証明書を有効にし、アクセスルールで使用を許す端末を管理してください。
3. 公開ページから Windows 用 ZIP をダウンロードして展開します。リポジトリから実行する場合は `windows` フォルダーを使えます。
4. Windows の通常のログイン済みデスクトップで PowerShell を開き、展開先で次を実行します。ZIP による実行制限がある場合、内容を確認して Windows のファイルプロパティから信頼済みのスクリプトを許可してください。

   ```powershell
   .\Setup.ps1
   ```

5. 初回のみ、別の PowerShell で下のコマンドを実行します。Tailscale が有効化の案内を出した場合はその案内に従い、同じコマンドを再実行します。Tailscale の **Serve** は tailnet 内で公開します。

   ```powershell
   tailscale serve --bg --set-path=/desktop http://127.0.0.1:8765
   ```

6. セットアップ画面で半角数字6桁の PIN を設定します。空欄で Enter を押すとランダムな PIN が表示されます。次回以降は `.\Start.ps1` で起動し、その都度 PIN を選びます。

GitHub Pages のドメインが異なる場合は、Windows で `.\Setup.ps1 -PagesOrigin https://your-pages-host.example` を実行します。次回の `Start.ps1` にも同じ引数を渡します。

## ブラウザーから操作する

公開ページで Windows 側に表示された `https://…ts.net` と6桁の PIN を入力し、**接続する** を選びます。ブラウザーがローカルネットワークへのアクセス許可を表示した場合は、対象ページを確認して許可します。画面を選択するとキーボード入力が有効になります。Windows 側で Ctrl+C を押すと共有を停止します。

Windows にログインしている間、1台の端末から1画面を操作できます。ロック画面、UAC のセキュアデスクトップ、無人の自動起動、音声やファイル転送は対象外です。キー入力は主に英数字と一般的な操作キーを想定しています。Windows 側のローカル操作でポインターを画面端のフェイルセーフ位置へ移動すると、遠隔操作が終了する場合があります。

PIN は起動中のメモリーに保存され、誤入力はホスト全体で過去60秒間に5回までに制限されます。Tailscale のアクセスルール、GitHub Pages の HTTPS オリジン照合、PIN 照合を組み合わせています。
