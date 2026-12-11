# A6000 65255216：後端環境與兩景接續手冊

此卡僅完成環境、權重與有界元件驗證／接續準備。沒有執行任何真實0000/0501後端生成，更沒有開70景。正式兩景須PM核准。所有路徑只對instance65255216有效；不代表S3063或其他主機。

## 隔離與建置

- Fork `https://github.com/Pierce-Su/LayerPano3D.git`；task branch `a6000-resume-65255216`，base `05d3bb50ce2dca90b50b49977a7dc48c3d3036db`。未push；不改master。
- `/workspace/layerpano3d-a6000/venv`：uv-managed CPython3.10.22、torch2.4.0+cu118、torchvision0.19.0+cu118、xformers0.0.27.post2、numpy1.26.3、diffusers0.32.0、transformers4.45.2、peft0.14.0。
- `/workspace/layerpano3d-a6000/native`：micromamba隔離C++依賴；nvcc11.8、cuda-cudart11.8、GCC/G++11.4、Ceres2.1.0/Eigen3.4、OpenCV C++4.8.1、Boost1.78、glog0.6、pybind11 2.13.6。Torch wheel與compiler同11.8，指定sm86。未碰system CUDA13.2、driver、template venv或服務。
- 每次fresh shell：`source /workspace/layerpano3d-a6000/env.sh`；`cd /workspace/LayerPano3D`。只有此shell生效，未修改共享.env。
- 確切已跑recipe：evidence root內 `bootstrap.sh`, `python-deps.sh`, `native-deps.sh`, `cudart-fix.sh`, `build-final.sh`；conda explicit export與pip freeze為交付manifest。重建應先用explicit建立native prefix，再uv Python3.10 venv、固定torch/vision/cu118、Python需求、xformers/SAM，再build-final。未在第二份乾淨prefix重新安裝驗證。
- 原requirements未盲用：移除inactive mmcv/natten、過舊setuptools；opencv Python固定4.10.0.84避免numpy2；timm保留0.4.12且真import；新增必要accelerate/Hub/ninja/pybind11等。實際freeze優先。
- 最小修補：CMake去除人名NumPy/pybind硬路徑、Linux確實find/link glog；setup從`LAYERPANO_NATIVE_PREFIX`找OpenCV；blending採package-qualified EigenSolvers；PASD `is_xformers_available()`漏括號修正；gen_layerdata明傳LoRA directory+weight_name以支援offline loader。未換rasterizer、未改solver數學或採sm120 patch。

## 真實驗證邊界

1. fresh imports及`pip check`、匹配nvcc編譯均實跑；root自訂四輸出Gaussian forward/backward，四項color/radii/depth/alpha、可見點、finite/nonzero梯度；不是Infusion同名rasterizer。
2. simple_knn128點對brute force mean3 squared nearest距離，maxabs8.34465e-7。
3. A6000 FP32/FP16/BF16 matmul；PASD真attention函數之xformers、SDPA三dtype forward/backward和fallback dispatch均實測。
4. NumPy→native→NumPy roundtrip、Eigen sparse solve、Ceres真LINE_SEARCH solver實跑。整數depth fixture MAE1→約0.00028634。CMake記錄含EigenSparse/SuiteSparse。不是全景depth品質證明。
5. 原生PASD loader真載SD1.5 text/VAE、full PASD UNet/ControlNet、fp16+xformers；128²/1step合成fixture經完整pipeline出圖，peak allocated3,405,300,224 bytes；CoCa實載GPU短caption decode。此為有界環境fixture，不是原生2048×4096 SR完成／畫質驗收，tiled VAE大圖分支尚未測。
6. FLUX-Fill native pipeline及panorama LoRA亦已CPU offline loader實載成功（不做diffusion、不對真場景出圖；safetensors/mmap載入不代表全模型GPU VRAM已驗證）。尚未實跑：FLUX-Fill/LoRA full-size inpainting、LLaVA/SAM/OneFormer/DepthAnything/Lama真場景推論、Infusion真場景、3DGS optimization或兩個native renderer。其weights有逐檔驗證不等於這些模型已生成成功。沒有前端FLUX.1-dev下載或T2P重跑。

### 必須保留的上游風險

