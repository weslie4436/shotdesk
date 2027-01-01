/* 整套工具的共同規則表。前端直接讀，家用主機（home/core.py）也讀這一份，不要在別的地方再寫一次。
   等號後面必須是純 JSON：不能寫註解、不能有多的逗號，不然 Python 那邊讀不到。 */
window.SD_RULES = {
  "version": 1,
  "limits": {
    "fps": 24, "min_frames": 124, "max_frames": 362, "tail_frames": 22,
    "cut_min": 3, "cut_max": 5, "max_refs": 9
  },
  "tune": { "takes": 2, "tries": 3, "again": true, "cache": true, "steps": 20, "mend": "all", "auto": true },
  "taste": [
    "固定鏡位：機器架好就不動，事情自己走進畫面。",
    "人在做普通的日常事，做到一半，有人突然衝進來。",
    "手持側拍：像旁邊的人拿手機拍的，有一點晃，人不放在正中間。",
    "路人擋鏡：前面偶爾有人走過，或有東西擋到鏡頭一角。",
    "自然、不完美：會卡詞、會停頓、會沒接到話，手上還有別的事，桌上有雜物。",
    "場景裡少放布（窗簾、毯子、掛著的衣服），氣氛靠光、聲音和雜物。",
    "太乾淨、太漂亮、像廣告，就算失敗。"
  ],
  "sizes": { "9:16": [480, 864], "16:9": [864, 480] },
  "files": {
    "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
    "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/wave": ".wav", "audio/mpeg": ".mp3", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "audio/m4a": ".m4a", "audio/aac": ".aac", "audio/webm": ".webm", "audio/ogg": ".ogg",
    "video/mp4": ".mp4", "video/quicktime": ".mov", "video/x-m4v": ".m4v", "video/webm": ".mkv", "video/x-matroska": ".mkv", "video/x-motion-jpeg": ".mjpg"
  },
  "guess_minutes": { "video": 8, "preview": 3, "still": 1.5, "rough": 0.5, "voice": 0.3 },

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
    { "key": "hand", "label": "手部錯誤", "fix": "讓手的動作在首幀就已經開始，或把手移到畫面外，再剪一個手部特寫。" },
    { "key": "cloth", "label": "衣物狀態錯誤", "fix": "首尾幀各放一種衣物狀態；中間變化太大就拆成兩個 cut，用剪接藏掉。" },
    { "key": "scene", "label": "背景漂移", "fix": "改用同一個機位的空景圖當參考；鏡頭設成不動。" },
    { "key": "text", "label": "文字亂碼", "fix": "不用重跑。把那塊螢幕或紙張留白，後製貼上正確的字。" },
    { "key": "lips", "label": "嘴型不同步", "fix": "先確認聲音有鎖住。還是不行就換「參考圖」拍法，或拍側面、背面、聽的人的反應。" },
    { "key": "motion", "label": "動作不連續", "fix": "檢查前一個 cut 的尾幀和這個 cut 的首幀是不是同一張；動作太大就縮短。" },
    { "key": "clean", "label": "太漂亮太乾淨", "fix": "回頭換首幀：加雜物、不置中、手機夜拍的噪點和過曝。提示詞拿掉所有美化的形容詞。" },
    { "key": "shade", "label": "影子被畫成物體", "fix": "換一顆大一點的模型再出這張首幀。同一顆模型換姿勢還會再犯，逐張修沒有用。急著用就換一張沒有硬影子的參考圖。" }
  ],

  "kinds": [
    { "key": "say", "label": "對白" },
    { "key": "breath", "label": "呼吸" },
    { "key": "fx", "label": "音效" },
    { "key": "room", "label": "環境" }
  ],
  "beds": [
    { "key": "ac", "label": "冷氣", "curve": [-30, -28, -26, -25, -25, -26, -26, -26, -26, -26, -27, -29, -31, -33, -36, -38, -41, -44, -47, -51, -54, -58, -63, -67, -70, -74], "hum": [[120, -7], [240, -7], [360, -12]], "sway": [0.5, 4] },
    { "key": "fan", "label": "電風扇", "curve": [-28, -27, -26, -25, -26, -27, -28, -31, -32, -31, -31, -29, -30, -33, -35, -38, -42, -44, -46, -48, -50, -54, -59, -63, -67, -70], "hum": [[120, -8], [220, -5], [440, -11]], "sway": [0.9, 1.2] },
    { "key": "vent", "label": "抽風機", "curve": [-39, -37, -34, -30, -27, -26, -26, -29, -30, -29, -29, -30, -31, -34, -38, -40, -41, -40, -43, -47, -51, -56, -61, -66, -72, -75], "hum": [[120, 0], [240, -2], [480, -6], [660, -12]], "sway": [0.6, 2] },
    { "key": "fridge", "label": "冰箱、飲料櫃", "curve": [-22, -20, -18, -17, -17, -19, -19, -20, -22, -24, -27, -30, -33, -36, -40, -44, -47, -50, -51, -52, -54, -58, -62, -65, -68, -70], "hum": [[60, 4], [120, 2], [240, -3], [360, -8]], "sway": [0.5, 3] },
    { "key": "rain", "label": "外面在下雨", "curve": [-36, -34, -33, -32, -31, -30, -29, -27, -28, -30, -31, -32, -32, -33, -35, -38, -41, -43, -44, -45, -46, -49, -54, -59, -62, -63], "hum": [], "sway": [1.2, 3] },
    { "key": "road", "label": "外面的車聲", "curve": [-35, -33, -31, -31, -31, -30, -29, -28, -29, -30, -31, -31, -31, -31, -33, -36, -40, -45, -50, -55, -61, -66, -72, -77, -81, -83], "hum": [], "sway": [2.5, 3.5] }
  ],
  "bed_at": { "SET11": "fan", "SET12": "vent", "SET51": "fridge", "SET61": "fan", "SET71": "fridge" },
  "bed_db": -52,
  "how": [
    { "key": "anchor", "label": "播報", "rate": 5.0, "words": ["播報", "主播腔", "字正腔圓"], "en": "a composed professional news-anchor delivery", "db": -22, "read": "各位觀眾晚安，歡迎收看晚間新聞。今天北部整天都有雨，出門記得帶把傘。", "act": { "tag": "", "say": "Speak like a composed television news anchor, clear and steady.", "cfg": 1 } },
    { "key": "chat", "label": "講話", "rate": 4.6, "words": ["聊天", "平常", "講話"], "en": "a natural conversational voice", "db": -23, "read": "欸，你等一下要不要順便買便當？我想吃雞腿的，飯少一點就好。", "act": { "tag": "", "say": "Speak casually, like talking to a colleague right next to you.", "cfg": 1.5 } },
    { "key": "whisper", "label": "氣音", "rate": 3.9, "words": ["氣音", "小聲", "悄悄", "低聲", "壓低"], "en": "a hushed, breathy whisper", "db": -31, "read": "小聲一點，前面還在錄。你的麥克風沒關，等一下我幫你弄。", "act": { "tag": "(whispering)", "say": "Speak in a breathy, hushed whisper.", "cfg": 3 } },
    { "key": "tired", "label": "疲累", "rate": 3.8, "words": ["累", "疲", "沒力", "有氣無力"], "en": "a low, tired voice at a slow pace", "db": -26, "read": "今天真的好累，我坐一下再走。你們先回去，門我來關就好。", "act": { "tag": "", "say": "Tired and low on energy, speaking slowly after a long day.", "cfg": 2.5 } },
    { "key": "pant", "label": "喘", "rate": 3.6, "words": ["喘", "上氣不接下氣"], "en": "a slightly out-of-breath voice", "db": -25, "read": "等一下，讓我喘一口氣。電梯壞掉了，我從一樓跑上來的。", "act": { "tag": "(breathing heavily)", "say": "Out of breath after running, panting between words.", "cfg": 3 } },
    { "key": "forced", "label": "強裝鎮定", "rate": 4.7, "words": ["強裝", "硬撐", "僵", "鎮定"], "en": "a professional voice that is slightly too controlled", "db": -22, "read": "沒有問題，我們繼續看下一則。剛剛的畫面，請各位不要在意。", "act": { "tag": "", "say": "A news anchor trying hard to stay professional while holding back a nervous laugh.", "cfg": 2 } },
    { "key": "rush", "label": "急", "rate": 5.6, "words": ["急", "趕", "快快", "慌"], "en": "a hurried voice", "db": -21, "read": "快一點快一點，還有三十秒就要開播了，稿子在哪裡？", "act": { "tag": "", "say": "In a hurry, urgent and fast.", "cfg": 2 } },
    { "key": "stray", "label": "播報但分神", "scene": true, "group": "情境", "base": "anchor", "rate": 3.8, "words": ["分神", "分心", "干擾"], "en": "a professional news delivery with small hesitations and stumbles, as if something nearby keeps pulling attention away", "db": -22, "hint": "照唸就聽得出來。想讓它真的卡一下，把結巴寫進台詞，例：這次停水影響三……三萬戶。", "act": { "tag": "", "say": "A professional news anchor reading the news live while someone off camera keeps distracting her. She stays composed and keeps reading, but her voice gives it away: small hesitations, a short pause in the middle of a phrase, a slight tightness, then she steadies herself and carries on.", "him": "A professional news anchor reading the news live while someone off camera keeps distracting him. He stays composed and keeps reading, but his voice gives it away: small hesitations, a short pause in the middle of a phrase, a slight tightness, then he steadies himself and carries on.", "cfg": 2.5 } },
    { "key": "polite", "label": "尷尬客套", "scene": true, "group": "情境", "base": "chat", "rate": 2.7, "words": ["客套", "尷尬", "寒暄", "應酬", "陪笑", "苦笑", "乾笑"], "en": "an awkward, overly polite voice, smiling through an uncomfortable moment", "db": -23, "hint": "乾笑要寫進台詞，它才會笑，例：啊，哈哈，真的喔？那……改天再約。這種語氣容易太平，多唸幾個版本來挑。", "act": { "tag": "", "say": "Awkward but polite small talk. A forced, embarrassed little laugh, a smiling voice pitched a bit too high, searching for words, trying to end the conversation without being rude.", "cfg": 2.5 } },
    { "key": "threat", "label": "輕聲威脅", "scene": true, "group": "情境", "base": "chat", "rate": 4.0, "words": ["威脅", "恐嚇"], "en": "a very quiet, slow, cold voice, completely in control", "db": -27, "hint": "話短一點，中間用……停一下，比較有壓力。", "act": { "tag": "", "say": "A quiet, cold threat. Speaks very softly, slowly and calmly in a low voice, close to the listener's ear, completely in control, no shouting.", "cfg": 3 } },
    { "key": "jolt", "label": "按摩椅上", "scene": true, "group": "情境", "base": "chat", "rate": 3.9, "words": ["按摩椅", "顛簸"], "en": "a serious voice that shakes and gets cut off by the vibration of the chair", "db": -23, "shake": 1, "hint": "唸完會自動加上椅子的震動。想卡得更明顯，把結巴寫進台詞，例：那份合……合約。", "act": { "tag": "", "say": "On the phone about serious business while sitting in a strong massage chair. The voice shakes and wobbles with the vibration and gets cut off as the rollers push against the back, but the tone stays serious.", "cfg": 2.5 } },
    { "key": "ache", "label": "忍痛裝沒事", "scene": true, "group": "情境", "base": "chat", "rate": 3.4, "words": ["忍痛", "忍著痛", "肚子痛", "胃痛", "頭痛", "痛苦"], "en": "a normal polite tone that is tight and strained, short of breath, hiding pain", "db": -25, "hint": "句子拆短，中間用……停一下。例：你們先去吃……我把稿子看完，就過去。", "act": { "tag": "", "say": "In bad stomach pain but hiding it from the people nearby. Forces a normal polite tone, but the voice is tight and strained, short of breath, holding back a groan, with small catches between phrases.", "cfg": 2 } },
    { "key": "sneer", "label": "冷笑", "scene": true, "group": "情緒", "base": "chat", "rate": 3.9, "words": ["冷笑", "嘲諷", "諷刺", "嘲笑", "反諷", "譏", "酸溜溜", "挖苦", "不屑", "嗤"], "en": "a mocking, sarcastic voice, with a cold half-smile", "db": -23, "act": { "tag": "", "say": "Mocking and sarcastic, with a cold little scoff first, dragging out certain words, a smirk in the voice.", "cfg": 2.5 } },
    { "key": "angry", "label": "生氣", "scene": true, "group": "情緒", "base": "chat", "rate": 5.6, "words": ["生氣", "憤怒", "發火", "火大", "發怒", "怒", "爆氣", "氣炸", "罵", "兇"], "en": "a tense, angry voice, jaw tight and brows drawn together", "db": -21, "act": { "tag": "", "say": "Angry and fed up, holding back from shouting. The voice is tight and hard, stressing the words, with a sharp edge at the end of each phrase.", "cfg": 2.5 } },
    { "key": "weary", "label": "無奈", "scene": true, "group": "情緒", "base": "chat", "rate": 4.4, "words": ["無奈", "無力", "認命", "哭笑不得", "放棄"], "en": "a resigned, helpless voice, with a tired half-smile", "db": -23, "act": { "tag": "", "say": "Resigned and helpless, letting it go, a weary sigh inside the voice, falling at the end of each phrase.", "cfg": 2.5 } },
    { "key": "sob", "label": "哭腔", "scene": true, "group": "情緒", "base": "chat", "rate": 3.5, "words": ["哭", "哽咽", "委屈", "難過", "傷心", "鼻酸", "含淚", "悲傷"], "en": "a trembling voice on the verge of tears, eyes wet", "db": -24, "act": { "tag": "", "say": "On the verge of tears. The voice trembles and breaks, sniffling between phrases, trying hard to hold it together.", "cfg": 2.5 } },
    { "key": "shy", "label": "害羞", "scene": true, "group": "情緒", "base": "chat", "rate": 3.2, "words": ["害羞", "嬌羞", "靦腆", "扭捏", "不好意思"], "en": "a shy, hesitant voice, eyes flicking away", "db": -25, "act": { "tag": "", "say": "Shy and nervous, quiet, hesitating before the important words, with a small embarrassed smile in the voice.", "cfg": 2.5 } },
    { "key": "coax", "label": "撒嬌", "scene": true, "group": "情緒", "base": "chat", "rate": 3.4, "words": ["撒嬌", "嬌", "嗲", "耍賴", "賴皮", "黏人", "討好"], "en": "a playful, clingy voice, pouting a little", "db": -23, "act": { "tag": "", "say": "Playfully begging a partner for a small favour, the pitch gliding up and down, the last syllable of each phrase stretched out and rising, a smile behind the pout, an adult voice.", "cfg": 2.5 } },
    { "key": "shock", "label": "驚訝", "scene": true, "group": "情緒", "base": "chat", "rate": 3.9, "words": ["驚訝", "吃驚", "震驚", "嚇", "不敢相信", "傻眼"], "en": "a startled voice, eyes wide", "db": -22, "act": { "tag": "", "say": "Startled and shocked, a sharp little breath in first, the voice jumping higher, not believing what just happened.", "cfg": 2.5 } },
    { "key": "happy", "label": "開心", "scene": true, "group": "情緒", "base": "chat", "rate": 5.0, "words": ["開心", "高興", "興奮", "雀躍", "愉快", "得意", "笑著"], "en": "a bright, excited voice with a wide smile", "db": -22, "act": { "tag": "", "say": "Happy and pleased, smiling while speaking, lively and light, almost laughing at the end, still the natural everyday voice.", "cfg": 2 } },
    { "key": "afraid", "label": "害怕", "scene": true, "group": "情緒", "base": "chat", "rate": 3.2, "words": ["害怕", "恐懼", "驚恐", "發抖", "顫抖", "膽怯"], "en": "a low, trembling, frightened voice", "db": -26, "act": { "tag": "", "say": "Frightened. The voice is low and trembling, breath held, afraid of being heard.", "cfg": 2.5 } },
    { "key": "tense", "label": "緊張", "scene": true, "group": "情緒", "base": "chat", "rate": 3.6, "words": ["緊張", "忐忑", "心虛", "不安", "侷促"], "en": "a nervous voice, the breath short, eyes unsettled", "db": -24, "act": { "tag": "", "say": "Nervous, the breath short and shallow, the voice a little higher and unsteady, words catching at the start, trying to sound normal and not quite managing.", "cfg": 2.5 } },
    { "key": "plead", "label": "哀求", "scene": true, "group": "情緒", "base": "chat", "rate": 4.6, "words": ["哀求", "懇求", "央求", "求饒", "拜託", "苦苦"], "en": "a strained, pleading voice, close to tears", "db": -23, "act": { "tag": "", "say": "Pleading desperately, the voice strained and urgent, close to tears, begging for one more chance.", "cfg": 2.5 } },
    { "key": "gentle", "label": "溫柔", "scene": true, "group": "情緒", "base": "chat", "rate": 3.8, "words": ["溫柔", "柔聲", "安慰", "安撫", "哄", "體貼", "溫和", "親切", "輕聲"], "en": "a soft, warm, gentle voice", "db": -25, "act": { "tag": "", "say": "Gentle and caring, a soft warm voice, slow and soothing, comforting someone who is upset.", "cfg": 2.5 } },
    { "key": "fed", "label": "不耐煩", "scene": true, "group": "情緒", "base": "chat", "rate": 5.0, "words": ["不耐", "厭煩", "嫌煩", "很煩", "敷衍", "沒好氣", "翻白眼"], "en": "an impatient, dismissive voice", "db": -23, "act": { "tag": "", "say": "Impatient and tired of this conversation, the voice kept low and flat, clipped and dismissive, with a short breath out through the nose first.", "cfg": 2 } },
    { "key": "cold", "label": "冷淡", "scene": true, "group": "情緒", "base": "chat", "rate": 5.6, "words": ["冷淡", "冷漠", "冷冷", "冰冷", "面無表情", "沒表情", "平淡", "無所謂"], "en": "a cold, flat voice, the face expressionless", "db": -24, "act": { "tag": "", "say": "Cold and detached, flat voice with no emotion, no interest in the other person, clipped endings.", "cfg": 2.5 } },
    { "key": "doubt", "label": "懷疑", "scene": true, "group": "情緒", "base": "chat", "rate": 3.6, "words": ["懷疑", "疑惑", "狐疑", "困惑", "不解", "納悶", "質問", "追問"], "en": "a suspicious, questioning voice, one brow raised", "db": -23, "act": { "tag": "", "say": "Suspicious, questioning slowly, the voice rising at the end, not believing what was just said.", "cfg": 2.5 } },
    { "key": "loud", "label": "大聲", "scene": true, "group": "情緒", "base": "chat", "rate": 4.2, "words": ["大聲", "大喊", "喊", "吼", "大叫", "尖叫", "高聲"], "en": "a loud, projected shout", "db": -18, "act": { "tag": "", "say": "Calling out loudly to someone on the other side of a large room, firm and full from the chest, clear and urgent, not shrill.", "cfg": 2 } }
  ],
  "deeds": {
    "move": "[衝跑走闖追逃溜鑽][進出到過回向近上開入離來掉]|往.{1,8}[衝跑走]|[站坐蹲跪趴躺]([起下在著到回進]|了)|起身|離開|轉身|進來|出去|(?<!倒)過(?:來(?!人)|去(?!的))|(湊|靠|退|繞|擠|撲)(到|近|過|後|開|回|向|在)",
    "hand": "^(一邊|邊|又|再|突然|忽然|猛地|慢慢|緩緩|立刻|馬上|用力|輕輕|大力|雙手|單手|兩手|伸手|用手|手|把|將)*(拿|抓(?!狂|包)|放(?![軟輕低慢柔鬆空棄心大膽肆])|丟|推(?!託|卸|辭)|拉|指(?!責)|遞|伸|揮|拍(?!馬)|敲|擦|摸|抱(?!怨|歉)|握|翻|打開|打字|關上|關掉|按|踢(?!皮球)|踹|搥|捶|撐(?!著$|住$|下去|$)|捏|摀|捂|遮|擋|咬(?!牙|字|耳)|喝(?!斥|令|止|叱|醉)|吃(?!驚|力|醋|虧|痛|錯)|嚼|掀|撿|撥|收(?!斂)|整理|寫|簽|戴|脫(?!口而出)|穿|綁|扯|甩|摔|砸|撞|攤|聳|皺|瞪|盯|瞄|愣|點頭|搖頭|抬頭|抬起頭|回頭|閉|睜|瞇|眨|鞠躬|彎腰|停(下|住(?!話)|手)|想了?(想|一下|一會)|遲疑了|猶豫了|掏|塞(?!車)|搬|扛|疊|舀|攪|煮|沾|接(起|過|住|下)|掛(上|斷|掉|了)|滑著|端(?!莊|正|架子)|提(著|起(?!精神)|了)|背著|夾(起|了|著|菜|一)|倒(了|水|茶|酒|出|進)|切(菜|了|著|開)|盛(了|飯|湯|麵|好|出)|洗(?!腦)|刷(?!存在)|掃(?!興)|數(著|錢|鈔|了)|剝|舔|啃|吹(?!噓|牛|捧)|比(了|出|個|著)|看.{0,3}(手機|稿|錶|螢幕|文件|窗)|(看|望|盯|瞄)(著|向)(?![她他你妳對鏡觀左右旁]))|(講|打|接|聽|拿|滑|看|對).{0,3}(電話|手機|對講機)",
    "body": "後退|退後|倒退|退了|往後[退縮仰靠倒]|往前[傾靠湊站]|[躲閃](?:開|到|在|進|過|身|一邊)|讓(?:開|路|出)|跟(?:[上在]|著(?![唸念笑說講喊唱哭叫學做節拍]))|堵住|[擋攔](?:住|在|下)|跳(?:起|下|上|過|開|了)|[跌滑摔絆昏暈]倒|倒(?:在|下|地|向)|繞圈|轉(?:了?[一兩半]?圈)|離座|回到(?!正題|現實|主題|話題)|踱步|徘徊|[路經]過|[排插]隊|靠[著在上向]|癱|趴|躺|跪|蹲|坐[直正好穩定不]|站[直好穩定不]|挺[胸直起著]|駝著?背|踮|彎[腰下著]|拉筋|暖身|伸懶腰|探(?:頭|出|身|進)|歪[頭著]|側[頭身著]|仰[頭起著]|[別撇轉背扭](?:過|開)[頭臉身]|扭[頭動]|縮(?:到|回|在|起|成|脖子|頭|肩|手)|抬(?!槓|舉)|[招揮拍握搓]手|鼓掌|比(?:讚|手勢|劃|愛心|中指|噓|耶|ok|ya)|扶|攙|揉|搓|托[腮著住]|[叉插]腰|插(?:口袋|著|進)|合十|握拳|牽(?!強|掛|連|扯)|擁抱|摟|補(?:妝|粉|口紅)|(?<!糊)塗|抹(?!黑)|照鏡子|[化卸]妝|梳頭|綁頭髮|理了?理|摘[下掉]|換(?:鞋|上|下|衣|裝|了|位)|[開關鎖](?:了|上|掉)?(?:門|窗|燈|電腦|電視|冰箱|抽屜|櫃|車|店|機)|轉台|沖水|上廁所|[倒丟]垃圾|拖地|影印|印(?:資料|文件|出|了)|拆(?:包裹|開|信|了)|貼(?:標籤|上|了|著|在)|舉(?:起|著|啞鈴|手|高|了)|[闔合]上|蓋(?:上|章|住|好)|找(?:零|錢|東西|出)|結帳|點餐|錄影|自拍|拍照|^直播(?!的|口|腔|主)|[傳回]訊息|[搶奪](?:過|走|回|下|了)|把.+(?:給|到|在|上|下|起|開|掉|回|進|出|好)|遞[上給出過]|[抿撇嘟噘努]嘴|抿著|吐舌|挑眉|張[大開]?了?嘴|嘴巴?張|[瞪睜]大|[流冒][著下了]?(?:眼?淚|汗|鼻血)|[掉落][下了]?眼?淚|滿頭大汗|發呆|恍神|[呆楞傻僵](?:住|在|了|掉)|定格|沉思|思考|不動(?!聲|搖|如)|沒有?動(?!怒|靜|搖)|沒反應|點了?點頭|搖了?搖頭|[抖跺踢]腳|等(?:電梯|車|紅燈)|掛電話|搭.{0,6}肩|^幫|鏡子|眼神|避開|[不沒]理(?!直|會得|解|智|性)|無視|沒看[到見]|使.{0,2}眼色|示意|擠眉|借(?!口|題|故|機|此|過)|(?:^|[^好難耐])看(?!似|起來|不|淡|開|穿|破|見|到|得|[著向她他你妳對鏡觀左右旁]|了[她他你妳左右鏡])|面[向對](?![她他你妳對鏡觀左右旁])",
    "not": "語氣|口氣|聲音|音量|嗓|[聲語音]調|口吻|腔調|語速|節奏"
  },
  "breaths": [
    { "words": ["喘"], "tag": ["(breathing heavily)", "[喘气]"], "say": "Out of breath after running. Pants loudly several times, clearly audible, pauses, then starts speaking.", "en": "breathes heavily" },
    { "words": ["嘆"], "join": "嘆氣", "first": "Tired and out of breath, speaking slowly after a long day.", "voiced": true, "tag": ["(sigh)", "[叹气]"], "say": "Tired. Lets out a long, loud, clearly audible sigh, pauses, then starts speaking.", "en": "lets out a long sigh" },
    { "words": ["咳"], "voiced": true, "tag": ["(cough)", "[咳嗽]"], "say": "Coughs once, loud and clearly audible, pauses, then starts speaking.", "en": "coughs once" },
    { "words": ["喉嚨"], "voiced": true, "tag": ["(clears throat)", "[清嗓子]"], "say": "Clears the throat, loud and clearly audible, pauses, then starts speaking.", "en": "clears her throat" },
    { "words": ["吞口水"], "tag": null, "en": "swallows nervously" },
    { "words": ["吸", "氣", "呼"], "tag": ["(inhales)", "[深吸一口气]"], "say": "Takes a deep, loud, clearly audible breath in through the mouth, pauses, then starts speaking.", "en": "takes an audible breath in" }
  ],
  "face": [
    { "key": "cam", "label": "對鏡頭", "en": "looks into the camera", "pan": 0, "cut": 16000, "wet": 0.04, "gain": 1 },
    { "key": "mate", "label": "看著對方", "en": "looks at the person being spoken to", "pan": 0, "cut": 16000, "wet": 0.04, "gain": 1 },
    { "key": "left", "label": "轉頭向左", "en": "turns to someone on the left side of the frame", "pan": -0.45, "cut": 5200, "wet": 0.14, "gain": 0.8 },
    { "key": "right", "label": "轉頭向右", "en": "turns to someone on the right side of the frame", "pan": 0.45, "cut": 5200, "wet": 0.14, "gain": 0.8 },
    { "key": "down", "label": "低著頭", "en": "looks down", "pan": 0, "cut": 7000, "wet": 0.08, "gain": 0.85 },
    { "key": "away", "label": "背對鏡頭", "en": "faces away from the camera", "pan": 0, "cut": 2600, "wet": 0.24, "gain": 0.62 },
    { "key": "offl", "label": "畫面外左邊", "en": "from off-screen on the left", "pan": -0.75, "cut": 3800, "wet": 0.3, "gain": 0.6 },
    { "key": "offr", "label": "畫面外右邊", "en": "from off-screen on the right", "pan": 0.75, "cut": 3800, "wet": 0.3, "gain": 0.6 },
    { "key": "offm", "label": "旁白、心裡的話", "en": "in a voice-over", "pan": 0, "cut": 16000, "wet": 0, "gain": 1 }
  ],

  "moves": [
    { "key": "still", "label": "不動", "words": ["不動", "固定", "定鏡", "架好"], "en": "The camera holds a static shot." },
    { "key": "hand", "label": "手持", "words": ["手持", "側拍", "晃動"], "en": "The camera is a handheld phone and shakes slightly." },
    { "key": "in", "label": "慢慢靠近", "words": ["靠近", "推近", "推進", "拉近"], "en": "The camera pushes in with small amplitude at slow speed." },
    { "key": "follow", "label": "跟著人", "words": ["跟著", "跟拍", "跟人"], "en": "The camera follows the subject handheld." }
  ],
  "lens": [
    { "as": "臉部特寫", "say": "^(?:鏡頭)?只?(?:大?特寫|近拍|拍|對[著準]|帶到).{0,8}(?:臉|表情|眼睛|眼神|嘴巴|嘴唇)上?$|(?:臉|表情|眼睛|眼神|嘴巴|嘴唇)的?大?特寫$|.的臉部大?特寫$" },
    { "as": "特寫", "say": "^(?:鏡頭)?只?(?:大?特寫|近拍|拍|對[著準]|帶到).{0,8}(?:手|手部|手上|手指|指尖|手背)$|(?:手|手上|手指|指尖|手背)的?大?特寫$|.的手部大?特寫$" },
    { "as": "特寫", "keep": true, "say": "^大?特寫.{0,8}(?:手機|稿子|稿紙|紙|紙條|桌上|桌面|筆|杯子|杯|瓶|鍵盤|螢幕|信封|錢|證件|碗|盤子|便當|包包|鑰匙)$|(?:手機|稿子|稿紙|紙條|桌上|筆|杯子|鍵盤|信封|錢|證件|碗|盤子|便當|鑰匙)的?大?特寫$" },
    { "as": "過肩", "say": "^從.{0,8}(?:後面|背後|身後|肩膀)(?:往前)?[拍看照]" },
    { "as": "俯拍", "say": "^從.{0,4}上[面方](?:往下)?[拍看照]" },
    { "as": "同上", "say": "^(?:同上|同前|一樣|不變|不換|照舊|延續|維持(?:不變|原本|原樣)?|(?:同一|同樣)的?個?(?:機位|鏡頭|鏡位|角度)|(?:機位|鏡頭|鏡位|角度)(?:一樣|不變|不換)|[跟和]?(?:上一?個|前一?個|剛剛|剛才|上一?鏡|前一?鏡)的?(?:機位|鏡頭|鏡位|角度)?(?:一樣|相同)?)$" }
  ],
  "look": {
    "en": "Live-action, unpolished everyday footage. Real skin with visible pores and small blemishes, ordinary clutter in the room, uneven practical light, slight sensor noise, the framing a little off-center.",
    "still": "An unpolished everyday photo taken on a phone. Real skin with visible pores and small blemishes, ordinary clutter in the room, uneven practical light, slight sensor noise, the framing a little off-center."
  },
  "garb": {
    "is": "西裝|襯衫|上衣|毛衣|制服|裙|外套|T恤|背心|洋裝|褲|套裝|大衣|領帶|領結|圓領|高領|立領|鞋|襪|衣服|\\b(?:suit|jacket|blazer|shirt|blouse|sweater|jumper|turtleneck|polo|uniform|skirt|dress|trousers|pants|apron|coat|tie|collar|shoes|boots|socks|clothes|clothing|outfit)\\b",
    "not": "頭套|帽|頭巾|髮|眼鏡|項鍊|耳環|蝴蝶結|頸圈|\\b(?:balaclava|mask|hood|hat|cap|ribbon|bow|hair|glasses|necklace|earrings?|choker)\\b"
  },
  "hair": { "short": "short hair", "long": "long hair", "bob": "a chin-length bob", "mid": "shoulder-length hair", "bun": "hair tied up in a bun", "bald": "a shaved head", "tail": "hair tied back in a low ponytail", "tails": "two low ponytails", "braid": "a long braid over one shoulder", "thin": "thinning, balding hair", "cap": "a cap", "mask": "a knitted balaclava that leaves only the eyes and mouth visible" },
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

  "turns": [
    { "key": "front", "label": "面對鏡頭", "yaw": 180, "en": "facing the camera" },
    { "key": "fl", "label": "斜向左邊", "yaw": 135, "en": "turned halfway to the left of the frame" },
    { "key": "fr", "label": "斜向右邊", "yaw": 225, "en": "turned halfway to the right of the frame" },
    { "key": "left", "label": "朝左邊", "yaw": 90, "en": "in profile, facing the left of the frame" },
    { "key": "right", "label": "朝右邊", "yaw": 270, "en": "in profile, facing the right of the frame" },
    { "key": "back", "label": "背對鏡頭", "yaw": 0, "en": "with the back to the camera" }
  ],

  "views": [
    { "key": "anchor_face", "label": "臉錨點", "group": "錨點", "words": ["臉錨", "核准臉", "anchor_face", "face_anchor"] },
    { "key": "anchor_head", "label": "頭部錨點", "group": "錨點", "words": ["頭部錨", "頭錨", "anchor_head", "head_anchor"] },
    { "key": "view_front", "label": "全身正面", "group": "三視圖", "words": ["全身正", "三視正", "view_front", "body_front"] },
    { "key": "view_side", "label": "全身側面", "group": "三視圖", "words": ["全身側", "三視側", "view_side", "body_side"] },
    { "key": "view_back", "label": "全身背面", "group": "三視圖", "words": ["全身背", "三視背", "view_back", "body_back"] },
    { "key": "face_front", "label": "臉正面", "group": "臉部", "words": ["臉正", "face_front"] },
    { "key": "face_3q", "label": "臉斜側", "group": "臉部", "words": ["臉斜", "臉45", "臉四分之三", "face_3q", "face_45", "three_quarter"] },
    { "key": "face_side", "label": "臉側面", "group": "臉部", "words": ["臉側", "face_side"] },
    { "key": "expr_1", "label": "平靜", "group": "表情", "words": ["表情1", "平靜", "expr_1", "expr1", "neutral"], "say": "臉很平靜，嘴巴閉著" },
    { "key": "expr_2", "label": "微笑", "group": "表情", "words": ["表情2", "微笑", "expr_2", "expr2", "smile"], "say": "淺淺地笑" },
    { "key": "expr_3", "label": "驚訝", "group": "表情", "words": ["表情3", "驚訝", "expr_3", "expr3", "surprise"], "say": "嚇一跳" },
    { "key": "expr_4", "label": "說話", "group": "表情", "words": ["表情4", "說話", "expr_4", "expr4", "speaking"], "say": "正在講話，嘴巴微微張開" },
    { "key": "sheet", "label": "整張設定圖", "group": "總覽", "words": ["設定圖", "character_sheet"], "look": true }
  ],
  "build": [
    { "key": "shoulder", "label": "肩寬", "short": "肩", "low": "窄", "high": "寬", "en": ["@narrow shoulders", "@broad shoulders"] },
    { "key": "frame", "label": "骨架", "low": "細", "high": "粗", "en": ["a @small, fine-boned frame", "a @large, heavy-boned frame"] },
    { "key": "bust", "sex": "F", "label": "胸部大小", "short": "胸部", "low": "小", "high": "大", "en": ["a @small bust", "a @full bust"] },
    { "key": "bust_shape", "sex": "F", "label": "胸部形狀", "short": "胸形", "low": "自然垂", "high": "圓挺", "en": ["a @low, soft, natural bust line", "a @high, round bust line"] },
    { "key": "waist", "label": "腰", "low": "細", "high": "粗", "en": ["a @slim waist", "a @thick waist and belly"] },
    { "key": "hip", "label": "臀", "low": "窄", "high": "寬", "en": ["@narrow hips", "@wide hips"] },
    { "key": "legs", "label": "腿長", "short": "腿", "low": "短", "high": "長", "en": ["@short legs for the height", "@long legs for the height"] },
    { "key": "stoop", "label": "駝背", "short": "背", "low": "直", "high": "駝", "en": ["", "a @stooped, rounded upper back"] }
  ],
  "bodies": [
    { "key": "slim", "sex": "F", "label": "很瘦、骨感", "words": "骨感|很瘦|非常瘦|瘦小", "build": { "shoulder": -0.4, "frame": -1.8, "bust": -1.5, "bust_shape": 0, "waist": -1.6, "hip": -1.4, "legs": 0.3 } },
    { "key": "leggy", "sex": "F", "label": "高挑長腿", "tall": [164, 210], "build": { "shoulder": 0.2, "frame": -0.9, "bust": -0.7, "bust_shape": 0.4, "waist": -0.8, "hip": -0.6, "legs": 1.6 } },
    { "key": "petite", "sex": "F", "label": "嬌小、骨架小", "tall": [0, 159], "build": { "shoulder": -1.5, "frame": -1.2, "bust": -0.2, "bust_shape": 0.5, "waist": -0.5, "hip": -0.2, "legs": -0.5 } },
    { "key": "pear", "sex": "F", "label": "梨形，下半身寬", "build": { "shoulder": -0.8, "frame": -0.2, "bust": -0.6, "bust_shape": -0.5, "waist": -0.1, "hip": 1.6, "legs": -0.3 } },
    { "key": "hour", "sex": "F", "label": "上下寬、腰細", "build": { "shoulder": 0.3, "frame": 0.1, "bust": 1.3, "bust_shape": 0.8, "waist": -1.0, "hip": 1.2, "legs": 0.2 } },
    { "key": "sport", "sex": "F", "label": "肩寬、常運動", "build": { "shoulder": 1.4, "frame": 0.5, "bust": -0.7, "bust_shape": 1.0, "waist": 0, "hip": -0.3, "legs": 0.6 } },
    { "key": "apple", "sex": "F", "label": "腰腹有肉", "build": { "shoulder": 0.3, "frame": 0.4, "bust": 0.9, "bust_shape": -1.2, "waist": 1.5, "hip": 0.2, "legs": -0.3 } },
    { "key": "full", "sex": "F", "label": "豐滿", "build": { "shoulder": 0.6, "frame": 0.9, "bust": 1.7, "bust_shape": -0.6, "waist": 0.9, "hip": 1.5, "legs": -0.5 } },
    { "key": "big", "sex": "F", "label": "骨架大", "tall": [161, 210], "words": "骨架大|大骨架", "build": { "shoulder": 1.3, "frame": 1.6, "bust": 0.2, "bust_shape": -0.2, "waist": 0.6, "hip": 0.6, "legs": 0.3 } },
    { "key": "flat", "sex": "F", "label": "直筒，沒什麼曲線", "build": { "shoulder": 0.1, "frame": -0.2, "bust": -1.2, "bust_shape": 0, "waist": 0.7, "hip": -1.0, "legs": 0 } },
    { "key": "top", "sex": "F", "label": "上半身豐滿、腿細", "build": { "shoulder": 0.2, "frame": -0.4, "bust": 1.6, "bust_shape": 0.2, "waist": -0.3, "hip": -0.7, "legs": 0.4 } },
    { "key": "slim", "sex": "M", "label": "瘦、單薄", "build": { "shoulder": -0.6, "frame": -1.4, "waist": -1.4, "hip": -1.0, "legs": 0.5, "stoop": 0 } },
    { "key": "sport", "sex": "M", "label": "肩寬、常運動", "build": { "shoulder": 1.5, "frame": 0.5, "waist": -0.7, "hip": -0.4, "legs": 0.2, "stoop": 0 } },
    { "key": "big", "sex": "M", "label": "高壯、骨架大", "tall": [174, 210], "words": "骨架大|大骨架|寬肩|粗脖", "build": { "shoulder": 1.7, "frame": 1.8, "waist": 0.6, "hip": 0.5, "legs": 0.2, "stoop": 0 } },
    { "key": "round", "sex": "M", "label": "矮胖、圓肚", "tall": [0, 168], "words": "矮胖|肥胖|圓肚", "build": { "shoulder": 0.5, "frame": 0.8, "waist": 2, "hip": 1.2, "legs": -1.3, "stoop": 0 } },
    { "key": "belly", "sex": "M", "label": "中年發福", "build": { "shoulder": 0.1, "frame": 0.2, "waist": 1.3, "hip": 0.4, "legs": -0.3, "stoop": 0.3 } },
    { "key": "old", "sex": "M", "label": "瘦小、駝背", "tall": [0, 168], "words": "駝背", "build": { "shoulder": -1.1, "frame": -1.1, "waist": -0.6, "hip": -0.9, "legs": -0.5, "stoop": 1.6 } }
  ]
};
