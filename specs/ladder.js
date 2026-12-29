/* 驗證階梯、自動檢查、LoRA 起始值。說明頁（docs/ladder.html）、工具和家用主機都讀這一份，數字只寫在這裡。
   等號後面必須是純 JSON：不能寫註解、不能有多的逗號，不然 Python 那邊讀不到。
   takes 是每個鏡頭跑幾支；split 是把這個鏡頭拆成前後兩個 cut；chain 是三段接成一串，takes 就是幾串。 */
window.SD_LADDER = {
 "version": 1,
 "rule": {
  "good": 0.5,
  "ok": 0.25,
  "rounds": 3,
  "max_minutes": 15,
  "cuts_per_minute": 15
 },
 "cast": [
  {
   "key": "lead",
   "label": "女主播",
   "hint": "從種子庫挑一位，這位要撐完五層"
  },
  {
   "key": "tall",
   "label": "高的人",
   "hint": "跟主播差越多越好驗，建議用 185 公分那位"
  },
  {
   "key": "off",
   "label": "畫面外的導播",
   "hint": "只有聲音，不入鏡"
  }
 ],
 "layers": [
  {
   "id": "SC00",
   "n": 0,
   "title": "試跑",
   "score": false,
   "ask": "這台機器跑得動嗎？一支要多久？",
   "shoot": [
    "主播坐著不講話，只有呼吸和眨眼，連跑 3 支。"
   ],
   "pass": {
    "machine": [
     "3 支都跑完，沒有當掉。",
     "一支 15 分鐘以內。再慢，一個晚上就跑不完 15 個 cut 各兩支。"
    ],
    "eye": []
   },
   "fix": [
    "自動換成 32GB 記憶體的設定，再跑一次。",
    "換小一號的模型。",
    "裝加速外掛，把 20 步縮成 8 步。",
    "都不行才加記憶體。"
   ],
   "quit": "一晚只排 5、6 個 cut，片子跟著變短。",
   "ways": [
    {
     "key": "A",
     "label": "首尾幀",
     "route": "fl",
     "takes": 3
    }
   ],
   "shots": [
    {
     "key": "idle",
     "label": "坐著不講話",
     "sec": 5,
     "cam": "A",
     "move": "still",
     "act": "主播坐在主播台後面看著鏡頭，正常呼吸，眨眼，肩膀微微起伏。",
     "first": [
      [
       "lead",
       "seat",
       "sit_read"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_read"
      ]
     ],
     "lines": []
    }
   ]
  },
  {
   "id": "SC01",
   "n": 1,
   "title": "單獨播報完整台詞",
   "score": true,
   "ask": "她能不能把一句話好好講完：臉是同一個人、嘴對得上、聽起來是台灣人？",
   "before": "白天先選聲音，約 20 分鐘。同樣兩句用不同聲音各唸一遍，你用耳朵選。台灣腔只有你聽得準，機器判不了。",
   "shoot": [
    "「清潔隊今天起調整收垃圾的時間，星期三和星期日停收。」垃圾、和、星期，這三個詞最容易露餡。",
    "「（吸一口氣）水公司說，最快要到半夜才修得好。」看吸氣的時候，嘴和肩膀有沒有一起動。"
   ],
   "why": "有位作者量過：只要釘住一張圖當開頭，嘴就完全不跟聲音。不釘，嘴會跟，但人換了一張臉。改給參考圖，人對了，嘴又不動。所以 A 很可能不行，三種都不行也有可能。這只是一個人的數字，我們自己比過才算。",
   "pass": {
    "machine": [
     "看得到臉的畫面，九成以上認得出是同一個人。",
     "嘴動的節奏跟聲音對得上，差 3 格（約 0.1 秒）以內。"
    ],
    "eye": [
     "手機上正常速度看一遍，不會出戲。不用一格一格挑。",
     "聽起來是台灣人在播新聞。"
    ]
   },
   "fix": [
    "臉跑掉：換一張臉更清楚的首幀，或多給兩張臉部參考。",
    "嘴固定早幾格或晚幾格：把聲音平移對上，不用重跑。",
    "嘴完全沒跟：改用另外兩種拍法，三種都比過再決定。",
    "三種都不行：你用手機演一遍，模型把你換成她，嘴和表情照你的走。作者自己寫還在實驗。",
    "還是不行：畫面先拍好，再用補嘴工具只重做嘴巴。"
   ],
   "quit": "講話時少拍正面近景，改拍側面、背後、聽的人的反應、新聞畫面，聲音照放。",
   "ways": [
    {
     "key": "A",
     "label": "首尾幀",
     "note": "釘住頭尾兩張靜圖，中間交給模型",
     "route": "fl",
     "takes": 4
    },
    {
     "key": "B",
     "label": "參考圖",
     "note": "只給臉、全身、空場景，不釘首尾幀",
     "route": "ref",
     "takes": 4
    },
    {
     "key": "C",
     "label": "參考圖＋首幀",
     "note": "給參考圖，再釘住第一格",
     "route": "both",
     "takes": 4
    }
   ],
   "shots": [
    {
     "key": "trash",
     "label": "收垃圾那句",
     "sec": 5.17,
     "cam": "A",
     "move": "still",
     "act": "主播看著鏡頭播報，手指壓著稿子，講到停收的時候輕輕點頭。",
     "first": [
      [
       "lead",
       "seat",
       "sit_read"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_read"
      ]
     ],
     "lines": [
      {
       "who": "lead",
       "how": "anchor",
       "text": "清潔隊今天起調整收垃圾的時間，星期三和星期日停收。",
       "spell": "清潔隊今天起調整收垃[:ㄌㄜ4]圾[:ㄙㄜ4]的時間，星期[:ㄑㄧ2]三和[:ㄏㄢ4]星期[:ㄑㄧ2]日停收。",
       "at": 0.3
      }
     ]
    },
    {
     "key": "water",
     "label": "吸氣再講",
     "sec": 5.17,
     "cam": "A",
     "move": "still",
     "act": "主播吸一口氣，肩膀抬起來一點，看著鏡頭把最後一句播完。",
     "first": [
      [
       "lead",
       "seat",
       "sit_read"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_down"
      ]
     ],
     "lines": [
      {
       "who": "lead",
       "kind": "breath",
       "text": "吸一口氣",
       "at": 0.3
      },
      {
       "who": "lead",
       "how": "anchor",
       "text": "水公司說，最快要到半夜才修得好。",
       "at": 1.1
      }
     ]
    }
   ]
  },
  {
   "id": "SC02",
   "n": 2,
   "title": "播報中被干擾",
   "score": true,
   "ask": "講到一半被打斷，她的反應像真人嗎？臉還是同一張嗎？",
   "shoot": [
    "她在播天氣，畫面外的導播插話「稿子反了，第二張」。她眼睛先瞄過去，嘴角還掛著笑，再硬把句子接下去。"
   ],
   "pass": {
    "machine": [
     "臉還是同一個人。",
     "嘴跟的是她自己的聲音，不是導播的。"
    ],
    "eye": [
     "插話開始後一秒內有反應，眼睛先動，頭才跟著動。",
     "笑看得出是撐著的，不是真的開心。",
     "年齡感沒有變。"
    ]
   },
   "fix": [
    "反應太早或太晚：在插話那一刻剪開，就是第三種拍法。",
    "演得太大：提示詞只寫動作（眼睛往左瞄一下），不寫尷尬、緊張。",
    "僵笑出不來：先用種子庫的表情圖做好尾幀，讓模型往那張臉走。",
    "臉變了：鏡頭近一點，或把這個 cut 縮短。",
    "都演不出來：一樣換你演一遍，讓模型照著走。"
   ],
   "quit": "用剪接講：她在播報，剪到導播，剪回來她的臉已經僵了。觀眾看得懂，也不用模型演過程。",
   "ways": [
    {
     "key": "A",
     "label": "一鏡到底，只給她的聲音",
     "route": "win",
     "takes": 8
    },
    {
     "key": "B",
     "label": "一鏡到底，插話也給它聽",
     "note": "反應可能比較準，但她的嘴可能跟著插話動",
     "route": "win",
     "takes": 8,
     "hear": true
    },
    {
     "key": "C",
     "label": "插話那一刻剪開",
     "note": "前後兩個 cut，後一個一開始眼睛就已經飄走",
     "route": "win",
     "takes": 4,
     "split": true
    }
   ],
   "shots": [
    {
     "key": "cut_in",
     "label": "導播插話",
     "sec": 5.17,
     "cut": 1.5,
     "cam": "A",
     "move": "still",
     "act": "主播播報天氣，聽到旁邊的聲音，眼睛先往畫面左邊瞄，嘴角還掛著笑，轉回鏡頭把句子接下去。",
     "first": [
      [
       "lead",
       "seat",
       "sit_read"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_read"
      ]
     ],
     "mid": [
      [
       "lead",
       "seat",
       "sit_left"
      ]
     ],
     "lines": [
      {
       "who": "lead",
       "how": "anchor",
       "text": "北部明天下午，有短暫陣雨。",
       "at": 0.3
      },
      {
       "who": "off",
       "how": "rush",
       "face": "offl",
       "text": "稿子反了，第二張。",
       "at": 1.5
      },
      {
       "who": "lead",
       "how": "forced",
       "text": "呃，出門記得帶傘。",
       "at": 3.2
      }
     ]
    }
   ]
  },
  {
   "id": "SC03",
   "n": 3,
   "title": "身體動作和走位",
   "score": true,
   "ask": "她站起來、走動、旁邊多一個人的時候，身體比例和身高會不會變？",
   "shoot": [
    "撐著桌子站起來。",
    "走到桌子旁邊拿水瓶。",
    "跟 185 公分的人站在一起講話，驗身高差。"
   ],
   "pass": {
    "machine": [
     "兩個人站著的身高差，跟設定差 5 公分以內。用攝影棚的鏡頭位置換算，不是用猜的。",
     "背景跟空景圖比，沒有多東西、少東西、移位。"
    ],
    "eye": [
     "站起來前後是同一個身材，頭沒有變大變小。",
     "腳沒有在地上滑，手沒有穿過桌子。"
    ]
   },
   "fix": [
    "一個 cut 只做一個動作，站起來和走路拆開。",
    "中間再釘一張姿勢圖。",
    "還沒試深度影片的話，加上去。",
    "鏡頭改拍腰以上，腳不入鏡。"
   ],
   "quit": "走位用剪接：她起身離開畫面，下一個 cut 已經站在桌邊。",
   "ways": [
    {
     "key": "A",
     "label": "只有首尾幀",
     "route": "win",
     "takes": 4
    },
    {
     "key": "B",
     "label": "首尾幀＋深度影片",
     "note": "深度影片是攝影棚算出來的遠近圖，讓模型照著走位。攝影棚還沒建好的話，這晚先只跑 A",
     "route": "win",
     "takes": 4,
     "depth": true
    }
   ],
   "shots": [
    {
     "key": "stand",
     "label": "站起來",
     "sec": 5.17,
     "cam": "A2",
     "move": "still",
     "act": "主播雙手撐著桌面站起來，站直，看向旁邊。",
     "first": [
      [
       "lead",
       "seat",
       "sit_back"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "stand_desk"
      ]
     ],
     "lines": []
    },
    {
     "key": "walk",
     "label": "走去拿水瓶",
     "sec": 5.17,
     "cam": "A2",
     "move": "still",
     "act": "主播從座位旁邊走到桌子右邊，伸手拿起水瓶。",
     "first": [
      [
       "lead",
       "seat",
       "stand"
      ]
     ],
     "last": [
      [
       "lead",
       "deskR",
       "stand_talk"
      ]
     ],
     "lines": []
    },
    {
     "key": "pair",
     "label": "跟高的人同框",
     "sec": 5.17,
     "cam": "A2",
     "move": "still",
     "act": "兩個人站在桌子兩邊講話，都站直。",
     "first": [
      [
       "lead",
       "deskR",
       "stand"
      ],
      [
       "tall",
       "deskL",
       "stand"
      ]
     ],
     "last": [
      [
       "lead",
       "deskR",
       "stand_talk"
      ],
      [
       "tall",
       "deskL",
       "stand"
      ]
     ],
     "lines": []
    }
   ]
  },
  {
   "id": "SC04",
   "n": 4,
   "title": "衣物狀態和手部接觸",
   "score": true,
   "each": true,
   "scout": 1,
   "ask": "衣服換狀態、手碰到東西，哪些動作拍得出來，哪些要用剪接藏？",
   "before": "第一晚就先各跑 1 支探路，不計分。這是你點名的已知失敗點，早點知道有多糟。",
   "shoot": [
    "拆領口的麥克風夾子。",
    "脫西裝外套。",
    "捲襯衫袖子。",
    "把稿子遞給別人。"
   ],
   "pass": {
    "machine": [
     "臉照樣檢查。手會圈出來放大給你看，但好壞機器判不了。"
    ],
    "eye": [
     "衣服只有設定好的那幾種狀態，沒有多一顆釦子、少一隻袖子。",
     "手指數量對，沒有黏在一起，沒有穿過衣服或紙。"
    ]
   },
   "result": "這層的結果是一張清單：可以直接拍、要用剪接、不要拍。之後寫劇本就照這張清單。",
   "fix": [
    "首幀手就已經抓著東西，不要從伸手去拿開始。",
    "脫外套拆成「拉開」和「已經掛在椅背上」。",
    "手移到桌面下或畫面外，再剪一個手部特寫。",
    "只重畫手那一小塊，其他不動。這個方法還沒試過。"
   ],
   "quit": "那個動作不拍過程，只拍之前和之後。",
   "ways": [
    {
     "key": "A",
     "label": "一個 cut 拍完",
     "note": "首幀和尾幀各放一種狀態",
     "route": "win",
     "takes": 4
    },
    {
     "key": "B",
     "label": "拆成前後兩個 cut",
     "note": "大變化藏在剪接裡",
     "route": "win",
     "takes": 2,
     "split": true
    }
   ],
   "shots": [
    {
     "key": "mic",
     "label": "拆麥克風夾子",
     "sec": 5.17,
     "cut": 2.6,
     "cam": "E",
     "move": "hand",
     "act": "主播低頭，兩隻手把領口的麥克風夾子拆下來，放到桌上。",
     "first": [
      [
       "lead",
       "seat",
       "sit_collar"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_down"
      ]
     ],
     "mid": [
      [
       "lead",
       "seat",
       "sit_down"
      ]
     ],
     "lines": []
    },
    {
     "key": "jacket",
     "label": "脫西裝外套",
     "sec": 5.17,
     "cut": 2.6,
     "cam": "C",
     "move": "hand",
     "act": "主播站著，把西裝外套從肩膀往後脫下來。",
     "first": [
      [
       "lead",
       "seat",
       "jacket_a"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "stand",
       "shirt"
      ]
     ],
     "mid": [
      [
       "lead",
       "seat",
       "stand",
       "shirt"
      ]
     ],
     "lines": []
    },
    {
     "key": "sleeve",
     "label": "捲袖子",
     "sec": 5.17,
     "cut": 2.6,
     "cam": "E",
     "move": "hand",
     "act": "主播坐著，把右手的襯衫袖子往上捲兩折。",
     "first": [
      [
       "lead",
       "seat",
       "sit_roll",
       "shirt"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_roll",
       "rolled"
      ]
     ],
     "mid": [
      [
       "lead",
       "seat",
       "sit_roll",
       "rolled"
      ]
     ],
     "lines": []
    },
    {
     "key": "paper",
     "label": "遞稿子",
     "sec": 5.17,
     "cut": 2.6,
     "cam": "C",
     "move": "hand",
     "act": "主播把一疊稿子遞出去，對方伸手接過來。",
     "first": [
      [
       "lead",
       "seat",
       "stand_paper"
      ],
      [
       "tall",
       "deskR",
       "stand"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "stand"
      ],
      [
       "tall",
       "deskR",
       "stand_paper"
      ]
     ],
     "mid": [
      [
       "lead",
       "seat",
       "stand"
      ],
      [
       "tall",
       "deskR",
       "stand_paper"
      ]
     ],
     "lines": []
    }
   ]
  },
  {
   "id": "SC05",
   "n": 5,
   "title": "連續三段接成一段",
   "score": true,
   "chain": true,
   "gate": true,
   "ask": "三段接起來，看起來像同一顆鏡頭嗎？",
   "shoot": [
    "同一個鏡位連續三段，約 15 秒：繞耳機線、轉頭問便當到了沒、嘆一口氣收稿子。"
   ],
   "pass": {
    "machine": [
     "第三段的臉跟第一段比，還是同一個人。",
     "接點前後，顏色、亮度、頭的位置沒有跳。",
     "清晰度沒有一段比一段糊。"
    ],
    "eye": [
     "手機上正常速度連著看，沒有人提醒的話，你找不到接點在哪。"
    ]
   },
   "fix": [
    "顏色飄：後製把每一段對齊第一段。",
    "接點跳：把接點放在轉頭、眨眼、有人擋住鏡頭的時候。",
    "還是跳：丟掉前一段最後 17 格再接。",
    "越接越糊：每一段都回到核准的靜圖，或加社群的抗糊外掛。"
   ],
   "quit": "不拍連續長鏡頭，每個 cut 都換機位或換遠近。片子照樣做得出來，只是沒有一鏡到底的段落。",
   "ways": [
    {
     "key": "A",
     "label": "接尾幀靜圖",
     "note": "三段可以同時跑",
     "route": "win",
     "link": "still",
     "takes": 4
    },
    {
     "key": "B",
     "label": "接影片的最後一格",
     "note": "要等前一段跑完",
     "route": "win",
     "link": "take",
     "takes": 4
    },
    {
     "key": "C",
     "label": "接最後 0.9 秒的動作",
     "note": "連動作一起接，要等前一段跑完",
     "route": "win",
     "link": "motion",
     "takes": 4
    }
   ],
   "shots": [
    {
     "key": "wire",
     "label": "第一段：繞耳機線",
     "sec": 5,
     "cam": "B",
     "move": "hand",
     "act": "主播把耳機線繞成一圈，抬頭往畫面右邊問。",
     "first": [
      [
       "lead",
       "seat",
       "sit_down"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_right"
      ]
     ],
     "lines": [
      {
       "who": "lead",
       "how": "chat",
       "face": "right",
       "text": "欸，便當到了沒？",
       "at": 2.8
      }
     ]
    },
    {
     "key": "sigh",
     "label": "第二段：聽完嘆氣",
     "sec": 5,
     "cam": "B",
     "move": "hand",
     "act": "主播聽完回答，轉回來，嘆一口氣，靠到椅背上。",
     "first": [
      [
       "lead",
       "seat",
       "sit_right"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_back"
      ]
     ],
     "lines": [
      {
       "who": "off",
       "how": "chat",
       "face": "offr",
       "text": "到了，放在化妝間。",
       "at": 0.4
      },
      {
       "who": "lead",
       "kind": "breath",
       "text": "嘆一口氣",
       "at": 3.2
      }
     ]
    },
    {
     "key": "stack",
     "label": "第三段：收稿子",
     "sec": 5,
     "cam": "B",
     "move": "hand",
     "act": "主播坐直，低頭把剩下的稿子疊好。",
     "first": [
      [
       "lead",
       "seat",
       "sit_back"
      ]
     ],
     "last": [
      [
       "lead",
       "seat",
       "sit_down"
      ]
     ],
     "lines": [
      {
       "who": "lead",
       "how": "tired",
       "face": "down",
       "text": "好，等我五分鐘。",
       "at": 0.4
      }
     ]
    }
   ],
   "why_now": "上次就是敗在這裡，所以這層是總開關：過了才整夜批量，過了才談 LoRA。"
  }
 ],
 "checks": [
  {
   "key": "face",
   "label": "臉漂移",
   "by": "auto",
   "how": "每 6 格找一次臉，跟核准的臉比；再看從頭到尾有沒有越來越不像",
   "start": "相似度 0.363 以上算同一人，這是模型官方的門檻"
  },
  {
   "key": "age",
   "label": "年齡感跑掉",
   "by": "eye",
   "how": "把第一格和最後一格的臉放大，跟設定歲數擺在一起",
   "start": ""
  },
  {
   "key": "body",
   "label": "身體比例漂移",
   "by": "auto",
   "how": "兩個人站著時，用攝影棚的鏡頭位置把身高差換算成公分",
   "start": "跟設定差 5 公分以內"
  },
  {
   "key": "hand",
   "label": "手部錯誤",
   "by": "help",
   "how": "把手找出來、放大、排成一排給你掃過去",
   "start": ""
  },
  {
   "key": "cloth",
   "label": "衣物狀態錯誤",
   "by": "eye",
   "how": "首幀、中間、尾幀三格並排，旁邊寫這個 cut 該是什麼狀態",
   "start": ""
  },
  {
   "key": "scene",
   "label": "背景漂移",
   "by": "auto",
   "how": "跟空景圖比，扣掉人的位置，看哪裡多了、少了、移位了；也看有沒有閃爍",
   "start": "實測後定"
  },
  {
   "key": "text",
   "label": "文字亂碼",
   "by": "auto",
   "how": "找出空景圖上沒有的字",
   "start": "一出現就標"
  },
  {
   "key": "lips",
   "label": "嘴型不同步",
   "by": "auto",
   "how": "嘴動的節奏跟聲音的大小聲比。抓得到「沒在跟」和「慢半拍」，抓不到某個字的嘴形不對",
   "start": "差 3 格以內"
  },
  {
   "key": "motion",
   "label": "動作不連續",
   "by": "auto",
   "how": "看中間有沒有停格、跳格；跟前一個 cut 的接點有沒有跳；長度跟聲音一不一樣長",
   "start": "長度要完全一樣，其他實測後定"
  },
  {
   "key": "clean",
   "label": "太漂亮太乾淨",
   "by": "eye",
   "how": "這是品味，機器不判",
   "start": ""
  }
 ],
 "repairs": [
  {
   "when": "螢幕或紙上的字亂掉",
   "do": "那一塊貼上正確的圖",
   "rerun": "不用"
  },
  {
   "when": "背景的東西自己動、門多一扇",
   "do": "用空景圖蓋回人以外的地方。只有鏡頭不動時能這樣做",
   "rerun": "不用"
  },
  {
   "when": "顏色、亮度跟前一個 cut 不一樣",
   "do": "對齊前一個 cut 的顏色",
   "rerun": "不用"
  },
  {
   "when": "嘴固定早或晚幾格",
   "do": "把聲音平移對上",
   "rerun": "不用"
  },
  {
   "when": "畫面都好，只有嘴沒跟",
   "do": "用補嘴工具只重做嘴巴",
   "rerun": "不用"
  },
  {
   "when": "前半段好，後半段壞",
   "do": "剪到壞掉之前，後面接另一支或反應鏡頭",
   "rerun": "看情況"
  },
  {
   "when": "手壞掉",
   "do": "插一個手部特寫，或放大畫面避開",
   "rerun": "看情況"
  },
  {
   "when": "臉變成別人、衣服狀態錯、身高錯",
   "do": "修不了，照失敗分類的建議改設定再跑",
   "rerun": "要"
  }
 ],
 "lora": {
  "still": {
   "use": "出首尾幀靜圖時，臉和身材更穩",
   "base": "FLUX.2 klein 4B 的訓練版",
   "size": "512、768、1024 三種混著訓",
   "rate": "0.0001",
   "steps": 1500,
   "save": 250,
   "rank": 16,
   "from": "ai-toolkit 官方範例"
  },
  "video": {
   "use": "影片拍到一半，臉不要跑掉",
   "base": "MiniMax H3 首尾幀版",
   "size": "1024×1024",
   "rate": "0.0003",
   "steps": 500,
   "save": 100,
   "rank": 16,
   "from": "musubi-tuner 官方文件"
  },
  "pictures": {
   "total": 24,
   "seed": 10,
   "local": 14,
   "near": 8,
   "half": 8,
   "full": 8
  },
  "trigger": "zva01",
  "tests": [
   "臉：正面、斜側、側面、低頭",
   "表情：平常、僵笑、累",
   "全身：站著、坐著、走路",
   "換成襯衫，光線暗",
   "沒有叫她名字的路人"
  ],
  "seeds": 2,
  "compare": {
   "shots": 5,
   "takes": 4
  }
 }
};
