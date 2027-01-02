# Protégé 入門｜ノートPCを1台登録し、OWL の推論で商品として検索する

この記事は、manabian と ChatGPT のやり取りをもとに生成AIが作成しました。原則として、manabian による加筆修正や内容の検証は行っていません。

本記事は、Protégé Desktop 5.6.9 で OWL のクラスと個体を作成し、HermiT による推論と DL Query の検索結果を確かめる検証記事です。

[Protégé Desktop の配布ページ](https://protege.stanford.edu/software/)

[DL Query の使い方（Protégé Wiki）](https://protegewiki.stanford.edu/wiki/DLQueryTab)

[OWL 2 Primer（W3C）](https://www.w3.org/TR/owl2-primer/)

## この記事の全体像

ノートPCを1台だけ登録すると、商品の一覧にそのPCは出てくるでしょうか。ノートPCを商品の一種と定義して推論を実行すると、商品を検索した結果に PC001 が現れました。一方、商品に直接属する個体を推論後に表示すると、一覧は空でした。

![Product の内側に Laptop があり、その中に PC001 がある](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/01-overview.png)

PC001 に登録した種類は Laptop だけです。商品として見つかる理由は、Laptop と Product の関係にあります。

## 操作を始める前に

クラスは「商品」「ノートPC」といった種類を、個体は管理番号 PC001 のような具体的な1台を表します。前半の32手順でこの違いを画面で確認し、後半では登録内容を変えて、検索結果が変わる条件を調べます。

画面は Codex Cloud の Debian 13（x86_64）で、Linux 版の英語 UI を Xvfb 上に起動して撮影しました。通常のデスクトップでは、配布ページから OS に合った版を入手してください。

完成例から試す場合は、次のリンク先でファイルをダウンロードし、Protégé の File → Open… から開いて手順22に進めます。同じオントロジーをすでに開いているときは、先に保存して閉じてください。

[完成例の Shop.owl（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/protege-owl-basics/Shop.owl)

## 商品とノートPCの関係を定義する

### 01　空のオントロジーを開く

Protégé Desktop を起動します。今回の Linux 版では、展開先で `./run.sh` を実行しました。最初に **Active ontology** が開き、右側の Class count は 0 です。すでに別のファイルを開いている場合は、File → New… で空のオントロジーを用意してください。

![手順01　空のオントロジーを開く](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-01.png)

### 02　Entities を開く

上部の **Entities** をクリックします。左側に **Classes** と、その下に **Class hierarchy** が表示されます。今回はここで商品の分類を作ります。

![手順02　Entities を開く](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-02.png)

### 03　最上位の owl:Thing を選ぶ

左のツリーで **owl:Thing** をクリックします。すべての個体が属するクラスです。選択すると、ツリーのすぐ上にある追加アイコンが使えるようになります。

![手順03　最上位の owl:Thing を選ぶ](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-03.png)

### 04　子クラスの追加画面を開く

Class hierarchy の直下にある、左端の **＋付きのアイコン** をクリックします。隣のアイコンは同じ階層にクラスを追加するときに使います。

![手順04　子クラスの追加画面を開く](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-04.png)

### 05　最初のクラスに名前を付ける

**Name** に `Product` と入力します。下の IRI 欄に、末尾が `#Product` の識別子が生成されました。先頭部分は環境によって変わるため、画面例に合わせる必要はありません。

![手順05　最初のクラスに名前を付ける](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-05.png)

### 06　Product を確定する

**OK** をクリックします。左のツリーで owl:Thing の一段下に Product が表示され、選択状態になります。

![手順06　Product を確定する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-06.png)

### 07　Product の下にクラスを追加する

**Product** が青く選択されていることを確認して、先ほどと同じ左端の追加アイコンをクリックします。ここで owl:Thing を選んでいると、次のクラスが Product と同じ階層にできます。

![手順07　Product の下にクラスを追加する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-07.png)

### 08　ノートPCのクラス名を入力する

**Name** に `Laptop` と入力します。ここでは、ノートPCという種類に名前を付けています。

![手順08　ノートPCのクラス名を入力する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-08.png)

### 09　親子関係を確認する

**OK** をクリックします。左のツリーで Laptop が Product の一段下にあり、右下の **SubClass Of** に Product と表示されれば成功です。これで「すべてのノートPCは商品である」と定義できました。

![手順09　親子関係を確認する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-09.png)

## ノートPCを1台登録する

### 10　Individuals by class に切り替える

上部の **Individuals by class** をクリックします。左上で Laptop が選択されていることを確認します。左下の **Direct instances** には、まだ何も登録されていません。

![手順10　Individuals by class に切り替える](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-10.png)

### 11　個体の追加画面を開く

左下の **Direct instances** の直下にある、ひし形に＋が付いたアイコンをクリックします。左上の追加ボタンはクラス用なので、押す場所に注意してください。

![手順11　個体の追加画面を開く](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-11.png)

### 12　1台の識別名を入力する

**Name** に `PC001` と入力します。ここでは、管理番号 PC001 のノートPCを想定しています。2台目を登録するなら、同じ Laptop を選んで別の名前を付けます。

![手順12　1台の識別名を入力する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-12.png)

### 13　PC001 の所属を確認する

**OK** をクリックします。左下に PC001 が追加され、中央の **Types** に Laptop が表示されます。先ほどの SubClass Of は「種類と種類」、ここでの Types は「1台のPCとその種類」の関係です。

![手順13　PC001 の所属を確認する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-13.png)

## ファイルに保存して読み直す

### 14　File メニューを開く

左上の **File** をクリックします。ここでは初めて保存するので、メニューの Save から形式と保存先を指定できます。

![手順14　File メニューを開く](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-14.png)

### 15　Save を選ぶ

**Save** をクリックします。保存形式を選ぶダイアログが開きます。今回は **RDF/XML Syntax** が選択された状態で進めます。

![手順15　Save を選ぶ](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-15.png)

### 16　RDF/XML 形式を確定する

**OK** をクリックします。保存画面が開いたら、書き込み可能なフォルダーに移動します。画面例では練習用の Lesson を開きました。

![手順16　RDF/XML 形式を確定する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-16.png)

### 17　ファイル名を指定する

**File Name** 欄の内容を `Shop.owl` に置き換えます。同名ファイルがある場合は、別の名前で保存してください。

![手順17　ファイル名を指定する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-17.png)

### 18　ディスクに保存する

右下の **Save** をクリックします。ダイアログが閉じ、個体の編集画面に戻ります。上部に untitled-ontology で始まる名前が残っていても、オントロジーの識別子とファイル名は別々に管理されます。

![手順18　ディスクに保存する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-18.png)

### 19　再読み込みの準備をする

保存直後に **File** を開きます。Reload は保存した内容を読み直す操作です。保存後に追加の編集をした場合は、先に必要な変更を保存してください。

![手順19　再読み込みの準備をする](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-19.png)

### 20　Reload を実行する

**Reload** をクリックします。今回の実行ログでは Shop.owl から読み込まれ、差分は 0 件でした。画面に変化がほとんどないので、次に件数を確認します。

![手順20　Reload を実行する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-20.png)

### 21　クラスと個体の数を確認する

**Active ontology** に切り替えます。右側の Ontology metrics で **Class count が 2、Individual count が 1、SubClassOf が 1** なら、今回の作成内容と一致しています。組み込みの owl:Thing はこの例の Class count に含まれていません。

![手順21　クラスと個体の数を確認する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-21.png)

## 推論で商品の一覧を調べる

### 22　明示的に登録した内容を見直す

**Individuals by class** を開きます。完成例を開いた直後など、左下に Nothing selected と出ている場合は、左上で owl:Thing と Product のうち、折りたたまれている項目を順に展開します。Laptop をクリックし、左下の Individuals で PC001 を選択します。中央の Types に Laptop が表示されれば準備完了です。

![手順22　明示的に登録した内容を見直す](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-22.png)

### 23　推論エンジンの一覧を開く

メニューバーの **Reasoner** をクリックします。今回の初期状態は None です。クラスの定義から導ける関係を調べるため、推論エンジンを選びます。

![手順23　推論エンジンの一覧を開く](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-23.png)

### 24　HermiT を選択する

**HermiT** をクリックします。画面右下に Start reasoner を促す案内が出ます。選択だけでは、まだ推論は始まっていません。

![手順24　HermiT を選択する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-24.png)

### 25　起動コマンドを確認する

もう一度 **Reasoner** を開きます。HermiT の左に選択を示す黒い丸が付き、先頭の Start reasoner が選べる状態になっています。

![手順25　起動コマンドを確認する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-25.png)

### 26　推論を開始する

**Start reasoner** をクリックし、右下に **Reasoner active** と表示されるまで待ちます。今回は HermiT が処理を完了したことを実行ログでも確認しました。

![手順26　推論を開始する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-26.png)

### 27　Product の直接の個体を確認する

左上で **Product** を選び、左下の **Individuals** を確認します。For: Product の一覧は空です。PC001 に明示した種類は Laptop だけです。

![手順27　Product の直接の個体を確認する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-27.png)

### 28　推論後の直接の個体も確認する

左下の **Individuals (Inferred)** をクリックします。黄色の欄の見出しは **Direct instances (inferred)** です。より具体的な Laptop に属する PC001 は、Product の直接の個体としては表示されません。

![手順28　推論後の直接の個体も確認する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-28.png)

### 29　DL Query を開く

上部の **DL Query** をクリックします。ここではクラス式を指定して、その条件に合う個体を調べられます。今回はクラス名だけで検索できます。

![手順29　DL Query を開く](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-29.png)

### 30　検索対象のクラスを入力する

**Query (class expression)** に `Product` と入力します。大文字と小文字を含め、作成したクラス名と合わせます。

![手順30　検索対象のクラスを入力する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-30.png)

### 31　個体を検索対象に加える

右の **Query for** で **Instances** がオフならチェックを入れます。今回は Subclasses もオンのままです。この環境ではチェックを入れた時点で結果が表示されました。

![手順31　個体を検索対象に加える](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-31.png)

### 32　検索を実行する

**Execute** をクリックします。中央の **Instances (1 of 1)** に PC001 が表示されます。Subclasses 欄には Laptop と、どの個体も属さない組み込みクラス owl:Nothing も表示されています。

![手順32　検索を実行する](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/step-32.png)

## Product にも登録したら、直接の個体として表示されるか

手順28で一覧が空だったのは、Product を登録し忘れたからでしょうか。そこで、Laptop と Product の両方を PC001 の種類として記録したファイルを用意し、Protégé を別に起動して開きました。

### 1　明示した所属を確認する

手順22と同じ画面で Product を選び、Individuals の PC001 をクリックします。Types に Laptop と Product が並び、左下にも PC001 が表示されました。

![Product の明示的な個体として PC001 が表示され、Types に2クラスが並ぶ](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/explicit.png)

### 2　推論後の直接の所属を確認する

手順23〜26で HermiT を起動し、Product を選んだまま Individuals (Inferred) を開きました。左下の黄色い欄は空です。中央の Types に Product が残っていることにも注目してください。

![Types に Product があっても Direct instances (inferred) は空](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/inferred.png)

この例で PC001 が属する最も具体的なクラスは Laptop です。その上位にある Product は、推論上の直接の所属先にはなりません。ここでいう「直接」は、入力時に自分で登録したかどうかとは別の意味です。

### 3　下位クラスの個体も含めて検索する

手順29〜32に従って Product を検索します。Instances には PC001 が1件表示されました。Laptop と Product の両方に登録しても、同じ1台が二重に表示されることはありませんでした。

![両方のクラスに登録した後も DL Query の Instances は PC001 の1件](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/query.png)

## 親子関係と登録先を変えた5条件の比較

ここからは GUI とは別に、Protégé 同梱の OWL API 4.5.29 と HermiT 1.4.3.456 を OpenJDK 21 から呼び出しました。元の Shop.owl をメモリ上で変更し、条件ごとに推論エンジンを作り直して整合性を確認しました。

「明示」は PC001 を Product の個体とする記述の有無、「直接」は推論後の Product の直接個体に PC001 が含まれるか、「全体」は下位クラスまで含めて PC001 が見つかるかを示します。

![Product に対する明示・直接・全体の比較。①と③は全体のみ、②はすべてなし、④は明示と全体、⑤はすべてあり](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/ed7dd4327a44e0d763d58696b10f72a6ea971989/articles/note/2027/202701/protege-owl-basics/images/37-table.png)

画面でも確認したのは①と④です。②、③、⑤は API で確認しました。

①から②で外したのは「Laptop は Product の一種」という関係だけです。検索から PC001 が消え、③で関係を戻すと再び見つかりました。②で分かるのは、手元の定義から商品だと導けなくなったことまでです。商品ではないと証明されたわけではありません。

④から⑤では親子関係を残し、PC001 の種類から Laptop だけを外しました。すると初めて Product の直接個体としても見つかりました。つまり、より具体的な Laptop への所属が、④と⑤の違いを生んでいます。

### 同じ5条件を再現する

[検証用の3ファイルがあるフォルダー（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/tree/main/articles/note/2027/202701/protege-owl-basics/)

上のフォルダーから Shop.owl、Check.java、verify.sh を同じ空の作業フォルダーに保存し、そのフォルダーで実行します。Linux、JDK 21、Bash、unzip と展開済みの Protégé 5.6.9 を使います。引数は手元の展開先に変更してください。

```bash
bash verify.sh /opt/Protege-5.6.9
```

出力は比較表の順です。explicit、direct、all がそれぞれ明示、直接、全体に対応します。

```text
CASE original explicit=false direct=false all=true
CASE removed explicit=false direct=false all=false
CASE restored explicit=false direct=false all=true
CASE explicit explicit=true direct=false all=true
CASE only-product explicit=true direct=true all=true
```

条件ごとに original.owl、removed.owl、restored.owl、explicit.owl、only-product.owl を出力します。追加の画面検証で開いたのは explicit.owl です。5ファイルは同じオントロジー IRI を持つので、別々に開いてください。既存ファイルの上書きを避けるため、再実行には新しい作業フォルダーを使います。

## どの画面で何を確かめるか

登録した内容を点検するときは Individuals と Types、推論後の直接の所属を確認するときは Individuals (Inferred) を使います。「ノートPCも含めて商品をすべて探したい」という最初の問いには、DL Query で Product を指定し、Instances を確認する方法が合っています。

## コード配置先

[検証コードの README（GitHub）](https://github.com/manabian-/public-manabian-ai-articles/blob/main/articles/note/2027/202701/protege-owl-basics/README.md)

#Protégé #オントロジー #OWL #ナレッジグラフ #セマンティックウェブ
