# 0568 rescue-sand：有界、單因子分層試驗

Task t_90e5c7bb；這是新增 adaptation，不是原 campaign 重跑。原 0568 的 method_failed/no_retained_foreground 保持不變。

## 已執行結果（2026-12-15 UTC）

Runtime commit `1d131a09c44f57dc8ca5393a95d3a328683ab1d1`，base/未改 production HEAD `9abcf26e98933a38b18367d164e764ea798474db`。

| 同一 cached segmentation/depth | retained layers | raw pixels | raw coverage |
|---|---:|---:|---:|
| 原生 outdoor filter | 0 | 0 | 0% |
| rescue config 僅豁免 sand102 | 1 | 451227 | 21.516180% |

prepare PID155810 / exit0。正式 layer PID155879，開始 2026-12-15T06:45:08.390542Z，exit0；真 command/epoch UTC/實際 exit 見 `prepare-job.json`、`prepare-exit.json`、`layer-job.json`、`layer-exit.json`。GPU 沒有用來重新跑深度；OneFormer 沿原生 CPU 路徑。

工程判斷：sand background filter 確實是本次固定分割下「零 retained layers」的可修阻塞。原生 filter→KMeans→mask writer 能產生一個合理黑砂岸邊 raw layer。這不等於有效3D，更不等於整景救援成功；未授權後段未執行。

## 唯一語義變更與保留控制

`experiment.background(rescue, original)` 在 rescue=True 時只移除 background label102。不是把未知 pixels 補成前景，也不加入其他類別。原生 outdoor 清單：

    87,96,97,98,99,100,102,103,105,106,113,122,123,125,126,132,119,88

rescue 清單：

    87,96,97,98,99,100,103,105,106,113,122,123,125,126,132,119,88

實際 resolved model mapping：sand102、water-other113、sky-other-merged119。fresh output segment IDs 分別2/3/1，不可混淆 class ID 與 segment ID。

| class | segment | score | pixels | 原生/救援 |
|---|---:|---:|---:|---|
| sky-other-merged119 | 1 | .999167 | 525076 | 排除/排除 |
| sand102 | 2 | .962772 | 451227 | 排除/保留 |
| water-other113 | 3 | .941010 | 355487 | 排除/排除 |

總像素2097152；assigned1331790，unassigned765362（36.495304%），raw mask 完全等於 segment2，沒有加入任何 unassigned、sky 或 water pixel。

模型 `shi-labs/oneformer_coco_swin_large`，既有 local revision `3a263017ca5c75adbea145f25f81b118243d4394`。全部 checkpoint bytes/SHA 和舊獨立診斷逐項吻合。HF_HUB_OFFLINE=1、TRANSFORMERS_OFFLINE=1、local_files_only=True；沒有下載。原生 processor/task=panoptic、target1024×2048、default threshold=.5 / mask_threshold=.5 / overlap_mask_area_threshold=.8。torch2.4.0+cu118、transformers4.45.2。

歷史診斷未存 full segmentation，只存縮圖；因此 prepare 真做 ONE fresh inference，保存 full segmentation.npy/configs。新試驗固定 random/NumPy/torch seed42；舊診斷沒有記 seed，不聲稱復原歷史 RNG。模型 eval/CPU，fresh segments/scores/pixelcounts 和舊診斷吻合；沒有 reroll/sweep。

input RGB SHA `cc3badc9a1eacf0ab72af898de79fbf16688fe6e63b91fda474f3b6f71757f4a`。
full segmentation.npy SHA `ca1b9f87e2137069b3f909616af1f2936897675a67af5e6a65c1bee769605e7c`。
raw mask SHA `936ec530ae81a51c44ae31d265fc8717a6c9143d2e0807070b2694face5baf15`。

## 深度重用與精確執行邊界

沒有重新跑 gen_panodepth、DepthAnything、PASD、inpaint、traindata、GS 或 render，也沒有 depth fallback。reuse 原唯讀 panodepth depth.npy（finite .2–1.0）及原 failed partial 的 depth_pred.png（finite0–65535）作原生排序深度。兩者 sourceURI/SHA 在 prepare-start.json；輸出以 symlink 引用，不複製 stage 或 PLY。

