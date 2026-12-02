# LayerPano3D 全 pipeline 宣告式設定／stage I/O 契約

## 狀態與用途

`configs/curated-photo70.pipeline-contract.json` 是 **declarative_only_adapters_not_implemented**，不是 working full runner，也不是 GPU 啟動授權。它引用唯一的 `curated-photo70.json`（schema=2），共用 metadata、output_root、逐字70 captions、seed、LoRA、native T2P 品質；不複製70份設定。`phase1_stages` 只能是 `stage_1_t2p`。`scripts/validate_pipeline_contract.py` 只用標準庫讀 JSON／AST、解析依賴與路徑，不 import 模型、不檢查權重 readiness、不建立輸出、不執行或搬移任何 stage。

    python scripts/curated_refpano.py --config configs/curated-photo70.json --plan
    python scripts/curated_refpano.py --config configs/curated-photo70.json --plan --select 501
    python scripts/validate_pipeline_contract.py --config configs/curated-photo70.pipeline-contract.json --select 501
    python -m unittest discover -s tests -p 'test_*.py' -v

本版 T2P `--run` 僅在未來另獲 GPU 授權、備妥原生環境／本機模型 cache 後使用，操作方式見 [CURATED-PHOTO70.zh-TW.md](CURATED-PHOTO70.zh-TW.md)。pipeline validator 不提供 `--run`、`--output_dir` 或任何虛構 native flags。輸出 `argv_reference_only` 是 native CLI 對照，不是可直接串接的排程；其中 `prepare` 步驟仍須未來薄 adapter 實作。T2P 實際以 resident API 批次執行，而不是逐景啟動該 reference command。

## 階段命名依據

先追 fork base `88561f50aecbe5407d55e222cbe9a34ef1bbcc57` 的 `run.sh:11–65`、各 native 函數／parser，再編號。run.sh 原註解重複 step-3，不能直接當 schema。本契約依有效操作分成9階段，SR選項在配置中明列；render360與zigzag同樣依賴GS，彼此沒有順序依賴。`scripts/curated_two.py:22` 的既有 OPS 亦有這些操作（另含驗證），但該 runner 硬鎖舊兩景；本次不改、不呼叫它承接新tree。

下表 `S1` 至 `S9` 是同一 `index_xxxx` 下相應 stage 目錄，並非實際路徑中的額外層級。`L=0..N-1` 為 autolayering 偵測的 N 個 inpaint layers；`K=0..N` 為 traindata 的 N+1 個 layers（含原 panorama）；`F=0..23`。未偵測到 layer 不得捏造。`writes` 代表 native 新產物／目錄，`prepare` 複製的完整前階段樹亦保留在該stage內。

| stage 目錄 | 來源／必要讀取 | native 寫入（相對該stage） | 已有 CLI／仍需的 adapter |
|---|---|---|---|
| stage_1_t2p | metadata 的 nested photorealistic.prompt，逐字不包裝；source index／scene_type留identity | rgb.png（2048×1024 PNG） | gen_refpano --save_dir S1 --prompt 原文 --lora_path 路徑 --seed 16806。已由 curated_refpano.load_models/run_sample 批次支援；模型／LoRA各載一次、逐筆新 generator |
| stage_2_panodepth | S1/rgb.png | layering/{rgb.png,depth.npy,depth.png,depth_rgb.png,pcd_rgb.ply} | gen_panodepth --save_dir S2 --input_path S1/rgb.png --depth_model DepthAnythingv2。native 支援分離input/output；未來只需調度 |
| stage_3_autolayering | 把 S2/layering 複製到 S3/layering；實際 autolayering 主要讀rgb.png，自行再估depth，不讀S2的depth.npy | layering/depth_pred.png、layering/layerL/layerL_mask.png、layerL_mask_smooth.png；debug=true另有panoptic與overlay圖 | gen_autolayering --input_dir S3 --scene_type 來源場景。它硬接 /layering 並原地寫mask；**需未來copytree adapter** |
| stage_4_layerdata | 複製 S3/layering 到 S4/layering；rgb.png、各layer mask，反向逐層讀前一張inpaint | layering/layerL/layerL_{inpaint.png,lama.png,effective_prompt.txt,mask_smooth.png}；非最外inpaint layer另有mask_new／mask_smooth_new／maskedimg_color | gen_layerdata --base_dir S4/layering --lora_path 路徑 --seed 16806 --strength 0.6 --maxsize 2048。原地修改mask、生成圖；**需未來copytree adapter** |
| stage_5_sr | 複製 S4/layering 到 S5/layering；rgb.png與每層inpaint.png，連mask全保留供後段用 | layering/rgb_sr.png、layering/layerL/layerL_inpaint_sr.png；各輸入檔附 .pasd-prompt.json | pasd/run_layers_pasd --inputs_dir S5/layering --upscale 2 --control_type realisr --high_level_info caption。無獨立output flag，**需未來copytree adapter** |
| stage_6_traindata | S5/layering/rgb_sr.png、layerL_inpaint_sr.png；最後inpaint層原mask，其餘mask_new及相應smooth mask | traindata/pano_depth_layerK.png、pano_depth_layer_rgbK.png；traindata/layerK/{pcd_rgb_layerK.ply,pcd_mask_layerK.ply,pano_depth_aligned_K.png,pano_RGBdepth_aligned_K.png,pano_RGBdepth_aligned_light_K.png,frames/rgb_F.png,frames/transform_matrix_F.npy} | gen_traindata --save_dir S6 --layerpano_dir S5/layering --depth_model DepthAnythingv2 --sr。input與output已分離；未來只需調度，必須明傳save_dir，不依賴None fallback |
| stage_7_gs | S6/traindata/layerK 的RGB/mask PLY與24張frames／poses | scene/gsplat_layerK.ply、scene/data/perspective_imgs/；可用時TensorBoard events在scene | run_layerpano --input_dir S6 --save_dir S7 --outlier_thresh 4。內部create追加traindata，wrapper追加scene；未來只需調度 |
| stage_8_render360 | 將 S7/scene/gsplat_layer*.ply 複製到 S8/scene；native從同一save_dir載PLY | scene/renders_0deg.mp4、scene/depths_0deg.mp4 | python -m rendering.render_video_360 --save_dir S8/scene --elevation 0。native無獨立input/output，**需未來copy_glob adapter** |
| stage_9_renderzigzag | 同樣複製 S7/scene/gsplat_layer*.ply 到 S9/scene | scene/renders_zigzag.mp4、scene/depths_zigzag.mp4 | python -m rendering.render_video_zigzag --save_dir S9/scene。**需未來copy_glob adapter**；不依賴S8 |