額外ramp/fractional solver測試曾失敗：Ceres數值cost收斂但輸出MAE未改善，甚至無固定reference時出現尺度退化。追到`DepthmapStitcher::getColorSubpix`會`cvRound`量化double深度，且native default reference=-1未固定尺度；原solver另有reference診斷條件倒置。沒有為讓tests變綠而改原數學；整數fixture只證明native solver能真正解問題。正式pilot應先各做panodepth並人工檢視range/finite/overlay/接縫，不可直接自動開70。失敗日志保留`smoke-round1/`、`solver-constant.log`及本卡source調查資料。若場景失敗，應與PM定義另項solver修正研究，而非暗改模型流程。

## 必要權重與有效flags

只下載default後端實際用到項：DepthAnythingV2-L、SAM ViT-H、ControlNetLama、panorama LoRA、Infusion、OneFormer、LLaVA1.5-7B、FLUX.1-Fill-dev（不是T2P FLUX.1-dev）、SD1.5僅text/VAE/tokenizer/scheduler/feature_extractor、full PASD checkpoint100000 UNet+ControlNet、CoCa。未下載PASD-light、LCM、MajicMix、ResNet、替代depth或原生巨型FLUX重複single-file。

`weights-manifest.json`逐檔記repo/revision/path/bytes/expected/actual；Hub LFS用SHA256，小Git blob用帶header之SHA1。SAM官方URL全檔SHA與歷史獨立digest相同、zip每member CRC通過；不是冒稱官方完整SHA。Hub gated已由使用者登入，後續只做標準metadata/content操作，不輸出或封存token。權重與HF token不進git/evidence壓縮檔。

## 兩景I/O對接與全品質設定

Input method root：
`/workspace/inputs/layerpano3d-t_137e52b7/generation-output-t_137e52b7/LayerPano3D`
metadata：其上兩層之`curated_set/metadata.json`。

選0000與0501，不重新編號；原`manifest.identity.samples`逐字prompt、scene_type、seed16806、source原metadata hash、completed PNG SHA與2048×1024 decode都須通過。0000 indoor，0501依原manifest，不猜。只讀既有stage1，不重傳、不重編碼、不更caption。native layerdata內LLaVA產生layer描述是原方法本身，不覆寫stage1原caption。

`gen_panodepth --input_path ORIGINAL_STAGE1/rgb.png --save_dir NEW_PAYLOAD`會自行寫NEW_PAYLOAD/layering/rgb.png/depth.npy/depth.png，故不需先搬原圖。autolayering接NEW_PAYLOAD，而非layering本身。其後layerdata接layering；PASD接layering且upscale2；traindata接layering且必帶--sr；GS接root；render接root/scene。

順序與原生品質：
  panodepth：DepthAnythingv2，原2048×1024圖。
  autolayering：原scene_type、native OneFormer/KMeans/default masks；零layer停下覆核。
  layerdata：FLUX-Fill BF16+CPU offload、原LoRA、strength0.6、maxsize2048、seed16806；原50steps/guidance30/max_sequence512不改。
  PASD：full模型，FP16、xformers、upscale2、20steps、guidance9、conditioning1、caption CoCa、tile defaults不縮；預期4096×2048。為可重現另明設PASD seed16806（upstream run.sh沒傳seed，原default None），此差異提交PM。
  traindata：DepthAnythingv2、Infusion、--sr，native每層8方位×3 elevations＝24 views，含最外原圖層。
  GS：不縮點數/解析度/iteration；LayerPano原首layer3001、後續2001 iterations。
  render360：elevation0，及原zigzag，不跳過。

精確argv可用以下只讀plan取得（尚不執行）：
  source /workspace/layerpano3d-a6000/env.sh
  cd /workspace/LayerPano3D
  python scripts/a6000/native_pilot.py --input-method-root /workspace/inputs/layerpano3d-t_137e52b7/generation-output-t_137e52b7/LayerPano3D --index 0
  python scripts/a6000/native_pilot.py --input-method-root /workspace/inputs/layerpano3d-t_137e52b7/generation-output-t_137e52b7/LayerPano3D --index 501

