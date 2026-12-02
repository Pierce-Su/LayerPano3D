# curated photorealistic 70 景：常駐 T2P 批次入口（GEN-OUTPUT-001）

本版 config／manifest schema=2、layout=`GEN-OUTPUT-001/v1`；不接管 schema=1 舊 flat layout，不搬移舊結果。全 pipeline 的宣告式設定、native CLI 對照與未實作 adapter 邊界見 [PIPELINE-CONTRACT.zh-TW.md](PIPELINE-CONTRACT.zh-TW.md)。只有本 T2P runner 可執行，後續 stage 不自動啟動。

範圍只有原 caption → reference panorama（rgb.png）；不執行 depth、layering、SR、GS。本次僅本機 CPU fixture／plan 驗證，未驗證真模型 GPU forward 或視覺品質；沒有下載模型、SSH 或操作舊兩景／monitor。不得將此文件當成現在可以恢復 GPU 的授權。

## 為什麼只加薄入口

既有 `scripts/curated_two.py` 已有 refpano stage 常駐能力，但硬鎖 0000／0501、NFS 與完整流程 readiness/owner。新入口 `scripts/curated_refpano.py` 僅負責 metadata selection、config、manifest/resume，直接共用 `gen_refpano.load_models` 與 `run_sample`；不更動舊 runner 或模型程式。

## 設定與 CPU plan（已實跑）

在 repo 根目錄執行：

    python scripts/curated_refpano.py --config configs/curated-photo70.json --plan
    python scripts/curated_refpano.py --config configs/curated-photo70.json --plan --select 501
    python -m unittest discover -s tests -p test_curated_refpano.py -v

plan 使用 Python 標準庫，不 import torch／diffusers／transformers 或 native generator、不建立 output root、不查 GPU、不讀圖或載模型。輸出 JSON 包含完整 identity 與 selected 清單；`selected_count` 應為70或1。

`configs/curated-photo70.json`：

- `metadata` 以 config 相對路徑指向指定本機來源；移到其他機器只需調路徑，原檔不要改。
- `source_sha256` 鎖定 `9fb991ad7208445d59ceb7e540189345f401a06704737e633727bf1169a410b0`。
- `output_root` 範例為 config 相對 `../../../generation-output`，在 repo 外，不是已選定的主機絕對儲存位置；正式執行前指定可用新 root，禁止放在來源 assets 內或同步 Vault。plan 不建 root。實際方法區為 `<output_root>/LayerPano3D`，manifest/lock 只管理此方法的同一批70景；其他方法共用 output_root 不受影響。同方法另批請另選 output_root，不插入 sample/stage 中間層。
- `lora_path` 是完整本機檔案路徑，預設 `../checkpoints/pano_lora_720*1440_v1.safetensors`。星號是字面檔名，不做 shell glob。
- 所有相對路徑均相對 config 所在目錄，不是 shell cwd。把 config 下載到其他位置後應調整路徑。
- seed policy 是每筆相同固定16806、每筆新 CPU Generator；不以 loop 次序累加種子，不重抽候選。
- `expected_count=70`；按 index 數字遞增，只取 nested photorealistic，保留 index、variant、original_path、scene_type、prompt。絕不使用 top-level content 或 stylized prompt，也不改標點、重音、引號、歧義、加 wrapper 或拆方向。
- settings 必須與原生設定完全相同；不是供自由降畫質的介面。BF16 FLUX.1-dev＋pano LoRA、720×1440、50 steps、guidance7、blend_extend2、CPU offload、VAE tiling，最終2048×1024 PNG。

## 日後獲准且備妥環境／本機權重後的命令（本次未執行）

    python scripts/curated_refpano.py --config configs/curated-photo70.json --run --select 501
    python scripts/curated_refpano.py --config configs/curated-photo70.json --run

第一條只跑該 index，第二條會驗證後補齊其他未跑樣本。不是每筆啟動 gen_refpano subprocess；同一 Python process 在 loop 外載 pipe／LoRA 各一次，依序跑 pending captions。沒有 pending 時完全不 import 模型。

執行強制 HF_HUB_OFFLINE／TRANSFORMERS_OFFLINE，缺本機 LoRA 或 HF cache 應失敗，不自動下載。仍需原 fork 的完整 GPU 環境、CUDA 與既有本機權重；CPU 測試沒有證明這些成立。原 native loader 未固定 FLUX cache revision，此 config 也不替它虛構 revision；manifest 鎖定 native source、pipeline/runtime source hash 與本機 LoRA hash，但不宣稱已驗證整個 HF 模型 cache 的權重身份。

## manifest、resume 與失敗規則

每筆在 `<output_root>/LayerPano3D/photorealistic/index_xxxx/stage_1_t2p/rgb.png`，例如 index_0000、index_0501；scene_type 只存 metadata／manifest，不進路徑、不重編號。`<output_root>/LayerPano3D/manifest.json` 保存 schema/layout、source SHA、逐字 prompt／source identity、seed、native settings、程式 hash、本機 LoRA path/hash，以及 completed 的各 PNG SHA256（completed key 相對 method root）。同目錄 `.batch.lock` 是非阻塞批次鎖。檔案以 Pillow 完整解碼並驗 PNG／2048×1024，再原子更新 manifest；不在共用 output_root 放跨方法 manifest。config 為 repo 中的可攜設定，執行 identity 在 method manifest；目前無自動 log/config 副本，stdout 請由操作者在已核准的 method-local technical 位置留存，不寫到共用 root。

每次先驗全部已完成項，即使 --select 只選另一筆：

- 完整且 hash／identity 相同：no-op，保留第一張，不因不好看 reroll。
- 缺圖、整個 stage dir／sample dir 消失、hash 錯誤、不可解碼或尺寸錯誤：報錯，不當已完成，也不暗中再生；在模型匯入前驗證，manifest/PNG 不改寫。
- prompt／source／seed／settings／程式／LoRA identity 不同：拒絕續跑，請另立新 root。
- 無 manifest 卻有輸出、不完整／未記錄的 sample dir：拒絕接管或覆寫。
- 中斷可能留下 partial dir 或 manifest.tmp；保留供調查，不自動清除。需人工稽核後決定另立 root 或明確處理失敗檔，不提供自動破壞性修復。

manifest 是本地可稽核紀錄而非防惡意竄改簽章；若整個 root（包含 manifest）一起被刪除，就沒有本地紀錄可據以辨識舊 run。請保存／備份 root。若 manifest 還在而 sample dir 消失，本入口必定拒絕。

## CPU 驗收邊界

測試用不同 captions，注入 fake FluxPipeline／torch，實際執行未改動的 native load_models/run_sample，驗 from_pretrained=1、LoRA=1、generator 不共享隨機狀態、native 呼叫參數與 PNG 產物；另測 intact no-op、single selection 接續 full、缺目錄／壞圖／異 identity／partial 的拒絕行為。fake 圖明確只用於 CPU fixture，從未冒充模型產物。

真 metadata 測試核對70個 `(index, variant, original_path)` key 與 captions 逐字相等、35 indoor／35 outdoor。CLI 的 import trap 證明 plan 不 import 模型。這不是 GPU 相容性、全景接縫、美觀或完整3D的驗收。
