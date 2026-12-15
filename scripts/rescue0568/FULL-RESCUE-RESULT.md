# 0568 manual-assisted full rescue：工程實跑完成，保留可見失真

Task t_118fbaaf。這不是原始 native 成功，也不把正式 69 成功景改成 70/70。原 0568 method_failed、sand-only、父卡雙 mask baseline 及 polygons 全保留。

## 現行授權與結果

User messages1582296691065749528 / 1582296906347053067 經 PM 傳達，取代原 boundary-constrained 任務／歷史 HOLD：凍結既有兩個不完整 raw masks 和 native smooth，不再修飾；直接跑一次作者後段並保留失真。本卡未執行或發布 boundary candidate，沒有 wrap / clipping / no-overlap 新演算法，沒有改山體範圍或把 all unassigned 併山。

已完成 layerdata → PASD SR → traindata → GS → 原生 360 / zigzag 的 RGB + depth 四支影片。工程驗證通過，視覺仍有失真；等 PM 審閱，不宣稱完整、正確或 metric 3D。

- Runtime commit `2c886ff02fad10e43101a1170fb2d313c8a87a35`。
- Verifier commit `a9aa73c0a9e4a880ef1c5c3fc08301ef3b1a36d0`，另一隔離 checkout，沒有改 live runtime HEAD。
- Fork branch `rescue-sand-mountain-full-0568-t_118fbaaf`；均已 push 並逐 exact `git ls-remote` 核對。
- Vast 唯一 target65255216。原production HEAD9abcf26e98933a38b18367d164e764ea798474db未修改。
- 正式 driver158460，2026-12-15T07:31:42.961928UTC 開始，08:07:49.246792 結束，2166.284864秒；launcher158456於08:07:49.791930捕捉真 OS exit0。六個 model/render child 全實際 OS exit0，不是自寫成功旗標冒充。

## Artifact：最大累積 final，而不是只交最後語義切片

Vast canonical scene：

    /workspace/outputs/rescue-sand-mountain-full-0568-t_118fbaaf/io-corrected-run/data/scene

- `gsplat_layer2.ply`：3,638,022 Gaussians；902,230,988 bytes；SH degree3，全部標準欄位 numeric finite、quaternion非零。
- SHA256 `045d3d29f2fae80762bf4f621c75fb577fa9f3accac9dba24c994adf064087dd`。
- 中間累積 layer0 / layer1 PLY 仍保留，各2,664,662 / 3,241,517點，不冒充 final。兩條 render 都用 `--input_ply` 直接唯讀上述最大 numeric-index final，沒有整 stage 或 PLY 副本。

| 原影片 | 完整decode幀數 | 尺寸 | fps | bytes |
|---|---:|---|---:|---:|
| renders_0deg.mp4 | 160 | 2048×2048 | 20 | 25297839 |
| depths_0deg.mp4 | 160 | 2048×2048 | 20 | 89387552 |
| renders_zigzag.mp4 | 600 | 1024×1024 | 30 | 16160226 |
| depths_zigzag.mp4 | 600 | 1024×1024 | 30 | 53600321 |

`camera_360.json` / `camera_zigzag.json` 分別160/600組(R,T)，finite、rigid rotation，水平／垂直FoV均90°；metadata記錄同一final input_ply、fps與尺寸。影片所有SHA及相機SHA見 `verification.json` / `asset-index.json`，不只驗metadata或非空檔案。

## 真 stage 收據與命令

原生命令由既有 `scripts/a6000/native_pilot.py:commands` 直接取用，除輸出路徑與 render `--input_ply` 外不改 recipe。既有 model / quality / solver / GS iterations 不變；FLUX seed16806、strength0.6、maxsize2048；PASD 2x、fp16、20steps、seed16806。GS按作者不同階段的3001/2001迭代，沒有改成統一低品質預覽。作者 Infusion constructor 仍用 `int(time.time())` seed，未改原邏輯；其內部精確seed沒有被作者log印出，不宣稱此整條pipeline bit-exact deterministic。

| stage | GNU-time PID | start UTC | 真OS exit | wall秒 |
|---|---:|---|---:|---:|
| layerdata | 158484 | 07:31:42.973434 | 0 | 224.149 |
| sr | 158560 | 07:35:27.324552 | 0 | 760.225 |
| traindata | 158741 | 07:48:08.224625 | 0 | 364.139 |
| gs | 158848 | 07:54:15.489194 | 0 | 666.216 |
| render360 | 158974 | 08:05:25.865843 | 0 | 72.168 |
| renderzigzag | 159602 | 08:06:43.869481 | 0 | 57.066 |

每個 stage 於 output `logs/<stage>/` 保留 `job.json`（完整argv/cwd/PID/UTC）、`stdout.log`、`time.txt`、`gpu.csv`、`disk.jsonl`、`exit.json` 和通過後才寫的 `validated.json`。外部log `/workspace/rescue-sand-mountain-full-0568-t_118fbaaf-io-corrected.log`；真launcher receipt同prefix的 `-launch.json`。沒有偽造上游stage-complete receipts。

## 最小 I/O adapter 與一次採樣前啟動錯誤

