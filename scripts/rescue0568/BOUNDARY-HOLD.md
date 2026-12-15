# 0568 boundary task — 歷史 HOLD；現已由 full-rescue 決策取代

更新：user messages1582296691065749528 / 1582296906347053067 由 PM 傳達後，解除本文件當時的 HOLD；凍結現有不完整雙 mask 與 native smooth，不執行 boundary 候選，不修 polygons，改在同卡執行一次原生後段 manual-assisted rescue。以下保留 source 查核與當時決策作歷史記錄，不是現行禁止後段授權。新執行工具為 full_rescue.py。

Task t_118fbaaf。使用者新指正 message1582296164475080798 經 PM 轉達後，在下一邏輯 boundary 停止；尚未執行本卡 smoothing runner、沒有新 candidate，沒有 inpaint / SR / GS / render，沒有發 signal 或覆寫既有產出。此前「保守 partial 可試」不是使用者接受此山體範圍。

## 直接回答：無色是否和天空同層？

無色只代表目前 orange sand / cyan 手繪崖壁兩個 raw masks 都沒選到，不等於 semantic sky。它包含天空、水、草地、山坡、遠山、瀑布／霧及其他漏選地物。既有 OneFormer 未指派像素也不等於天空，不能全部併山。

若照目前兩 raw masks 接原生後段，沒有另外抽出的地物會留在共同的殘餘全景內容中；在這個「未獨立剝離的 background 表示」意義上，漏選山坡會和天空共存在殘餘全景，但不是被標成 sky、不是保證同一深度平面，也不是已經做出並驗證了這個 3D 結果。raw 外但 smooth 內的窄帶仍可能成為補洞支援區，不能把全部無色都說成一定不變的 background。

重新實看父卡 comparison.jpg：cyan 只覆蓋部分崖壁／上坡；左側下緣跨 land 形成長切線，遠端有尖角；右側瀑布旁有近直線邊及不自然的折線下緣。近草坡、中央遠山／坡地、瀑布及部分下部崖壁都無色。這是人工 polygon 的局部選區問題，不是 RGB 真實地物輪廓，也不是把 smooth 磨好就能補上的缺口。目視者為 developer agent，不是 human approval。

## Source 鎖定與核對

基準 user fork commit d2d644c453bf5c856f5d1d634bf6ead1a64231eb，branch rescue-sand-mountain-0568-t_96fe6f92。2026-12-15 fresh canonical SSH 指定 Vast65255216；07:18:19UTC GPU compute apps 空，PID/comm 與 lslocks 沒有研究 writer。只讀下載 remote 父 checkout 的 consumer source，與上述 Git checkout 逐 SHA256 相同：

- gen_layerdata.py: 90b8e473f81948c1f1dfaec998c6427e6d93583f96486965dccbeda6567a1965
- gen_traindata.py: 226e9745cb5e6201431e2268061775c6c3ed4a83f5962b548c4ade94244f9bbe
- utils/utils_basic.py: 5bf04e6c04433f459297203bc8e7893ace36a1ab336728bc4ba94ee754950e1e

以下是 source-level trace，不是執行後段的測量。父卡 RGB、raw、polygons、depth 全凍結；原 native 結果保留。

## 兩個不同的 layer index 空間，不可混叫 base

A. autolayering mask namespace（父卡已實跑）

- layer0_mask = sand（近）
- layer1_mask = AGENT_MANUAL_cliff_upper_slope（遠，但不完整）
- gen_autolayering.py:235–252 依 native cluster 寫 sharp/raw 及 ksize16 smooth。這裡的 masks 是選取／剝離區，不是所有 RGB pixel 的完整語義分類。

B. 未執行的 gen_layerdata → gen_traindata namespace（以下是按 source 推導）

1. gen_layerdata.py:150–167 先處理最大的 mask index，也就是目前 layer1 山體，從原 RGB 起步。它重新用 ksize50 的 cv2 rectangular dilation 從 sharp 算 smooth，並覆寫 layer1_mask_smooth.png。不是直接沿用 stage3 的 ksize16 smooth。
2. :194–238 將該 smooth 作 LaMa / FLUX Fill 的移除及補洞 mask，產生 layer1_inpaint.png。只剝離所選局部崖壁及擴邊；漏選 land 沒有自動變成另一個完整山體 object。
3. 下一輪 layer0 從 layer1_inpaint.png 起步；:174–192 用 SAM extend/cumulative mask 更新 sharp/smooth 的 _new 版本，再補洞，產生 layer0_inpaint.png。不能先驗假設 SAM 會補齊漏選山體。
4. gen_traindata.py:287–305 建立 RGB list，實際順序是 [layer0_inpaint, layer1_inpaint, 原 RGB]。:277–283 為第一張（剝離最多的殘餘全景）給全域 ones bagel support；其餘 bagel 由 sharp / smooth 計算。這裡 traindata layer0 不是 autolayering 的 sand raw 本身。
5. :248–264 做 RGB alignment：從 residual layer0_inpaint 起，按 sand sharp 混回 layer1_inpaint，再按 mountain sharp 混回原 RGB。未選山坡不會僅因原圖可見就得到獨立 mountain support，而主要依靠 residual panorama 內容。
6. utils/utils_basic.py:55–95：bagel mask 的 object interior 是 1，邊緣與 sharp/smooth 差集可為 0.5，外面為 0。這不是 sky/non-sky 的語義分類。

## Depth 與遮擋代價

gen_traindata.py:129–139 把最後一張「原 RGB」叫 pano_rgb_base，並重新 generate_panodepth，作 depth baseline；它和 RGB list 第一張全 support 的 residual background 不是同一個 base 概念。:144–167 再用 smooth 作 depth-inpainting mask，為剝離過的 panoramas 推導 depth。:180–200 以逐像素 depth 建 RGB/mask point clouds。原生這個後段並不等於直接讀父卡 masked .npy，也不等於承諾逐值保留先前原 depth。

所以「與天空共用殘餘層」不等於把山壓成天空距離平面；原全景 depth 本身有逐像素變化。但山體沒被完整選出，就缺少完整獨立山體的剝離／補出遮擋後背景機會。移動視角時可能出現錯誤相連、切邊、洞、拉伸或遮擋關係問題；這是 source 可指出的風險，不是本卡已觀察到的 render 結果。人工 polygon 穿過同一山坡時，尤其可能把連續表面切成不同支援區，不能憑相對山遠砂近統計保證正確遮擋。

## 為何現在不繼續 boundary 實驗

native smooth 的 sky/water spill 或跨層 overlap 本身不能單憑非零 counts 判定 consumer 契約失敗：它原本就是移除／補洞與 alignment 支援，不是互斥語義 label。受限候選是明示 adaptation，不是天然更正確的 native 替代品。

即使本卡離線候選完成，直接替換 stage3 smooth 也會在 gen_layerdata.py:164–167 被覆寫；有效接點至少要在 consumer 這次重算後、進入 inpaint/SAM extension 前明確決定支援策略，且 _new 與 traindata 的 sharp/smooth 必須一致。這需要另行核准接法，不能暗改 consumer 或直接宣稱已可用。本卡未作該修改。

目前更優先的是使用者確定山體應包含的地物範圍與輪廓，而不是第三輪磨邊或把 all unassigned 併山。現 HOLD 等範圍決策；未完成原定 candidate 驗收，沒有 candidate metrics、PID、OS exit 或測試成功可宣稱。
