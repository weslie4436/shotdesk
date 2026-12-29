/* 整套工具的共同規則表。前端直接讀，家用主機（home/core.py）也讀這一份，不要在別的地方再寫一次。
   等號後面必須是純 JSON：不能寫註解、不能有多的逗號，不然 Python 那邊讀不到。 */
window.SD_RULES = {
  "version": 1,
  "limits": {
    "fps": 24, "min_frames": 124, "max_frames": 362, "tail_frames": 22,
    "cut_min": 3, "cut_max": 5, "max_tries": 3, "takes": 2, "max_refs": 9
  },
  "sizes": { "9:16": [480, 864], "16:9": [864, 480] },
  "guess_minutes": { "video": 8, "preview": 3, "still": 1.5, "voice": 0.3 },

  "states": [
    { "key": "short", "label": "缺料", "hint": "還少東西，生不了" },
    { "key": "ready", "label": "待生", "hint": "料齊了，可以排進今晚" },
    { "key": "running", "label": "生成中", "hint": "排隊中或正在跑" },
    { "key": "review", "label": "待挑", "hint": "有新的 take 等你看" },
    { "key": "pass", "label": "通過", "hint": "選定了" },
    { "key": "fail", "label": "失敗", "hint": "這輪都不行，可以重跑" },
    { "key": "stuck", "label": "卡關", "hint": "同樣的設定已經跑滿次數，要先改東西再跑" }
  ],

  "fails": [
    { "key": "face", "label": "臉漂移", "fix": "先換一張臉更清楚的首幀，或改用「參考圖」拍法多給臉部參考。修好再跑。" },
    { "key": "age", "label": "年齡感跑掉", "fix": "檢查首幀本身的年齡感對不對；提示詞只寫實際歲數，不要寫「成熟」「年輕」這類字。" },
    { "key": "body", "label": "身體比例漂移", "fix": "首尾幀的身高和肩寬要先對過；鏡頭拉近或縮短這個 cut 通常有用。" },
    { "key": "hand", "label": "手部錯誤", "fix": "讓手的動作在首幀就已經開始，或把手移到桌面下、畫面外，再剪一個手部特寫。" },
    { "key": "cloth", "label": "衣物狀態錯誤", "fix": "首尾幀各放一種衣物狀態；中間變化太大就拆成兩個 cut，用剪接藏掉。" },
    { "key": "scene", "label": "背景漂移", "fix": "改用同一個機位的空景圖當參考；鏡頭設成不動。" },
    { "key": "text", "label": "文字亂碼", "fix": "不用重跑。把那塊螢幕或紙張留白，後製貼上正確的字。" },
    { "key": "lips", "label": "嘴型不同步", "fix": "先確認聲音有鎖住。還是不行就換「參考圖」拍法，或拍側面、背面、聽的人的反應。" },
    { "key": "motion", "label": "動作不連續", "fix": "檢查前一個 cut 的尾幀和這個 cut 的首幀是不是同一張；動作太大就縮短。" },
    { "key": "clean", "label": "太漂亮太乾淨", "fix": "回頭換首幀：加雜物、不置中、手機夜拍的噪點和過曝。提示詞拿掉所有美化的形容詞。" }
  ],

  "kinds": [
    { "key": "say", "label": "對白" },
    { "key": "breath", "label": "呼吸" },
    { "key": "fx", "label": "音效" },
    { "key": "room", "label": "環境" }
  ],
  "how": [
    { "key": "anchor", "label": "播報", "rate": 5.0, "words": ["播報", "主播腔", "字正腔圓"], "en": "a composed professional news-anchor delivery" },
    { "key": "chat", "label": "講話", "rate": 4.6, "words": ["聊天", "平常", "講話"], "en": "a natural conversational voice" },
    { "key": "whisper", "label": "氣音", "rate": 3.9, "words": ["氣音", "小聲", "悄悄", "低聲", "壓低"], "en": "a hushed, breathy whisper" },
    { "key": "tired", "label": "疲累", "rate": 3.8, "words": ["累", "疲", "沒力", "有氣無力"], "en": "a low, tired voice at a slow pace" },
    { "key": "pant", "label": "喘", "rate": 3.6, "words": ["喘", "上氣不接下氣"], "en": "a slightly out-of-breath voice" },
    { "key": "forced", "label": "強裝鎮定", "rate": 4.7, "words": ["強裝", "硬撐", "僵", "鎮定"], "en": "a professional voice that is slightly too controlled" },
    { "key": "rush", "label": "急", "rate": 5.6, "words": ["急", "趕", "快快"], "en": "a hurried voice" }
  ],
  "face": [
    { "key": "cam", "label": "對鏡頭", "pan": 0, "cut": 16000, "wet": 0.04, "gain": 1 },
    { "key": "left", "label": "轉頭向左", "pan": -0.45, "cut": 5200, "wet": 0.14, "gain": 0.8 },
    { "key": "right", "label": "轉頭向右", "pan": 0.45, "cut": 5200, "wet": 0.14, "gain": 0.8 },
    { "key": "down", "label": "低著頭", "pan": 0, "cut": 7000, "wet": 0.08, "gain": 0.85 },
    { "key": "away", "label": "背對鏡頭", "pan": 0, "cut": 2600, "wet": 0.24, "gain": 0.62 },
    { "key": "offl", "label": "畫面外左邊", "pan": -0.75, "cut": 3800, "wet": 0.3, "gain": 0.6 },
    { "key": "offr", "label": "畫面外右邊", "pan": 0.75, "cut": 3800, "wet": 0.3, "gain": 0.6 }
  ],

  "moves": [
    { "key": "still", "label": "不動", "en": "The camera holds a static shot." },
    { "key": "hand", "label": "手持", "en": "The camera is a handheld phone and shakes slightly." },
    { "key": "in", "label": "慢慢靠近", "en": "The camera pushes in with small amplitude at slow speed." },
    { "key": "follow", "label": "跟著人", "en": "The camera follows the subject handheld." }
  ],
  "links": [
    { "key": "none", "label": "不接", "hint": "自己的首幀，跟前一個 cut 沒關係" },
    { "key": "still", "label": "接前一張尾幀", "hint": "首幀直接用前一個 cut 的尾幀靜圖。整夜可以一起跑，不用等。" },
    { "key": "take", "label": "接實際最後一格", "hint": "用前一個 cut 通過的那支影片的最後一格。要等前一個通過才能跑。" },
    { "key": "motion", "label": "接最後 0.9 秒", "hint": "連動作一起接，不只一格。要等前一個通過。效果待驗證第 5 層實測。" }
  ],
  "routes": [
    { "key": "fl", "label": "首尾幀", "hint": "主線。只看首幀和尾幀，不吃其他參考圖。", "model": "fl2va" },
    { "key": "ref", "label": "參考圖", "hint": "看臉、全身、表情、空場景，不釘首尾幀。對嘴比較有機會。", "model": "ref2va" },
    { "key": "both", "label": "參考圖＋首尾幀", "hint": "兩種都給。引擎收得下，效果待實測。", "model": "ref2va" }
  ],
  "refs": [
    { "key": "face", "label": "臉" },
    { "key": "body", "label": "全身" },
    { "key": "expr", "label": "表情" },
    { "key": "plate", "label": "空場景" }
  ],

  "views": [
    { "key": "anchor_face", "label": "臉錨點", "group": "錨點", "words": ["臉錨", "核准臉", "anchor_face", "face_anchor"] },
    { "key": "anchor_head", "label": "頭部錨點", "group": "錨點", "words": ["頭部錨", "頭錨", "anchor_head", "head_anchor"] },
    { "key": "view_front", "label": "全身正面", "group": "三視圖", "words": ["全身正", "三視正", "view_front", "body_front"] },
    { "key": "view_side", "label": "全身側面", "group": "三視圖", "words": ["全身側", "三視側", "view_side", "body_side"] },
    { "key": "view_back", "label": "全身背面", "group": "三視圖", "words": ["全身背", "三視背", "view_back", "body_back"] },
    { "key": "face_front", "label": "臉正面", "group": "臉部", "words": ["臉正", "face_front"] },
    { "key": "face_3q", "label": "臉斜側", "group": "臉部", "words": ["臉斜", "臉45", "臉四分之三", "face_3q", "face_45"] },
    { "key": "face_side", "label": "臉側面", "group": "臉部", "words": ["臉側", "face_side"] },
    { "key": "expr_1", "label": "表情 1", "group": "表情", "words": ["表情1", "expr_1", "expr1"] },
    { "key": "expr_2", "label": "表情 2", "group": "表情", "words": ["表情2", "expr_2", "expr2"] },
    { "key": "expr_3", "label": "表情 3", "group": "表情", "words": ["表情3", "expr_3", "expr3"] },
    { "key": "expr_4", "label": "表情 4", "group": "表情", "words": ["表情4", "expr_4", "expr4"] }
  ],
  "build": [
    { "key": "shoulder", "label": "肩寬", "low": "窄", "high": "寬" },
    { "key": "frame", "label": "骨架", "low": "細", "high": "粗" },
    { "key": "waist", "label": "腰", "low": "細", "high": "粗" },
    { "key": "hip", "label": "臀", "low": "窄", "high": "寬" },
    { "key": "legs", "label": "腿長", "low": "短", "high": "長" },
    { "key": "stoop", "label": "駝背", "low": "直", "high": "駝" }
  ]
};
