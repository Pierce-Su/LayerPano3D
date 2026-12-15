# 0568 sand + mountain：有界輔助遮罩／depth 試跑（待 PM 核可）

Task t_96fe6f92。新增 adaptation，不是原生成功、整景救援或有效 3D；原 campaign 0568 method_failed、69 成功景、sand-only 結果全部不變。沒有 inpaint / SR / PASD / GS / render。

## 實跑及目視結論

- 固定同一 2048×1024 RGB、sand-only full segmentation cache、原 panodepth、原 native ordering depth；零新模型下載、零新 segmentation/depth inference、零 seed reroll。
- Mountain 是 developer agent 依原 RGB 描繪的兩個保守 polygons，不是 OneFormer 自動分類或人類核可。所有原尺寸 vertices、選區及排除規則見 `mountain-polygons.json`／輸出 `annotation.json`。先 union polygons，再排除原 sand/sky/water 已指派像素，絕不把所有 unassigned 填成山。
- 只取可見崖壁及上部草坡；刻意漏掉近草地、瀑布／霧、遠小丘及不確定窄邊。下緣部分直接切在 land 裡，明顯為不完整保守選區，不是完整 mountain/grass segmentation。這點在 ERP 及 pinhole views 可見。
- Agent 已真正看 RGB、distinct overlay、每層 raw/smooth/depth、RGB/overlay 各八個水平方向與兩極；cyan 主要對齊崖壁／上坡，orange 對齊黑砂岸邊。raw 沒有明顯大面積天空／湖面侵入；既有 labels 的零污染不是獨立真值保證。skyline 留有保守未選窄帶；瀑布與 cave 下部未填。

| mask | raw pixels | native smooth pixels | raw known sky/water | smooth known sky / water / sand |
|---|---:|---:|---:|---:|
| sand | 451227 | 502778 | 0 / 0 | 0 / 20008 / 449050 |
| agent-manual cliff/upper-slope | 353516 | 414299 | 0 / 0 | 3298 / 5809 / 3058 |

Polygons 本身 354359px；排除既有 sand192、水651、sky0 後 raw mountain353516。兩 raw overlap0；兩 native smooth overlap7603。原生 smoothing 未改，確實越界至天空／水／砂；comparison 的 magenta 可見左側遠岸交疊。不能把 raw 的排除規則誤說為 final smooth 都排除了 sky/water。

## 逐像素 depth 與原生 ordering

原 `depth.npy` 與 `depth_pred.png` 不改；每 mask 的 numeric .npy 在 mask 內逐元素等於 source、外面 NaN。source 全幅全部 finite；NaN 只表示 masked-out，不是原 depth 有缺值。沒有固定語義平面、沒有 depth fallback、沒有新幾何排序。

| layer | panodepth min / median / max | native ordering min / median / max | native ordering statistic |
|---|---|---|---:|
| sand | .2 / .247430 / .827988 | 5304 / 46591 / 65535 | 50655.944906 |
| mountain | .484150 / .611066 / .896646 | 2781 / 15470 / 21636 | 15919.035133 |

完整 p0/p25/p50/p75/p100、mean/std/unique counts 見 `result.json`。Mountain panodepth341301 unique values、native ordering18083 unique values，非平面。

沿用原生 pinned AST filter→statistic→KMeans(random_state42)→raw/smooth writer，沒有更換 KMeans 或強迫反轉語義。native ordering 是 DepthAnything 相對 inverse depth（較高較近）；statistic 為剔除最低四分位後剩餘值的平均，先升冪排序再反向命名 layer index。原生自然產生：

    Sorted Panoptic: mountain4, sand2
    Sorted Depth:   15919.035132780411, 50655.94490590123
    native layer0:  sand451227px
    native layer1:  mountain353516px

支持此次保守 upper-cliff 選區相對砂岸較遠。兩 semantic masks 得兩 native 層是實際本次輸出，不是一般保證。兩層 depth 分布仍有重疊，不證明所有山 pixel 都比所有砂 pixel 遠；數值是相對 depth、不是 metric distance。

## 接縫與球面核對

