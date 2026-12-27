# Desklink

Windows 11 のデスクトップをブラウザーで表示し、キーボードとマウスで操作する個人用のリモートデスクトップです。GitHub Pages が接続画面を配信します。画面と操作データは Tailscale Funnel を経由します。接続元の端末にはブラウザーだけが必要です。

## GitHub Pages を公開する

1. この変更を `main` に反映します。
2. GitHub リポジトリの **Settings → Pages → Build and deployment** で、Source に **GitHub Actions** を選びます。
3. **Actions → Publish Desklink** で公開結果を確認します。初回に必要なら **Run workflow** を選びます。公開先は通常 `https://deernn03.github.io/remotedesktop/` です。

## Windows 11 でセットアップする

1. Windows PC に [Python 3.12](https://www.python.org/downloads/windows/) をインストールし、インストーラーの Python Launcher（`py`）を有効にします。
2. Windows PC に [Tailscale](https://tailscale.com/download) をインストールしてサインインします。Tailscale の管理画面で MagicDNS と HTTPS 証明書を有効にし、この PC で Funnel を使えるようにします。
3. 公開ページから Windows 用 ZIP をダウンロードして展開します。リポジトリから実行する場合は `windows` フォルダーを使えます。
4. Windows の通常のログイン済みデスクトップで PowerShell を開き、展開先で次を実行します。ZIP による実行制限がある場合、内容を確認して Windows のファイルプロパティから信頼済みのスクリプトを許可してください。

   ```powershell
   .\Setup.ps1
   ```

5. 初回のみ、別の PowerShell に `Setup.ps1` が表示した Funnel コマンドをコピーして実行します。HTTPS ポート 8443 は Desklink 用に空けてください。Tailscale が有効化の案内を出した場合はその案内に従い、同じコマンドを再実行します。

   ```powershell
   tailscale funnel --bg --https=8443 http://127.0.0.1:8765
   ```

6. セットアップ画面で半角数字6桁の PIN を設定します。空欄で Enter を押すとランダムな PIN が表示されます。次回以降は `.\Start.ps1` で起動し、その都度 PIN を選びます。起動するたびに新しい専用リンクが表示されます。

公開先が既定の URL と異なる場合は、Windows で `.\Setup.ps1 -PagesUrl https://example.com/desklink/` のように実際の公開ページの URL を指定します。次回の `Start.ps1` にも同じ引数を渡します。

## ブラウザーから操作する

Windows 側に表示された専用リンクを接続元のブラウザーで開き、6桁の PIN を入力します。画面を選択するとキーボード入力が有効になります。ページを再読み込みした場合は、元の専用リンクをもう一度開いてください。Windows 側で Ctrl+C を押すと共有が停止し、リンクは失効します。Funnel の公開経路自体も停止する場合は Windows で `tailscale funnel --https=8443 off` を実行します。

Windows にログインしている間、1台の端末から1画面を操作できます。ロック画面、UAC のセキュアデスクトップ、無人の自動起動、音声やファイル転送は対象外です。キー入力は主に英数字と一般的な操作キーを想定しています。Windows 側のローカル操作でポインターを画面端のフェイルセーフ位置へ移動すると、遠隔操作が終了する場合があります。

Funnel の接続口はインターネットから到達できます。デスクトップの認証には起動ごとに生成する専用リンクと PIN の両方が必要です。専用リンクはパスワードと同様に扱い、自分が利用する端末だけに渡してください。有効なリンクで PIN を誤入力すると、ホスト全体で過去60秒間に5回までに制限されます。