## 實際 source anchors／相對依賴

- `gen_panodepth.py:75–96,107–114`：單景時 native basename=layering。`utils/depth_alignment.py:597–605,689–719` 在傳入save_dir下建立／使用並刪除暫存 `depth_align/`；所以S2與S6各自擁有暫存，不共用更早stage。zoedepth分支另寫 `erp_dispmap_blend_save.npy`，預設DepthAnythingv2不寫此檔。
- `gen_autolayering.py:71–84,234–261`：input_dir後硬加layering，mask及debug圖都寫此樹；scene_type不能一律indoor。
- `gen_layerdata.py:92–96,130–236`：base_dir是原地working tree，從N-1往0做inpaint；最外inpaint層無mask_new，其餘層有。effective_prompt是LLaVA對當前lama圖重caption，不是原T2P caption；不能宣稱原文直通所有後段。
- `pasd/run_layers_pasd.py:239–269,319–334,340–369`：layer圖加原rgb依序SR，prompt以caption模型生成並寫sidecar；本契約用realisr，非grayscale。
- `gen_traindata.py:39–69,179–248,269–305,330–344`：保留layering的完整mask basename；SR開關決定rgb_sr／inpaint_sr或non-SR讀取。root雖有CLI參數，但此有效路徑以save_dir建立traindata，不把root誤當output override。
- `run_layerpano.py:22–38` 與 `LayerPano.py:119–150,418–453`：input_dir後再接traindata；依每層RGB與mask點雲、frames建立scene。`scene/gsplat_layerK.ply` 是漸進累積GS檔，保留每層，不只挑一檔交付。訓練迭代3001／2001為內部設定，CLI沒有--iterations，這裡不發明。
- `rendering/render_video_360.py:144–160,239–241`／`render_video_zigzag.py:149–186,252–254`：save_dir同時是PLY讀取與影片寫出位置；因此不可直接把stage7 scene設為save_dir再宣稱影片在render stage。需copy而非把整個scene symlink到前階段（那會回寫S7）。唯讀PLY symlink可另評估，本契約明定copy。原生以字串排序選最後gsplat_layer檔；不是數字最大層的保證，多於9層時須另核查，不在此偷改render邏輯。zigzag亦有save_dir含single時改用layer0的原生分支；正式output_root避免此字串或另做adapter驗證。

這些copy/dispatch僅為未來adapter計畫。現在沒有實作跨stage複製、stage2–9 manifest/resume或GPU orchestration。native CLI本身不提供本runner的嚴格no-overwrite；未來adapter要先驗上游hash與目標不存在，做stage-local副本，再調度、驗產物、記錄來源，不能把參考argv直接當安全full runner。

