/* 示範音的真實秒數、示範 take 的檢查結果。由程式產生，不用手改。 */
window.SD_DEMO_DATA = {
  "voice": {"SC01_L010": 3.59, "SC01_L020": 5.82, "SC01_L030": 0.7, "SC01_L040": 2.71, "SC02_L010": 4.18, "SC02_L020": 1.3, "SC02_L030": 3.07, "SC02_L040": 0.75, "SC02_L050": 2.84, "SC03_L010": 2.62, "SC03_L020": 4.42, "SC04_L010": 3.18, "SC04_L020": 2.52, "SC05_L010": 1.45, "SC05_L020": 1.91, "SC05_L030": 1.7},
  "qa": {
    "F000_SC01_C010_T01": [
      {"key": "scene", "level": "warn", "text": "0.5 秒起，中間有東西變了（跟開頭比）", "at": 0.5, "v": 11, "pic": "F000_SC01_C010_T01_d1", "pair": ["開頭", "1.0 秒"]},
      {"key": "scene", "level": "warn", "text": "3.0 秒起，左邊有東西變了（跟開頭比）", "at": 3.0, "v": 4, "pic": "F000_SC01_C010_T01_d2", "pair": ["開頭", "3.5 秒"]},
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "lips", "level": "none", "text": "臉在畫面裡太小，看不清楚嘴"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "cloth", "level": "none", "text": "衣服露出來太少，看不出來"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC01_C010_T02": [
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "lips", "level": "none", "text": "臉在畫面裡太小，看不清楚嘴"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "cloth", "level": "none", "text": "衣服露出來太少，看不出來"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC01_C020_T01": [
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "lips", "level": "ok", "text": "嘴有跟上聲音，差 0 格", "v": 3.28, "lag": 0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.02},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC01_C020_T02": [
      {"key": "lips", "level": "warn", "text": "嘴比聲音慢 10 格（0.4 秒），可以平移聲音救回來", "v": 2.87, "lag": 10, "fix": 10},
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.01},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC01_C030_T01": [
      {"key": "motion", "level": "warn", "text": "0.2 秒，左下角突然跳了一下", "at": 0.25, "v": 46.8, "pic": "F000_SC01_C030_T01_d1", "pair": ["跳之前", "下一格"]},
      {"key": "motion", "level": "warn", "text": "2.8 秒，左下角突然跳了一下", "at": 2.75, "v": 46.3, "pic": "F000_SC01_C030_T01_d2", "pair": ["跳之前", "下一格"]},
      {"key": "lips", "level": "warn", "text": "嘴有跟，但跟得有點勉強，看一下", "v": 2.34, "lag": 0},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.04},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC01_C030_T02": [
      {"key": "lips", "level": "warn", "text": "嘴有跟，但跟得有點勉強，看一下", "v": 2.39, "lag": 0},
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.02},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC01_C040_T01": [
      {"key": "motion", "level": "warn", "text": "3.9 秒，左下角突然跳了一下", "at": 3.92, "v": 57.8, "pic": "F000_SC01_C040_T01_d1", "pair": ["跳之前", "下一格"]},
      {"key": "motion", "level": "warn", "text": "0.4 秒，左下角突然跳了一下", "at": 0.38, "v": 47.2, "pic": "F000_SC01_C040_T01_d2", "pair": ["跳之前", "下一格"]},
      {"key": "lips", "level": "warn", "text": "嘴有跟，但跟得有點勉強，看一下", "v": 2.13, "lag": 1},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.14},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC02_C010_T01": [
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "lips", "level": "ok", "text": "嘴有跟上聲音，差 0 格", "v": 2.9, "lag": 0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.04},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC02_C020_T01": [
      {"key": "motion", "level": "warn", "text": "1.4 秒，中間突然跳了一下", "at": 1.42, "v": 26.0, "pic": "F000_SC02_C020_T01_d1", "pair": ["跳之前", "下一格"]},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.03},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC02_C020_T02": [
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.02},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC02_C020_T03": [
      {"key": "scene", "level": "warn", "text": "1.0 秒起，右邊有東西變了（跟開頭比）", "at": 1.0, "v": 12, "pic": "F000_SC02_C020_T03_d1", "pair": ["開頭", "1.5 秒"]},
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.03},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC02_C030_T01": [
      {"key": "motion", "level": "warn", "text": "結尾的人比你選的圖矮了大約 21%", "at": 4.5, "v": -0.21, "pic": "F000_SC02_C030_T01_d1", "pair": ["你選的圖", "結尾"]},
      {"key": "scene", "level": "warn", "text": "1.0 秒起，右邊有東西變了（跟開頭比）", "at": 1.0, "v": 26, "pic": "F000_SC02_C030_T01_d2", "pair": ["開頭", "1.5 秒"]},
      {"key": "scene", "level": "warn", "text": "1.0 秒起，左邊有東西變了（跟開頭比）", "at": 1.0, "v": 9, "pic": "F000_SC02_C030_T01_d3", "pair": ["開頭", "1.5 秒"]},
      {"key": "lips", "level": "ok", "text": "嘴有跟上聲音，差 0 格", "v": 4.53, "lag": 0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.05},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC02_C030_T02": [
      {"key": "lips", "level": "warn", "text": "嘴比聲音慢 10 格（0.4 秒），可以平移聲音救回來", "v": 4.27, "lag": 10, "fix": 10},
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.02},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC02_C030_T03": [
      {"key": "motion", "level": "warn", "text": "結尾的人比你選的圖矮了大約 21%", "at": 4.5, "v": -0.21, "pic": "F000_SC02_C030_T03_d1", "pair": ["你選的圖", "結尾"]},
      {"key": "scene", "level": "warn", "text": "0.8 秒起，右邊有東西變了（跟開頭比）", "at": 0.75, "v": 25, "pic": "F000_SC02_C030_T03_d2", "pair": ["開頭", "1.2 秒"]},
      {"key": "scene", "level": "warn", "text": "1.0 秒起，左邊有東西變了（跟開頭比）", "at": 1.0, "v": 8, "pic": "F000_SC02_C030_T03_d3", "pair": ["開頭", "1.5 秒"]},
      {"key": "lips", "level": "ok", "text": "嘴有跟上聲音，差 0 格", "v": 4.31, "lag": 0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.05},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC05_C010_T01": [
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.001},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.1},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "lips", "level": "none", "text": "臉常常看不清楚，嘴沒辦法對"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC05_C020_T01": [
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.07},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC05_C030_T01": [
      {"key": "motion", "level": "ok", "text": "長度對，沒有停格、跳格、閃爍"},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.09},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "lips", "level": "none", "text": "臉在畫面裡太小，看不清楚嘴"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ],
    "F000_SC05_C030_T02": [
      {"key": "motion", "level": "warn", "text": "2.5 秒，中間突然跳了一下", "at": 2.46, "v": 18.7, "pic": "F000_SC05_C030_T02_d1", "pair": ["跳之前", "下一格"]},
      {"key": "scene", "level": "ok", "text": "背景跟開頭一樣，沒有多東西少東西", "v": 0.0},
      {"key": "cloth", "level": "ok", "text": "衣服的顏色跟開頭一樣", "v": 0.12},
      {"key": "text", "level": "ok", "text": "沒有冒出多的字"},
      {"key": "face", "level": "none", "text": "這個角色還沒有核准的臉可以比"},
      {"key": "lips", "level": "none", "text": "臉在畫面裡太小，看不清楚嘴"},
      {"key": "body", "level": "none", "text": "沒有從頭到腳站著的人，身高沒辦法量"},
      {"key": "hand", "level": "none", "text": "這支沒找到看得清楚的手"}
    ]
  }
};
