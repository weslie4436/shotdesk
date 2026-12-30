# 查過的事實和出處

查證日 2026-12-29。這些東西一個月就會變，要用之前先看日期。沒查到的寫「沒查到」，不要補猜。

## MiniMax H3 的授權（原文讀過）
出處：https://github.com/OpenVDN/vdn-minimax-h3/blob/main/licenses/MiniMax-H3-Community-License-Agreement.txt
- 不能用的地區：歐盟、英國、南韓、美國。台灣可以。
- 做出來的片也**不能在那些地區使用、散布或展示**。放上全世界看得到的平台，嚴格講會碰到這條。
- 不能拿做出來的東西去訓練別的 AI 模型，H3 自己和它的衍生除外。
- 不能拿來繞過（circumvent or bypass）它做的安全防護，用它改出來的版本和做出來的東西都算。條文裡沒有「拿掉」這兩個字，寫說明的時候不要多寫。原文 2026-12-30 從 https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE 讀的。
- 公開發表要標明是機器生成；不能冒充真人。
- 年營收超過 2,000 萬美元要另外申請。
- **兩邊講法不一樣**：ComfyUI 的文件說本機生成的東西要商用得買授權 https://comfy.org/minimax/license 。要賣錢之前先去問清楚。

## 速度（別人量的，864×480、5 秒）
| 機器 | 一支 | 把握 |
|---|---|---|
| 4070 Ti Super 16G＋64GB | 193 秒 | 單次實測 |
| 5060 Ti 16G，文章 A | 633 秒 | 二手 |
| 5060 Ti 16G，文章 B，加 EasyCache | 194 秒 | 二手 |
| 5060 Ti 16G＋32GB | 沒查到乾淨的實測 | 「試跑」會量 |

同一張卡差三倍，沒有人做過對照，不能拿來承諾時間。
出處：https://github.com/wildminder/awesome-minimax-H3 、https://smeltcore.com/recipes/minimax-h3-on-rtx-5060-ti-16-gb-two-published-runs-and-the-gap-between-them/

## 候補模型（都還沒在這台跑過）
| 名字 | 是什麼 | 大小 | 接進程式了嗎 |
|---|---|---|---|
| `minimax_h3_fl2v_turbo_8step` | lightx2v 做的加速外掛，ComfyUI 官方收錄 | 首尾幀、參考圖各 2 GB | 有，快速預覽的一種 |
| w6a8 小一號主模型 | ComfyUI 官方轉檔，比較省記憶體 | 16 GB | 有，代號 `small`。抓了之後試跑會兩種都量，換不換由他 |
| FastH3 8-step v2 | FastVideo 做的加速版主模型 | 22.1 GB | 還沒 |
| H3 Character Swap v1.5 | 把影片裡的人換成你的角色，作者說還在實驗 | 155 MB | 還沒 |
| HyperFlow H3 Flash | Video Rebirth 濃縮過的模型，6 步。要裝它自己的引擎外掛 | 首尾幀 16.0 GB、參考圖 16.4 GB | 有，快速預覽的另一種。作者只量過 24GB 以上的顯卡：4090 拍 5.2 秒、1344×768 約 153 秒 |
| Singularity V3 | 社群改的參考圖版，出自 DataifyResearch | 21 GB | 有，參考圖那個位子的代號 `alt` |
| `MiniMaxH3ContextWindows` | 引擎內建，一次生比較長 | 不用下載 | 還沒，第五層可以比 |
| H3-Anti-Burn-LoRA | 社群，接很多段時防止越接越焦 | 小 | 還沒 |

出處：https://huggingface.co/Comfy-Org/MiniMax-H3 、https://huggingface.co/FastVideo/FastVideo-FastH3-Comfy 、https://huggingface.co/akatz-ai/MiniMax-H3-Character-Swap-LoRA 、https://github.com/Video-Rebirth/hyperflow-h3-flash （數字在它的 `integrations/README.md`）、https://github.com/Video-Rebirth/ComfyUI-HyperFlow-Flash 、https://huggingface.co/DataifyResearch/Minimax-h3_Singularity_V3