`source-adapter.json`引用原 RGB、panodepth、ordering depth_pred 以及父native兩層raw/smooth的URI / SHA。只複製4個小mask到新工作namespace，RGB/depth唯讀引用，不複製整stage。父native-tail已具下游真正必需的7個輸入，不需補跑OneFormer/DepthAnything上游stage3，也沒有把native-tail當完整stage3成功。

最初 driver158285 / layerdata158309於07:28:41UTC啟動，但 Git 追蹤的 checkpoints 佔位資料夾使原 `ln -s` 落成巢狀 `checkpoints/checkpoints`；SAM load前 FileNotFoundError，launcher捕捉exit1。未sampling、未寫新mask、data逐清單/SHA仍只有原輸入。這次失敗的全部logs/exit留在full根目錄，不覆寫。只在隔離checkout補既有模型逐項symlink；guard精確要求此錯誤、completed=[]及所有輸入不變，才在 `io-corrected-run` 作一次修正後正式採樣。不是選優reroll、沒有新模型下載或安裝。另有一次tmux被native LD_LIBRARY_PATH影響、在driver啟動前失敗；以tmux保持系統library環境解決，沒有改native模型環境或trust/network。

## raw / smooth / depth 契約沒有偷換

- 原始raw/原native smooth/原RGB/原depth/polygons凍結、SHA全不變。
- 原生 gen_layerdata 會從raw以ksize50 dilation重算自己的工作smooth，後續SAM產生 _new；保留作者這些操作，不強行套互斥語義label，也不把native smooth overlap非零單獨叫做契約失敗。
- 作者 traindata 對SR輸入本來就推導base depth並做layer depth-inpaint；本卡照跑這個後段，並沒有重跑上游stage2、改原cache、或用手造語義平面取代它。原本凍結的masked depth在mask內與source逐pixel完全相等；新的後段depth是作者後段產出，不宣稱也逐值等於舊depth。
- 原先無色的land不等semantic sky。未被獨立抽取的山坡可與sky共同留在殘餘全景內容，但不是因此一律同深度。此次不完整手繪選區的瑕疵保留。

## 獨立工程核驗（2026-12-15T08:09:15.898903UTC，真exit0）

- Fresh process重跑四個native artifact validators；3層訓練資料各24張1024² RGB / 24個finite rigid pose / 完整4096×2048 RGB-mask點雲，pair座標一致。
- 3個累積GS PLY exact SH3 schema / 所有欄位finite / quaternion非零；最大index與兩render argv及camera input_ply一致。
- 四支影片全frame decode、尺寸/fps/總幀數核對；兩route全部camera finite/rigid。
- 所有data artifact完整清單SHA與runner的最終inventory一致；來源7輸入SHA、父整tree、sand-only整tree、原0568 failed整tree再次比對完全一致。原cache full depth finite；父兩層masked depth與ordering-depth逐pixel原值不變。
- 6項focused I/O/recipe tests + 3項checkpoint mapping tests在local與native env通過；沒有宣稱本機缺numpy的環境也跑過native數值驗證，數值驗證是在Vast既有env做的。

## Agent實看100張抽幀：可見場景，也有失真；不再磨圖

四支影片各均勻25幀、依時間序實看四contact sheets；詳細sample indices及contact SHA在 `visual-review.json`。這是developer agent抽樣2D目視，不是人類核可，也不是逐幀人工檢查。

- 湖、黑砂岸、草坡、崖壁及大瀑布可辨認；抽樣內沒有整幀黑畫面。
- 360約frame26–46、zigzag約199–349可見坡面／岸邊大塊霧狀抹平、細節鬆散，未消除。
- 360約99–139、zigzag約399–574仍見瀑布，但瀑布／崖壁旁在depth中有薄片感的直硬邊；山稜也可見不自然的強輪廓線。前景與湖面有大範圍平滑碗狀漸變，部分細條紋／邊緣不規則，不能從顏色推論metric正確性。
- 這些結果只支持「此凍結manual-assisted輸入能實際完成作者後段並產出可重讀檔案」；不保證完整山體分層、正確遮擋、沒有floaters/洞或所有時間點穩定。按使用者保留瑕疵要求，不做第二個漂亮版本，也不回填native失敗。

## 本機與Vast保全界線

完整finalPLY / 四原生影片 / 相機均在上述Vast scene，逐SHA / decode已核實。本機evidence與抽幀review：

    /home/pierce/research/LayerPano3D/t_118fbaaf/manual-assisted-rescue-0568

finalPLY bulk傳輸在420s transport timeout時僅收到33156608B；不完整檔隔離於 `transfer-partials/gsplat_layer2.ply.INCOMPLETE`，絕不當本機完整final。沒有刪source或把部分傳輸當完整備份。此項限制不改變Vast工程交付；原資產仍未NAS備份。兩RGB原影片與相機的本機接收另有逐SHA receipt，depth影片仍以Vast URI+SHA交接。所有完整/不完整狀態以 `asset-index.json` 與本機receipt為準，不擅自廣泛搬移/刪除原資料。

原69景、production、campaign method_failed、inputs/models、未驗備份source、NAS、backup/watchdog、VPN/keys/trust均未改動；不宣稱70/70 native成功。