PM核准plan內approval_identity後，才於同命令加`--execute --approved-identity EXACT_DIGEST --through panodepth`，兩景各自先止於depth QA。通過QA且PM核准續全程，原命令加`--through renderzigzag`；相同identity會verify completed stages後跳過，只從第一未完成stage重建全stage。不存在未核准自動執行或全70選項。

## Resume、記錄與保全

`native_pilot.py`是兩景限定pilot runner，不聲稱已實作/驗收全70 GEN-OUTPUT adapter。新root：`/workspace/outputs/layerpano3d-vvt-resume-65255216/LayerPano3D/photorealistic/index_xxxx/stage_N_NAME/`；每stage之payload維持native layer/traindata/scene樹，與舊declarative contract的平坦輸出不混稱相同。scene index層級仍保留GEN-OUTPUT分區。

每stage用新.partial-UUID，從前一已完成payload「真copy」接續（不hardlink，避免原生覆寫污染上stage），子程序exit0＋輸出驗證＋逐檔SHA receipt後原子rename為completed。保留失敗partial，不用檔案存在作成功依據，不以PLY當可續訓checkpoint；GS中斷會重做該stage，不冒稱iteration resume。completed內任何修改/新檔、原PNG/metadata/caption/code identity改變即拒絕，不載模型。scene flock避免同景雙寫；GPU busy guard阻止並行兩景；正式啟動應以唯一owner tracked job順序跑0000→0501。

每stage保留job PID/argv/cwd/started、stdout.log、exit.json、隔離prefix GNU time -v、每秒nvidia-smi memory/utilization CSV、receipt。原全品質兩景walltime/VRAM尚未量測，不能用128²fixture外推承諾；首景實測後再估第二景/70，peak用CSV GPU allocated與time RSS分開解讀。

本機300G overlay非自動持久volume：不得stop/recycle/destroy。每stage開始前以所有前stage payload檔案之max(logical bytes, allocated blocks)加總為copy預算，另保留stage growth allowance：panodepth/autolayering各8GiB、layerdata/SR各16GiB、traindata/GS各32GiB、兩render各8GiB；只有free−copy−growth≥100GiB才允許建立attempt/copy，copy後再次檢查free−growth≥100GiB才可啟動子程序。兩次數值各存space-precopy.json/space-prelaunch.json。這些是保守的啟動前admission預算，非full-size實測上限，也不保證執行中永遠維持100GiB（沒有during-stage硬額度或disk watcher）；stage可能超出預估，並行外部寫入也可能耗空間，須監測df並由owner處理。若撞disk guard先由PM安排已完成stage的外部byte/hash保全，禁止自動刪prune任何輸入/舊結果/cache。兩景完成後先按每stage receipt將全部PLY/native metadata/logs/final mp4保存至owner本機research新root並逐檔hash；確認人類已取回前不回收租機。HF cache可重下不代表outputs可丟。

Round2完成條件：traindata必須有layering層數+1（最外原圖層），連續layer索引，每層24張1024² RGB完整decode與24個finite4×4 rigid poses，兩份完整4096×2048頂點RGB/mask雲且座標相同；GS要求同樣層數、degree3全部欄位、非空且finite，非零quaternion；兩種render逐frame decode，360兩片各160張2048²、zigzag兩片各600張1024²。這些是內容／結構完整性，不是畫質驗收。20個新增CPU安全fixtures涵蓋缺層、缺frame/pose/cloud、壞PNG/shape/pose、partial與nonfinite PLY、壞video/錯frame數/尺寸、copy超過reserve盈餘與growth不足時無copy/模型啟動、copy後低空間不啟動模型。為避免造出大型假資產，training正例fixture明確縮為16px／4頂點，正式constants不變；video正例為真ffmpeg16px／3frame encode-decode，native160/600與尺寸routing另外檢驗。尚未跑真場景。

## 測試重跑

  source /workspace/layerpano3d-a6000/env.sh
  cd /workspace/LayerPano3D
  python scripts/a6000/run_tests.py
  python -m unittest discover -s scripts/a6000 -p 'test*pilot*.py' -v
  python scripts/a6000/pasd_fixture.py

最後一項是128²synthetic fixture，非兩景；full-size tiled PASD仍待正式pilot。所有fixture/test日志與exit位於evidence root，與真場景outputs分開。