清單只列查過來源、大小、接法的。清單上沒有的由他自己貼網址或檔名，程式看檔頭認得是哪一種就接，見 [models.md](models.md)。

## 靜圖
2026-12-30 查的，大小是要抓的檔全部加起來。五顆都接好了，代號就是「3 下載模型」要打的。

| 代號 | 模型 | 大小 | 步數 | 授權 | 要登入 |
|---|---|---|---|---|---|
| `klein4` | FLUX.2 klein 4B | 12.4 GB | 4 | Apache 2.0 | 不用 |
| `klein9` | FLUX.2 klein 9B | 18.4 GB | 4 | FLUX Non-Commercial，全文要登入才看得到，沒讀過 | 要 |
| `flux3` | FLUX 3 Image klein | 11.0 GB | 16 | FLUX Kommunity：年營收 500 萬美元以下可商用，放上網前要過濾或自己看過，第 4 條不能拿掉或繞過保護 | 要 |
| `qwen21` | Qwen-Image 2.1 Turbo | 17.4 GB | 8 | Qwen Research，只能研究、評估 | 不用 |
| `qwen25` | Qwen-Image-Edit 2511＋加速外掛 | 31.1 GB | 4 | Apache 2.0 | 不用 |

要跟影片同一個味道還有 MiniMax-H3-Image，它吃很多記憶體，授權也有同樣的地區限制，還沒接。
出處：https://huggingface.co/Comfy-Org/Flux-2-Klein-4B 、https://huggingface.co/black-forest-labs/FLUX.2-klein-9b-fp8 、https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy 、https://huggingface.co/Comfy-Org/Qwen-Image 、https://huggingface.co/Comfy-Org/Qwen-Image-Edit 、https://github.com/MiniMax-AI/MiniMax-H3-Image

## 角色 LoRA 的起始值（讀文件，沒訓練過）
- 靜圖版：在 `FLUX.2-klein-base-4B` 上訓。musubi-tuner 建議 lr 1e-4、dim 32、16 輪；ai-toolkit 建議 rank 16、lr 1e-4、500 到 4000 步。
- 影片版：musubi-tuner 的 H3 單張圖訓法，lr 3e-4、暖身 50 步、最多 500 步、dim 16，要開 `--blocks_to_swap 48`。16GB 顯卡跑不跑得動，沒查到。
- 出處：https://github.com/kohya-ss/musubi-tuner 、https://github.com/ostris/ai-toolkit

## 記憶體、Windows
- ROG B560-I 只有兩個插槽，升 64GB 是整組換掉。DDR4 32GB×2 大約 1 萬到 1.5 萬台幣。
- Windows 10 安全更新延到 2027-10（要登記）。NVIDIA 的 Win10 新功能驅動 2026-10 停，安全修補到 2029-10。
- CUDA 13 要 580 以上的驅動。
- 出處：https://www.bleepingcomputer.com/news/microsoft/microsoft-quietly-extends-free-windows-10-esu-support-to-october-2027/ 、https://www.guru3d.com/story/nvidia-ends-windows-10-game-ready-driver-support-in-october-2026/

## 雲端環境查資料的路
- X、Threads 的文章頁多半擋自動讀取。擋了就說看不到，不要用使用者的登入去繞。貼來的網址先拿掉後面的追蹤參數。
- GitHub 的 API 和「最新版」頁面，對沒加進來的專案會回 403。能走的是：`git clone`、`git ls-remote --tags`、`releases/download/<版本>/<檔名>`、`raw.githubusercontent.com`。
- Hugging Face 的檔案頁有檢查碼和精確大小，抓之前先記下來。
- 下載來的專案只讀、不執行它的腳本。
