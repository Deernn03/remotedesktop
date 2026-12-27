# Desklink

別の端末のブラウザーから、自分の Windows 11 PC の画面を見て、マウスやキーボードで操作できます。

| どの端末？ | 何が必要？ |
| --- | --- |
| 操作される Windows 11 PC | Python、Tailscale、Desklink のセットアップ ZIP |
| 操作するスマホや別の PC | ブラウザーと6桁の PIN。最初の1回だけ、PC の接続先と登録コードも必要 |

## 1. GitHub に接続ページを出す（初回だけ）

GitHub Pages にこの更新版がすでに公開されていれば、手順 2 に進んでください。

1. Codex のクラウド環境のターミナルで、次のコマンドを上から1行ずつ実行します。この README の更新も含めて、変更を GitHub の `desklink-pages` ブランチに送ります。

   ```bash
   cd /workspace/remotedesktop
   git add README.md site/app.js site/index.html windows/host.py windows/Setup.ps1 windows/Start.ps1
   git commit -m "Connect from the Desklink page with a PIN"
   git push origin HEAD:desklink-pages
   ```

   すでにコミット済みで `nothing to commit` と出た場合は、最後の `git push` を実行します。

2. GitHub の **Deernn03/remotedesktop → Settings → Pages** を開きます。**Build and deployment** の **Source** で **GitHub Actions** を選びます。
3. 同じリポジトリで **Pull requests → New pull request** を開きます。**base** に `main`、**compare** に `desklink-pages` を選びます。**Create pull request** を押して変更を確認し、**Merge pull request → Confirm merge** を押します。
4. **Actions → Publish Desklink** を開きます。最新の実行に緑のチェックが付いたら公開完了です。実行が始まっていなければ **Run workflow** から `main` を選んで実行します。接続ページは通常、下の URL になります。

   <https://deernn03.github.io/remotedesktop/>

## 2. 操作される Windows 11 PC を準備する（初回だけ）

1. **Python 3.12** をインストールします。インストール画面で **Python Launcher（py）** を有効にします。[Python のダウンロード](https://www.python.org/downloads/windows/)
2. **Tailscale** をインストールしてサインインします。Tailscale の管理画面の **DNS** で **MagicDNS** と **HTTPS Certificates** を有効にします。[Tailscale のダウンロード](https://tailscale.com/download/windows) · [Tailscale の DNS 設定](https://login.tailscale.com/admin/dns)
3. 手順 1 の接続ページを Windows で開き、**Windows 用セットアップをダウンロード** を押します。ダウンロードした ZIP を右クリックし、**すべて展開** を選びます。
4. 展開後、エクスプローラーで `Setup.ps1` が見えるフォルダーを開きます。上のアドレスバーをクリックして `powershell` と入力し、Enter を押します。開いた PowerShell で次を実行します。

   ```powershell
   .\Setup.ps1
   ```

5. PowerShell に表示された `funnel --bg` を含む行を、先頭から末尾までコピーします。**別の PowerShell ウィンドウ**を開き、そこに貼り付けて実行します。Funnel は接続先のブラウザーから Windows まで通信を届ける機能です。Tailscale が有効化用のリンクを表示したら、Windows のブラウザーで開き、案内に従ってから同じコマンドをもう一度実行します。
6. **最初の PowerShell** に戻ります。「好きな半角数字6桁を入力して Enter」と表示されたら、自分で決めた6桁をキーボードで打ち、Enter を押します。1文字ごとに `*` が表示され、打ち間違いは Backspace で消せます。「入力した6桁で PIN を設定しました」と表示されたら設定完了です。空欄のまま Enter を押すと、代わりにランダムな PIN が表示されます。
7. Windows に表示された **PC の接続先** と **ブラウザー登録コード** を控えます。接続先は `PC名.tail504149.ts.net` のような名前です。最初の PowerShell は開いたままにします。

## 3. 別の端末のブラウザーから操作する

1. **<https://deernn03.github.io/remotedesktop/>** を開きます。
2. 最初の1回だけ、Windows に表示された **PC の接続先** と **ブラウザー登録コード** を入力します。登録コードは表示から5分間、1回だけ使えます。
3. Windows 側で決めた **6桁の PIN** を入力し、**接続する** を押します。
4. Windows の画面が見えたら、画面内をクリックして操作します。

同じブラウザーで次にページを開くと、PC の接続先と登録が保存されているので、**入力するのは PIN だけ**です。登録は自分が使うブラウザーで行ってください。Windows は電源を入れてログインした状態にしておきます。

## 終わるとき・次に使うとき

- **いったん切断する**には、ブラウザーの **切断する** を押します。
- **共有を止める**には、Windows 側の PowerShell で **Ctrl+C** を押します。ブラウザーの登録は次回も使えます。
- **次に使う**ときは、同じフォルダーで PowerShell を開き、`.\Start.ps1` を実行します。同じ接続ページを開き、その回に設定した PIN を入力します。

## うまくいかないとき

- **PowerShell でスクリプトがブロックされる**場合は、展開した `Setup.ps1` と `Start.ps1` をそれぞれ右クリックします。**プロパティ**に **許可する** が表示されていれば、入手元を確認してから選び、もう一度 `.\Setup.ps1` を実行します。
- **新しいブラウザーを登録したい**場合や登録コードの期限が切れた場合は、Windows でホストを Ctrl+C で止め、`.\Start.ps1 -PairBrowser` を実行します。新しく表示された登録コードを使ってください。
- **PIN の試行回数の上限に達した**場合は、1分待ってからもう一度入力します。
- **画面が出ない**場合は、Windows にログインしていること、Tailscale が接続済みであること、最初の PowerShell が開いたままであることを確認します。

<details>
<summary>補足設定と対応範囲</summary>

- 公開ページの接続先を固定する場合は、`site/index.html` の `data-host=""` に Windows で表示した PC の接続先を入れてから公開します。固定すると、初回のブラウザー登録でも PC の接続先欄は表示されません。
- すべてのブラウザー登録を取り消す場合は、Windows でホストを止め、エクスプローラーのアドレスバーに `%LOCALAPPDATA%\Desklink` を入力し、`browser-key` ファイルを削除します。その後 `.\Start.ps1 -PairBrowser` で起動します。
- GitHub Pages の URL を変えた場合は、`.\Setup.ps1 -PagesUrl https://example.com/desklink/` のように公開ページの URL を指定します。次回の `Start.ps1` にも同じ指定を付けます。
- Funnel には HTTPS ポート 8443 を使います。Funnel の公開経路も閉じるには、Windows で `tailscale funnel --https=8443 off` を実行します。次に使うときは、手順 2 の Funnel コマンドを再実行します。
- 操作できるのはログイン後の1画面で、同時に接続できるのは1台です。ロック画面、Windows の管理者確認画面（UAC）、音声、ファイル転送には対応していません。キーボード入力は主に英数字と一般的な操作キーに対応します。
- Windows 側でポインターが画面の角に触れると、安全機能により接続が切れる場合があります。

</details>