同機執行 skill v0.2.0，13 bundled tests PASS；RGB 及 raw distinct-overlay 各 10 張 384² 視圖，yaw0/45/90/135/180/225/270/315，再 zenith/nadir；水平／垂直 FoV 均90°，同中心重投影。20 PNG 完整 decode、manifest 所有產出 SHA、角度／順序／尺寸已獨立驗證。實看兩 contact sheets／ERP；yaw180 wrap 的崖壁遮罩顏色連接、315→0岸線／崖壁相續，但下界為人工部分選區。強 ERP／極點變形仍屬原圖限制，這不是幾何修復或3D驗收。

左右 edge mask XOR：sand raw3 / smooth143px；mountain raw3 / smooth393px。原生 get_smooth_mask 不是 wrap-aware，不能宣稱最終 smooth 接縫完美。review.md 為 agent 2D review，manifest reviewed_2d 並存 review SHA；verdict review（待 PM），不是 human approval。

## 真執行與驗證收據

Vast instance65255216；fresh GPU compute空／writer檢查／原.batch.lock獨占；production tracked HEAD不變9abcf26e98933a38b18367d164e764ea798474db。

    checkout /workspace/rescue-sand-mountain-0568-checkout-t_96fe6f92
    output   /workspace/outputs/rescue-sand-mountain-0568-t_96fe6f92
    outerlog /workspace/rescue-sand-mountain-0568-t_96fe6f92.log

    source /workspace/layerpano3d-a6000/env.sh
    /workspace/layerpano3d-a6000/venv/bin/python scripts/rescue0568/mountain.py

主試驗 runtime commit01254840923d57a11062638ba6877adda784ca94；PID156984，start2026-12-15T07:00:39.521915+00:00、end07:00:57.540642、18.329101秒，自寫 exit receipt0（detached launcher 未 wait，因此不冒稱此收據是 launcher 捕捉的 OS rc）。

為補足真 OS rc，另外以 fresh-process 執行一次完全相同 cached native tail，無推論／無 mask 修改／無 reroll；只新寫小型 raw/smooth PNG，逐 SHA 重現原兩層全部 raw/smooth：

    /workspace/layerpano3d-a6000/venv/bin/python scripts/rescue0568/verify_mountain.py
    # 內部真 subprocess.run([... verify_mountain.py --native-child])

confirmation PID157533／2026-12-15T07:06:12.459073+00:00，parent 真捕捉 child OS exit0；外部亦捕捉 verifier OS exit0，收據UTC07:06:24.218958。見 independent-verification.json、native-confirmation-start.json／.log。未把 receipt 的0冒充原 detached subprocess 的 OS rc。

遠端既有env10 tests PASS（6既有＋4新增）；本機兩個Python缺numpy而未能跑，未安裝依賴。獨立 verifier 完整decode40影像（確認重跑前的集合）、depth逐pixel相同、所有sources SHA、原failed全tree以及主試驗前後sand-only全tree一致。整包 original stages／模型沒有複製，沒有改 production/sourceadapter/NAS/VPN/backup/watchdog。

## 保全與重現限制

RGB SHA cc3badc9a1eacf0ab72af898de79fbf16688fe6e63b91fda474f3b6f71757f4a
segmentation SHA ca1b9f87e2137069b3f909616af1f2936897675a67af5e6a65c1bee769605e7c
panodepth SHA a87e2f4afdd094b4d94a31eab376c07395efc4ee2871b5a911ed6edb1a611d76
native-ordering PNG SHA 782953956f69146ce6d0599959a3f220bbf6f530629a920898a81ce618d876c4
sand raw PNG SHA 936ec530ae81a51c44ae31d265fc8717a6c9143d2e0807070b2694face5baf15
mountain raw PNG SHA 69608de824ba83b72136e21b0064546517a0f01ae255a32f9c396a0bb35cd2a7

原砂岸 full cache/native-depth 保留不改，以唯讀 URI/SHA 引用；大 masked numeric arrays／20投影 PNG 留上述 Vast 獨立output，新證據小包與可直接給user的三張對照圖附卡。程式在 Pierce-Su/LayerPano3D isolated task branch。one-shot namespace 已用過，執行會拒絕重播，不刪原輸出重跑。

建議 PM 僅核此次保守 raw masks + 相對 ordering 有界可行性；後段前需決定是否接受部分覆蓋及原生 smooth污染／交疊／接縫，或另立 smoothing政策改動卡。本卡不自改smooth、不自開後段、不聲稱有效3D。