分層不是冒稱 full native stage3 從頭重跑：wrapper 從 pinned `gen_autolayering.py` AST 取出原生 draw_mask_overlay/get_smooth_mask 與 `panoptic_depths...` 起的完整 tail，注入同一 cached segmentation、segments_info、labels、原 ordering depth。接著真執行原 filter→depth statistic→KMeans(random_state42)→raw/smooth PNG writer。原生原檔 SHA `81696fd6c82c4ebb9f2ac16c0f66bafe23a5ea6133bbc8b74ae4d86c084faf14` 未改；AST suffix逐節點一致測試已通過。overlay random seed 固定只影響視覺顏色。

## 真目視與限制

Developer agent（不是人類批准）已實看 preflight-rgb-depth-sand.jpg、baseline-vs-rescue.jpg、native-smoothing-caveat.jpg：黑砂前景岸邊輪廓合理；lake interior/sky 在 raw mask 外。草地、崖壁、大部分 rocks 不在此 layer，水邊窄石帶有缺口。本卡只做 mask/depth 的 ERP 局部語義核對，不宣稱完整球面/接縫/整景或3D QA。

原生 smooth 並非 raw mask：502778px（23.974323%），加入53728、失去2177 raw pixels。其中33720原 unassigned、20008 water pixels 被既有 smooth 邊界覆蓋，sky0。實看 red added 邊帶可見岸邊向水/草地擴張；blue lost 薄邊在縮圖不易辨識，以數值驗證為準。這是原生 get_smooth_mask 的既有形態學/邊界行為，未修改或把這些 pixels 重新分類。不能把「raw未補unassigned」誤寫成「所有輸出mask都不含unassigned」。此限制需 PM 決定是否容許未來後段試驗；本卡不自行改 smoothing 或加新條件。

所有 mask/JPEG 完整 decode，raw PNG二值且非空，depth有限；原0568整棵 file inventory size/SHA 在 prepare、layer、獨立verification後完全一致。其他 completed/unbacked scene、NAS、sourceadapter、production HEAD、backup/watchdog 沒有寫入或刪除。

## 路徑與重現

    Vast exact instance65255216
    checkout /workspace/rescue-sand-0568-checkout-t_90e5c7bb
    output   /workspace/outputs/rescue-sand-0568-t_90e5c7bb

執行命令（已執行紀錄，不可往用過 namespace 重播）：

    cd /workspace/rescue-sand-0568-checkout-t_90e5c7bb
    source /workspace/layerpano3d-a6000/env.sh
    export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
    /workspace/layerpano3d-a6000/venv/bin/python scripts/rescue0568/experiment.py prepare
    # 實看 preflight-rgb-depth-sand.jpg，核對 config/source hashes，再准許：
    /workspace/layerpano3d-a6000/venv/bin/python scripts/rescue0568/experiment.py layer

程序是 exact-input/one-shot experiment，不是通用 pipeline CLI。輸出用 exclusive-create；再次執行會拒絕已用 namespace。要重現新 realization，必須另授權新 namespace 並版本化常數，不能刪舊目錄再跑。要重現本次 filter 結果應直接讀原 cache，不需再推論。

本機6 tests中5PASS/1因缺modelenv skip；同遠端既有env6/6 PASS（含真原生 tail 小array fixture），實景另通過獨立fresh process驗證。初版 test 的 AST tuple selector 誤選 w,h，修正為全 suffix比較後通過；沒有為此重跑 inference。

證據 archive 附 compact receipts/config/hash/三張實看圖/raw及smoothmask。大 full segmentation/cache 保留在上述 Vast 專有目錄，不塞 Vault。原 campaign 的69成功/0568method_failed與NAS未驗7scene仍是另一任務的帳，不回填成功。後段需另行決策；目前僅送 PM bounded experiment review。