## 範例 tree（不是已生成的結果）

    <output_root>/
      LayerPano3D/
        manifest.json                 # T2P schema=2 identity＋completed
        .batch.lock                   # 僅本方法這一批T2P
        photorealistic/
          index_0000/
            stage_1_t2p/rgb.png
            stage_2_panodepth/layering/{rgb.png,depth.npy,depth.png,...}
            stage_3_autolayering/layering/layer0/layer0_mask.png
            stage_4_layerdata/layering/layer0/layer0_inpaint.png
            stage_5_sr/layering/{rgb_sr.png,layer0/layer0_inpaint_sr.png,...}
            stage_6_traindata/traindata/layer0/{pcd_rgb_layer0.ply,frames/...}
            stage_7_gs/scene/{gsplat_layer0.ply,gsplat_layer1.ply,...}
            stage_8_render360/scene/{gsplat_layer0.ply,...,renders_0deg.mp4,depths_0deg.mp4}
            stage_9_renderzigzag/scene/{gsplat_layer0.ply,...,renders_zigzag.mp4,depths_zigzag.mp4}
          index_0501/
            stage_1_t2p/rgb.png
            ...同樣stage命名，scene_type=outdoor僅在metadata／identity
      OtherMethod/                    # 不受本方法manifest／lock管理

沒有在sample與stage之間新增run/batch/work層。保留stage內的layering、traindata、scene是必要native working basename，不是跨stage共用可寫資料。複製副本會佔額外磁碟，換來每stage清楚ownership與前階段不可變；本次沒有複製或重整任何既有研究資產。

## JSON schema／defaults 與可攜限制

- T2P config精確欄位：schema=2、layout=GEN-OUTPUT-001/v1、generation_method=LayerPano3D、metadata/output_root/lora_path非空字串、source_sha256（來源實際驗hash）、expected_count正整數、seed合法非bool整數、settings固定native字典。source index限0–9999且不可重複。未知／缺漏欄位拒絕。
- metadata/output_root/lora相對config所在目錄；目前metadata相對路徑是本機已存在來源的示例，移機須調整。pipeline的t2p_config也相對pipeline JSON，不相對cwd。native subprocess將來必須以repo root為cwd，因checkpoint paths與若干原生import依賴該cwd；本validator只解路徑，未證明GPU環境可用。
- pipeline schema=1精確欄位：schema/status/layout/t2p_config/phase1_stages/defaults/stages。每stage精確欄位id/entrypoint/depends_on/reads/prepare/native_args/writes/adapter；read={stage,path}，prepare={stage,path,to,mode}，mode為copytree或copy_glob。所有stage相對檔案禁止絕對路徑／..／反斜線；圖層數在runtime才知道，writes保留{L}/{K}/{F}符號，不假裝已存在。
- validator核對9個audited stage/entrypoint、有向依賴只能指向前stage、reads有對應dependency、原地writer須prepare、關鍵path/scene_type/identity參數不可指回前stage。以AST讀真正argparse flags、型別、choices並驗所有解析後參數；tests亦直接抽取真parser.add_argument，實際parse每筆reference argv。這是有界的v1契約驗證，不是通用workflow框架，也不檢查runtime圖檔是否存在。
- shared defaults：depth_model=DepthAnythingv2，sr=true，elevation字串0，cwd=repo_root，adapter_policy=copy_inputs_to_new_stage_never_mutate_previous。這版只驗**SR enabled**分支，sr=false會拒絕，避免把無SR產物誤接`--sr`。原生無SR路徑確實支援：略過S5，S6改讀S4/layering且不傳--sr；啟用它須更新依賴／reads／關鍵path約束與測試，不僅翻bool。
- PASD只覆寫run.sh所需upscale2並明示realisr／caption；其餘保持native parser defaults：fp16、20steps、guidance9、process_size768、personalized/light/LCM=false、seed=None。模型checkpoint與CoCa等來源仍由native loader處理，config不是cache manifest。T2P／layerdata用16806不代表後段全部確定性：traindata CLI沒有--seed（constructor有seed，但native CLI未接出、預設time.time）；GS亦無seed flag。本次不冒稱full pipeline可重現，未加入不存在的flag。
- root manifest只對T2P負責。同方法不同batch使用另一個output_root；預設相對外部root是範例，不指定任何主機絕對路徑。config留repo，identity留method manifest；若未來加config snapshot／log，放method-local technical範圍，不能放共用root或sample/stage中間。第一輪不得預先塞log進尚無manifest的method dir，否則嚴格orphan gate會拒絕。

## 驗證界線

本機CPU使用真70景metadata做plan70／select501、35+35與逐字caption核對；fake fixture執行原生T2P loader／run_sample，驗模型／LoRA各一次、新generator、native參數、PNG／manifest／resume與破損拒絕。pipeline只驗source AST／CLI／依賴／路徑／invalid configs；沒有真模型、GPU forward、SR、GS、PLY或影片生成，更不是視覺品質驗收。
