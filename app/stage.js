/* 走位：劇本的動作裡寫了「小安從門口衝到桌子右邊」，就照著把每個 cut 開始和結束的站位擺好。
   只認得這個場景站位表上的名字；沒寫位置的人留在原地。鏡頭拍不到的人不擺進去，所以從外面進來的人，首幀沒有他、尾幀才有；
   他在鏡頭外面講的話，方向改成畫面外。
   這裡只算，不碰畫面。擺得不對，到「分鏡」的站位改，改過就以你的為準。 */
(() => {
  const SD = window.SD;
  SD.SPREAD = [[0.42], [0.3, 0.7], [0.2, 0.5, 0.8]];         /* 自己拍的照片：一個人、兩個人、三個人各站在畫面的哪裡 */
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  /* 做什麼動作就擺什麼姿勢，前面的先算。後面那串是姿勢的代號，這個位置做得出來的第一個才用；都做不出來就不改 */
  const DOES = [
    [/湊[^，,]{0,8}耳|湊(過|近|到)(?![^，,]{0,6}(鏡頭|螢幕|畫面))|咬耳朵|(貼|靠)[^，,]{0,6}耳|在[^，,]{0,6}耳[邊旁]|(彎腰|俯身|彎下腰|彎下身)[^，,]{0,8}(說|講|湊|耳)/, ["lean_in"]],
    [/補妝|口紅|粉撲|撲粉/, ["sit_makeup"]], [/穿鞋|鞋帶|換鞋|套.{0,3}鞋/, ["sit_shoes"]], [/(拿|取|掛|挑).{0,6}(衣架|外套|衣服|襯衫)|衣桿/, ["stand_rail"]], [/脫.{0,4}外套/, ["jacket_a"]], [/捲.{0,3}袖/, ["sit_roll", "roll"]],
    [/(拆|拿掉|解開|夾|扯).{0,4}麥克風/, ["sit_collar"]], [/(摀|捂|掩|遮|蒙)(著|住|起|了)?[^，,]{0,3}(臉|眼)|臉[^，,]{0,6}埋|埋[^，,]{0,4}(手掌|手心|掌心|雙手|兩手|臉)|掩面|抱(著|住)?(頭|腦袋)|手機[^，,]{0,4}(按|貼|壓|蓋)[^，,]{0,3}(臉|額頭)/, ["sit_cover", "cover"]],
    [/(擦|抹|揩|拭)(了|著|掉|去)?[^，,]{0,5}(眼淚|淚|眼角|眼睛|臉|汗|鼻)|拭淚|揉[^，,]{0,4}(眼|太陽穴|額頭|鼻|臉)|(扶|撫)(著|住|了)?.{0,2}額|(摀|捂|掩|遮)(著|住|了)?.{0,2}嘴/, ["sit_wipe", "wipe"]], [/(按|壓|抱|捂|摀|抓|撫|摸|揉)(著|住|了)?[^，,]{0,3}(肚子|腹部|小腹|胃)/, ["sit_belly", "belly"]],
    [/(拿|握|舉|抓|捧|對)(著|起|住)?[^，,]{0,6}麥克風|(?<!沒有?|不|別)(唱歌|唱著|開唱)/, ["sit_mic", "mic"]], [/(講|打|接|聽).{0,3}電話|電話.{0,5}(耳|講)|手機[^，,]{0,5}耳/, ["sit_call", "phone_ear"]], [/(?<!沒有?|不|別)喝|抿.{0,2}口|(杯子|水瓶|水杯|水壺).{0,6}嘴/, ["sit_sip", "sit_drink", "sit_cup", "drink"]], [/(捧|握|端)(著|起)?.{0,5}(杯|咖啡|拿鐵)/, ["sit_cup", "drink"]], [/(?<!沒有?|不|別)吃(?!驚|力|虧|醋)|咬|扒.{0,4}(飯|便當)|塞進嘴|筷子|(攪|夾|吸)[^，,]{0,6}(麵|飯|菜)/, ["sit_eat", "eat"]],
    [/(看|盯|瞄|低頭)[^，,]{0,6}桌[上面]的?[^，,]{0,3}手機/, ["sit_down", "sit_head", "stand_down"]],
    [/(看|滑|低頭|盯|點|按|刷).{0,5}手機|手機.{0,6}(看|滑|點|打字)|(?<!沒有?|不)(抓|拿|搶|抽|握|捧|掏|舉)(?!向)(著|起|回|過|走|出|緊)?.{0,8}手機|手指(?![著向])[^，,]{0,10}螢幕|螢幕上[^，,]{0,8}(滑|點|敲|打字|跳動)|[點滑敲][^，,電]{0,3}螢幕|手機[^，,]{0,3}(拿|搶|抽|奪|抓)(起|走|過|回)/, ["sit_phone", "stand_phone"]], [/踮|(拿|取|搬|放|擺|塞|摸|找|掛).{0,8}(高處|上層|上面那層|最上|最高)/, ["reach_up", "hold_box"]], [/(搬|抱).{0,6}(箱|盒|資料|文件|紙)/, ["hold_box", "carry"]], [/(提|拎)(?![包袋箱]).{0,6}(便當|袋|箱|包)/, ["carry"]], [/招手|揮手|手[^，,]{0,7}揮動|比.{0,6}手勢|比(手畫腳|劃|畫)|手舞足蹈/, ["sit_wave", "wave"]],
    [/(抱|叉).{0,2}胸|叉著手/, ["sit_arms", "arms"]], [/鞠躬|(彎腰|低頭).{0,2}道歉/, ["bow"]], [/舉.{0,2}雙手|雙手舉|投降/, ["hands_up"]], [/(刷|掃).{0,4}(條碼|包裹)/, ["scan"]], [/拉花|倒.{0,3}牛奶|(做|煮|沖).{0,4}(咖啡|拿鐵)/, ["pour"]], [/槓.{0,6}肩|(扛|背|頂)(著|起)?.{0,5}槓|深蹲(?!架)/, ["bar_back"]], [/(握|抓|扶|調)(著|住)?.{0,5}槓/, ["bar_grip", "bar_back"]], [/推.{0,4}啞鈴|啞鈴.{0,4}(過頭|往上推)/, ["sit_press", "db_curl"]], [/(提|拎|拿|放下)(著|起|了)?.{0,5}啞鈴/, ["db_hang", "sit_curl"]], [/(舉|練)(著|起)?.{0,5}啞鈴|彎舉/, ["sit_curl", "db_curl", "db_hang"]], [/喘|撐.{0,3}膝/, ["sit_rest"]], [/寫黑板|黑板上寫|擦.{0,3}黑板|黑板擦/, ["write_board"]], [/(洗|沖).{0,3}(手|臉|碗|盤|菜|杯)/, ["wash"]], [/(煮|燙|撈|切|盛|炒).{0,3}(麵|菜|湯|肉|滷味|豆干|海帶|料)|剁/, ["counter"]], [/按.{0,6}(鍵|鈕|密碼|機器)/, ["press"]],
    [/趴.{0,4}(桌|睡)|睡著/, ["sit_nap"]], [/(托|支|撐)(著|住)?[^，,]{0,3}(下巴|腮|臉頰|臉|頭)/, ["sit_chin"]], [/打字|敲鍵盤|用電腦/, ["sit_type"]], [/(寫|抄|簽|改|填).{0,6}(字|考卷|名|筆記|作業|單|表)|筆[^，,]{0,8}(劃|畫|寫|圈)|[劃畫圈]線|蓋.{0,3}章/, ["sit_write", "counter", "sit_down"]], [/背.{0,2}靠.{0,4}欄杆/, ["back_rail"]], [/靠.{0,4}欄杆/, ["lean_rail"]],
    [/(?<!(被|挨|捱|吃)[^，,]{0,14})(巴掌|耳光)/, ["slap", "sit_reach"]],
    [/(遞|塞)(給|到|向|過|進|上|出|來|了)|伸(出|過|長)?[^，,腰]{0,3}手(?!機)|(接|拿)過(?!來|去|手機)|接住|(拍|搭|推|碰|戳|拉|扯)(了|著|住|開)?[^，,桌]{0,8}(肩|手臂|手肘|袖|背(?!景))|推開|指(著|向|了指)/, ["sit_reach", "reach"]],
    [/(拍|捶|搥)(在|到|上|了)?(?!拍)[^，,]{0,4}(桌|櫃檯)|(桌|櫃檯)[^，,]{0,3}一(拍|捶|搥)/, ["slam", "sit_hands"]],      /* 拍桌常常是整場最重的一下：站的地方前面沒有桌子（講台上）也要看得到 */
    [/手.{0,5}(撐|按|壓|放).{0,4}(桌|櫃檯)|(撐|抓|扶)(著|住|緊)?.{0,3}(桌|櫃檯)|(按|壓)(在|到|上|住)?.{0,4}(桌|櫃檯)|(桌|櫃檯)[^，,]{0,3}一(撐|壓|按)/, ["stand_desk", "counter", "sit_hands"]],
    [/(收|整理|數|點).{0,5}(稿|講義|文件|資料|考卷|單據|單子|鈔|零錢)|翻[^，,過]{0,6}(紙|頁|報表|文件|資料|筆記|雜誌|書|找)|手指[^，,]{0,8}(紙|頁|報表|稿|文件)/, ["sit_down", "stand_paper"]], [/靠.{0,8}椅背|往後(靠|仰)/, ["sit_back"]], [/(轉|回)頭.{0,4}後/, ["sit_turn"]], [/低頭|看稿|對稿|翻.{0,4}稿|盯著稿/, ["sit_down", "sit_head", "stand_down"]],
    [/(轉|看|瞄|望|瞪|撇).{0,6}左/, ["sit_left"]], [/(轉|看|瞄|望|瞪|撇).{0,6}右/, ["sit_right"]], [/(拿|抓|握|捧|抱|夾)(著|起|了)?[^，,]{0,8}(紙|稿|報表|文件|資料|單子|考卷|講義|企劃|合約|名單|信封|雜誌|帳單|菜單|傳單|地圖|書(?!包)|存摺|支票|收據|證件|照片|名片|卡片|信用卡|鈔票)|(看|盯|讀|唸)(著|了)?[^，,她他]{0,4}手(上|裡|中)的[^，,]{0,5}(紙|稿|報表|文件|資料|單子|考卷|講義|企劃|合約|名單|信封|雜誌|帳單|菜單|傳單|地圖|書(?!包)|存摺|支票|收據|證件|照片|名片|卡片|信用卡|鈔票|信)/, ["sit_hold", "hold"]], [/(身體|上半身|上身|整個人)[^，,]{0,6}前(傾|湊|壓|靠|探)|往前(傾|湊(?!到)|探)|前傾|傾身/, ["sit_fwd", "fwd"]]
  ];
  /* 人真的有移動。「把稿子翻過來」「拿走」「走音」是東西在動，不是人；「走道」「走廊」是地方 */
  const GO = /衝|闖|鑽|溜進|溜到|進來|踏進|繞|退(到|回|後|開)|湊(過|近|到)|[經路]過|跑(?!馬)|(?<![吹拿抽撕搶收帶拔撥搬端])走(?!神|音|調|樣|道|廊)|(?<![翻轉拿遞伸看望推挪丟撥抬傳搬端])過[來去]/, RISE = /站起來|站了起來|站起身|站直|起身|跳起來/, SIT = /坐下|坐回|坐到|坐進|坐了下/, SAT = /坐(?!下來?過)|蹲|癱|窩在/, OUT = /(離開|走出|跑出|退出|衝出|閃出|走掉|跑掉|縮回).{0,4}(畫面|鏡頭|去)?|出鏡|(退|走|跑|閃|躲|縮|移|溜|繞|站)[^，,從由]{0,3}[到去往向回]了?(畫面|鏡頭)外/;
  /* 做完就會回到平常樣子的小動作，要開口的時候頭會抬起來。撐著桌子、抱胸、滑手機這種會一直維持 */
  const BRIEF = new Set(["sit_down", "sit_left", "sit_right", "sit_sip", "sit_drink", "sit_eat", "eat", "sit_head", "stand_down", "sit_collar", "sit_shoes", "sit_turn", "sit_write", "scan", "wave", "sit_wave", "bow", "stand_paper", "slap", "reach", "sit_reach", "wipe", "sit_wipe"]), TURN = { left: "sit_left", right: "sit_right", down: "sit_down" };
  /* 只撐一個 cut 的：下一個 cut 沒再寫，就回到平常的樣子。手上拿著的東西（紙、麥克風）會一直拿著 */
  const ONCE = new Set(["reach", "sit_reach", "wipe", "sit_wipe", "cover", "sit_cover", "fwd", "sit_fwd", "slam", "slap", "wave", "sit_wave", "bow", "scan"]);
  /* 一段動作最後擺成什麼。東西自己在動的（手機在桌上震動）、已經放下的、停住的，那一小句不算；低頭或轉頭之後又抬起頭、轉回鏡頭，頭就是正的。
     回傳姿勢的代號；全部都是東西在動，回傳 null，這段不是在講人。沒講到動作（「她愣住」）回傳空的，stop 是說了要停、要放下、要抬頭 */
  const THING = /(手機|電話|鬧鐘|對講機|門鈴|鈴聲|警報)[^，,拿抓接看滑按]{0,8}(響|震|亮起|跳出)/;
  /* 放下了（DROP），或是停下來了（QUIT 多這幾種） */
  const DROP = /放下(?!.{0,4}(啞鈴|槓))|放回|收起來?|收好|收進|擱下|擱到|丟下|(手機|電話|話筒|麥克風|筆|杯子?|水瓶|印章|紙|稿|報表|文件|資料|單子|考卷|講義|企劃|合約|名單|信封|雜誌|帳單|菜單|傳單|地圖|書(?!包)|存摺|支票|收據|證件|照片|名片|卡片|信用卡|鈔票)[^，,]{0,5}(往|放到|放在|丟到|丟在|摔到|摔在|擱在)(?![^，,]{0,3}[耳嘴臉眼胸])|掛[掉斷上了].{0,3}電話|電話.{0,2}掛/, QUIT = new RegExp(DROP.source + "|(打字|敲|寫|滑|點|手指|手)[^，,]{0,8}停(?!在半空)|停下?(打字|敲|寫|滑|動作)|從(鍵盤|手機|螢幕)[^，,]{0,4}[拿移離]開");
  const HANDS = /phone|type|write|hold|mic|paper|eat|drink|sip|carry/, what = (x) => (/手機|電話|話筒|麥克風|筆|杯|水|咖啡|印章|紙|稿|報表|文件|資料|單子|考卷|講義|企劃|合約|名單|信封|雜誌|帳單|菜單|傳單|地圖|書(?!包)|存摺|支票|收據|證件|照片|名片|卡片|信用卡|鈔票|包/.exec(x) || [""])[0];
  const UP = /抬(起|了)?頭|頭[^，,低]{0,5}抬|(轉|看|望|移|飄)回[^，,]{0,3}(鏡頭|攝影機|前方|前面|正面)|轉回(頭|來)/, NOD = new Set(["sit_down", "sit_left", "sit_right", "sit_head", "stand_down", "sit_turn"]);
  /* 手機在手上：看著它（sit_phone、stand_phone），或頭抬起來（後面多 _up）。放在耳邊講電話的不算 */
  const TEL = /(^|_)phone(_up)?$/, RAISED = ["sit_phone_up", "phone_up"], GLUED = /頭也?[沒不]抬|[沒不]抬頭|[沒不]有?離開|一直|不停|盯/;
  const doing = (part) => {
    const all = part.split(/[，,、]/).filter((x) => x.trim()), own = all.filter((x) => !THING.test(x)), left = own.filter((x) => !QUIT.test(x));
    if (all.length && !own.length) return null;
    const hit = DOES.find(([w]) => w.test(left.join("，"))), k = hit ? left.findIndex((x) => hit[0].test(x)) : -1;
    const up = left.some((x, i) => (i > k && UP.test(x)) || (i === k && UP.test(x.split(hit[0]).pop())));
    /* 「按了幾下手機，然後把手機放在桌上」：先做、後來才放下，最後手上是空的 */
    const done = hit && HANDS.test(hit[1][0]) && own.slice(own.indexOf(left[k]) + 1).some((x) => DROP.test(x) && (!what(x) || left[k].includes(what(x))));
    /* 「拿著手機，抬起頭」：手機還在手上，頭是抬起來的 */
    return { does: !hit || done || (up && NOD.has(hit[1][0])) ? [] : up && TEL.test(hit[1][0]) ? RAISED : hit[1], stop: left.length < own.length || up, up, drop: own.some((x) => DROP.test(x)), till: k < 0 ? 0 : part.indexOf(left[k]) + left[k].length };
  };
  /* 開頭是名單以外的人（路人、有人、導播）或東西（門、燈）：是他們在動，不是前面講到的那個演員 */
  const NOT = "[^，,衝跑走站坐看拿到在從往向對把被跟她他]", OTHER = new RegExp("^\\s*(" + NOT + "{0,6}?(路人|有人|某人|[一兩幾另][個位名群]?" + NOT + "{0,4}人|大家|眾人|工作人員|攝影師|攝影大哥|導播|導演|助理|場記|化妝師|記者|警察|醫生|護士|老師|學生|同學|老闆|店員|店長|客人|顧客|訪客|外送員|司機|阿姨|阿伯|大叔|小孩|男人|女人|男子|女子|朋友|同事|主管|經理|行員|保全|警衛)(們)?(?!的位子|後面|前面|旁邊)|(大門|門|燈|電視|螢幕)(?![口後邊旁前外])|窗外|外面|時鐘|冷氣|音樂|背景|門鈴|鈴聲)");
  /* 從別人手上拿走 */
  const TAKE = /(拿|搶|抽|奪|抓|接)(走|過|回|去|來).{0,12}手機|手機[^，,]{0,3}(搶|抽|奪|拿)(走|過|回|去)/;
  /* 要站在那個東西前面才做得出來的動作：沒寫走過去，人也要在那裡 */
  const BOUND = new Set(["write_board", "wash", "pour", "scan"]);
  const HUMAN = /(員|客人|訪客|警衛|另一位|的人)$/;                    /* 「二號窗口的行員」是位置的名字，也像在講人：前面有「到、在、從」才算位置 */
  const FROM = /(從|由|離開)\s*$/, TO = /(到|在|回|往|向|進|坐|站|停|靠|近|過|來|上)[了著]?\s*$/, LOOK = /(看|望|瞄|瞪|盯|指|轉|朝|對)(?![^，,]{0,2}(走|跑|衝|退|閃|躲))[^，,]{0,3}\s*$/, THEN = /^[^，,]{0,2}(走|跑|衝|過去|靠)/, BESIDE = /^的?(身邊|旁邊|身旁|面前|身後|前面|後面|對面|耳[邊旁朵]|[左右](邊|側|手邊))/;
  /* 「小安在畫面外左邊揮手」：人不在畫面裡，不要擺進去。「在畫面外喊了一聲，衝進來」後來有進來，不算 */
  const AWAY = /在(畫面|鏡頭)外|^\s*(畫面|鏡頭)外/, COMES = /進(來|畫面|鏡頭)|[衝跑走][進到過]|過來/, EYES = /(看|望|瞄|瞪|盯|指|轉|朝|對)[^，,]{0,5}$/, GAZE = /(看|望|瞄|瞪|盯|轉|朝|面對|對上|對著|遞|塞|交給|拿給|拍|搭|推|指|接過|抓住|拉)[^，,]{0,5}$/;
  /* 是別人走，不是他：「看著小安走出去」「叫阿德過來」。「瞪了她一眼離開」「不等她回答就走出去」還是他 */
  const LETS = (all) => new RegExp("(?:看|望|盯|瞪|送|讓|叫|請|等|要|命)[^，,]{0,4}?(" + all + ")(?![^，,]{0,5}(?:一眼|一下|一會|一聲|完|後|就|便|再|才))[^，,]{0,6}$");
  /* 講到哪一邊：左就是畫面的左邊。「看左邊」不算 */
  const sideOf = (part) => { for (const m of part.matchAll(/([左右])(?:邊|側|方|手邊)/g)) if (!EYES.test(part.slice(0, m.index))) return m[1] === "左" ? "l" : "r"; return ""; };

  /* 沒有特別動作的樣子，頭可以轉過去看人；手上在忙的（打字、洗手、講電話）不轉 */
  /* 存摺、證件這種小東西，只有寫到的那個 cut 看得到拿著。一路拿著的話，後面寫「低頭看螢幕」就擺不出來 */
  const SMALL = /存摺|支票|收據|證件|照片|名片|卡片|信用卡|鈔票/, SHEET = /紙|稿|報表|文件|資料|單子|考卷|講義|企劃|合約|名單|信封|雜誌|帳單|菜單|傳單|地圖|書(?!包)/;
  const CARRY = new Set(["hold", "sit_hold", "mic", "sit_mic", "carry", "hold_box", "phone_up", "sit_phone_up"]);      /* 拿著的東西，走到別的地方還是拿著 */
  const LEVEL = new Set(["sit_read", "sit_hands", "sit", "stand", "stand_talk"]), HEADS = new Set(["sit_left", "sit_right", "sit_desk_l", "sit_desk_r", "sit_look_l", "sit_look_r", "look_l", "look_r"]), turnBy = (a) => ((((a + 180) % 360) + 360) % 360) - 180;

  /* 平常會怎麼叫那些位子。全名在場景表上（「第一張桌靠門的位子」「麵攤後的老闆」），沒有人會那樣寫。冒號後面是位置的代號，好幾個的照順序挑空的；
     坐著的挑有椅子的，站著的挑沒有椅子的。場景表上的位置拿掉了，這裡要跟著改（tests/stage.js 會擋） */
  const CALL = {
    SET01: "主播台、播報台、主播桌：seat seat2；主播台前、播報台前、桌子前：front；主播台旁、主播台邊、播報台旁、播報台邊、桌子旁、桌子邊：deskR deskL；主播台後、播報台後：seat behind；攝影機後、鏡頭旁：crew；門邊、門旁：door；化妝台、鏡子前：vanity；衣桿：rail",
    SET11: "講台、講桌：teach；黑板：board；窗邊、靠窗的位子：win；第一排：front；最後一排、後排：last；中間的位子：mid；座位：mid midr front last win；門口：fdoor bdoor；前門：fdoor；後門：bdoor；走道：aisle；欄杆：rail rail2",
    SET12: "洗手台、鏡子前：wash wash2；隔間：stall；門口：gate；走道：mid；最裡面、牆邊：wall",
    SET13: "沙發、會客沙發：guest guest2；門口、門邊、門旁：door；影印機：copy copy2；走道：aisle；老師的位子：t1；組長的位子：boss；座位、辦公桌：t1 t2 t3；桌邊：side",
    SET21: "二號窗口：cust teller；三號窗口：cust2 teller2；窗口、櫃檯：cust cust2 teller teller2；櫃檯後、櫃檯裡：teller teller2；等候椅、等候區：wait wait2；門口：door；提款機：atm atmq；抽號機、號碼機：num；保險櫃檯：insc insc2；主管的位子：boss",
    SET31: "櫃檯：visitor recep；櫃檯前：visitor；櫃檯後、櫃檯裡：recep；沙發、會客沙發：sofa sofa2；門口、門邊、門旁：gdoor；電梯前：wait lift；電梯口：lift；電梯、電梯裡：liftin；走道：aisle；茶水間、茶水櫃：tea tea2；座位、辦公桌：desk1 desk2 desk3；靠窗的位子：desk3；靠牆的位子：desk2；主管的位子：boss；主管室：bossv；倉庫：store store2",
    SET41: "櫃檯：cust cust2；櫃檯後、櫃檯裡：clerk clerk2；門口：gdoor；寄件台：pack；報到機：kiosk；貨架、架子：aisle2；走道：aisle aisle2 aisleR；小凳子、凳子：eat；收貨區：back；店外：out；機車：bike",
    SET51: "櫃檯、收銀台：order queue；櫃檯後、櫃檯裡、收銀台後、收銀機後：reg；吧台、咖啡機：bar；烤箱：oven；取餐台：pick；門口：door；窗邊、高腳凳、窗邊的高腳凳：win win2；窗邊的位子：win win2 arm；長桌：long long2；皮長椅、長椅：sofa；沙發：sofa arm arm2；皮椅、單人沙發：arm arm2；靠牆的位子：sofa chair；圓凳：rest；置物櫃：locker；店外：side",
    SET61: "門口：gate；啞鈴椅、椅子：bench bench2；臥推椅：press press2；跳箱：box；飲水機：water；深蹲架：squat；史密斯機：smith；啞鈴架：rack",
    SET71: "第一張桌、門口那桌、靠門那桌：near near2；第二張桌、靠牆那桌、裡面那桌：eat eat2；左邊那桌：left left2；騎樓那桌、外面那桌：arc arc2；麵攤後、麵攤裡、攤子後、攤子裡、攤頭後、攤位後：boss pot；麵攤前、攤子前、攤頭前、攤位前：cust line；湯鍋：pot；門口：gate；水槽：wash；冰箱：ice；騎樓：line arc arc2；馬桶：wc；洗手台：wcwash；廁所門口：wcout；廁所、廁所裡：wcin"
  };
  SD.ST.calls = (id) => (CALL[id] || "").split("；").filter(Boolean).flatMap((x) => { const [names, ids] = x.split("："); return names.split("、").map((name) => ({ name, any: ids.split(" ") })); });
  /* 坐在那裡；東西放過去、手伸過去、撞到碰到看到（人沒有過去）；端著、送著東西過去（人站在旁邊） */
  const SITS = /[坐癱窩躺][在到進回上下了著]{0,3}\s*$/, LAY = /([放擺擱丟甩扔塞掉留]|手(?!機)|[頭臉][靠枕埋貼抵])[^，,走跑衝坐站]{0,4}$|把[^，,走跑衝坐站]*[往向]$|[撞碰踢摸看聽拿找敲拍打想說講聊提]到$/, BRING = /[端送搬拿捧提][^，,]*$/, CHAIR = /[坐癱窩]/;
  /* 「F001 和 F019 坐在沙發上聊天」是兩個人都坐著：拆成一人一句。「跟」也可能是對他做什麼（跟他要手機），所以後面是走、坐、在哪裡、吃喝、看手機才拆 */
  const AND = "\\s*[和跟與、]\\s*", BOTH = "\\s*(?:一起|同時|並肩|面對面|[兩三]個?人|各自|都|也|正)*\\s*(?=[坐站走衝跑躲蹲靠躺趴窩擠在從吃喝滑低]|看著?手機)";

  /* 一段動作拆成一句一句：誰、從哪、到哪、擺什麼姿勢。last 是上一個被提到的人，「她」「他」就是這個人 */
  const read = (text, names, spots, sexOf, last) => {
    const spotted = spots.length ? new RegExp(spots.map((x) => esc(x.name)).join("|"), "g") : /$^/g;
    const find = new RegExp([...names, ...spots].map((x) => esc(x.name)).sort((a, b) => b.length - a.length).concat("[她他]").join("|"), "g"), out = [];
    let ghost = false;                                                         /* 前一句是別人在動：接下來沒寫是誰的，也還是他 */
    const isName = (x) => names.some((n) => n.name === x) && !spots.some((n) => n.name === x), all = names.map((x) => esc(x.name)).sort((a, b) => b.length - a.length).concat("[她他]").join("|");
    /* 逗號後面換了一個人，就是另一件事：「林主播坐著，小安站在她旁邊」是小安站著，不是林主播 */
    const clauses = (t) => { const l = []; let from = 0; for (const m of t.matchAll(/[，,]\s*/g)) { const next = m.index + m[0].length, hit = [...t.slice(next).matchAll(find)][0]; if (hit && !hit.index && isName(hit[0])) { l.push(t.slice(from, m.index)); from = next; } } return [...l, t.slice(from)]; };
    const pair = new RegExp("^\\s*((?:" + all + ")(?:" + AND + "(?:" + all + "))+)" + BOTH), each = (t) => { const m = pair.exec(t); return m ? [...m[1].matchAll(new RegExp(all, "g"))].map((n) => n[0] + t.slice(m[0].length)) : [t]; };
    const lets = LETS(all), firstOf = (w, t, own) => [...t.matchAll(new RegExp(w, "g"))].find((x) => { const m = lets.exec(t.slice(0, x.index)); return !m || m[1] === own; });      /* 他自己走、自己離開的那幾個字 */
    let lead = null;                                                           /* 一人一句的那幾句唸完，後面的「她」還是指第一個人 */
    for (const line of String(text || "").split(/[。；;！!]/)) for (const l of clauses(line).map(each)) for (let [k, part] of l.entries()) {
      if (k) lead = lead || last; else if (lead) { last = lead; lead = null; }
      let who = null, a = "", b = "", any = null, left = null, opp = false, same = false, near = "", by = "", gap = null, seat = "", eye = "", eyed = 0, aside = false, spot = -1;
      /* 「畫面外有人敲門，林主播抬頭」：畫面外那個不是演員，跳過那半句 */
      if (/^\s*(畫面|鏡頭)外/.test(part) && !new RegExp("^\\s*(畫面|鏡頭)外[面頭]?的?([左右][邊側方]?)?[的，,、：:（(\\s]{0,2}(" + all + ")").test(part)) { part = part.replace(/^[^，,]*[，,]?/, ""); if (!new RegExp("^\\s*(" + all + ")").test(part)) continue; }
      const other = !spots.some((s) => s.mark && !HUMAN.test(s.name) && part.trim().startsWith(s.name)) && OTHER.exec(part), first = part.search(new RegExp(all));
      if (other && (first < 0 || first >= other[0].length || !isName((new RegExp(all).exec(part) || [])[0]))) { part = part.replace(/^[^，,]*[，,]?/, ""); ghost = true; if (!new RegExp("^\\s*(" + all + ")").test(part)) continue; }
      if (new RegExp(all).test(part)) ghost = false; else if (ghost) continue;
      const was = last, far = AWAY.exec(part), tail = far ? part.slice(far.index + far[0].length) : "";
      for (const m of part.matchAll(find)) {
        const before = part.slice(0, m.index), after = part.slice(m.index + m[0].length), n = names.find((x) => x.name === m[0]), place = FROM.test(before) || TO.test(before), s = (place || !(n || HUMAN.test(m[0]))) && spots.find((x) => x.name === m[0]);
        if (!s && !n && !/^[她他]$/.test(m[0])) continue;
        if (!s) {
          /* 在畫面外的是誰：「在畫面外的小安」是後面那個，不然就是前面最近的那個。「畫面外，小安在敲門」是第一個提到的 */
          if (far && n && (m.index < far.index || !gap || /(畫面|鏡頭)外[^，,]{0,4}的$/.test(before))) gap = n.id;
          /* 一句話的第一個人是做動作的人，後面提到的是他看的、碰的 */
          if (n) { who = who || n.id; if (who === n.id) last = n.id; else { by = by || n.id; if (TO.test(before) && BESIDE.test(after)) { near = n.id; spot = m.index; opp = /^的?(對面|面前)/.test(after); } if (GAZE.test(before)) { eye = n.id; eyed = m.index; } } } else if (who && was && was !== who && GAZE.test(before)) { eye = was; eyed = m.index; } else if (who && was && was !== who && TO.test(before) && BESIDE.test(after)) { near = by = was; spot = m.index; opp = /^的?(對面|面前)/.test(after); } else if (!who && last && (sexOf(last) || (m[0] === "她" ? "F" : "M")) === (m[0] === "她" ? "F" : "M")) who = last;
          continue;
        }
        const own = before.split(/[，,、]/).pop(), call = s.any && !s.mark, sits = SITS.test(before) || (call && s.first && /在\s*$/.test(before) && !/^的?[旁前後側邊身]/.test(after) && !/站/.test(part)) || (call && SIT.test(part));
        if (call && LAY.test(own)) continue;
        if (FROM.test(before)) { a = s.id; left = s.any; } else if (LOOK.test(before) ? THEN.test(after) : TO.test(before) || THEN.test(after)) { b = s.id; spot = m.index; aside = call ? !sits && (s.seat || BRING.test(own)) : /^的?(旁邊?|前面|後面|身邊)/.test(after); any = sits || call ? s.any : null; same = !!s.mark; if (/[坐癱窩][在到進回上下]*[了著]?\s*$/.test(before)) seat = s.id; }
      }
      who = who || last;
      if (!who || !part.trim()) continue;
      const side = a ? "" : sideOf(part.replace(spotted, "")), away = far && !COMES.test(tail) ? gap || who : "";
      if (away) out.push({ who: away, away: true, side: { 左: "l", 右: "r" }[(/^[面頭的]*([左右])(?!手|腳|眼)/.exec(tail) || [])[1]] || "" });
      if (away === who) continue;
      by = by || (names.find((x) => x.id !== who && line.includes(x.name)) || {}).id || "";
      /* 「盯著小安手上的紙」：紙在別人手上，不要讓看的人也拿著。用一樣長的記號蓋掉，後面算第幾個字才不會跑掉 */
      const did = doing(part.replace(new RegExp("((?:看|望|瞄|瞪|盯|轉|朝|對|指)[^，,]{0,5}?(" + all + ")的?)(手[上裡中][^，,、]*)", "g"), (m, a1, n, b1) => ((names.find((x) => x.name === n) || {}).id === who ? m : a1 + "〇".repeat(b1.length))));
      if (!did) continue;
      /* 先低頭、後來眼睛轉向誰：最後是看著那個人。手上拿著東西的，拿著它轉過去 */
      if (eye && UP.test(part.slice(eyed))) eye = "";                                             /* 「轉頭看向小安，又轉回鏡頭」：最後看的是鏡頭 */
      const late = eye && eyed >= did.till, rest = part.slice(did.till), way = (CARRY.has(did.does[0]) || TEL.test(did.does[0])) && !UP.test(rest.split(/[左右]/).slice(1).join()) ? (/(轉|看|瞄|望|瞪|撇)[^，,]{0,6}([左右])/.exec(rest) || [])[2] : "";
      const does = late && NOD.has(did.does[0]) ? [] : (late || way) && TEL.test(did.does[0]) ? RAISED : did.does;
      /* 走掉了沒：「站在講台上，把考卷收好，從前門口走出去」的講台是他本來站的地方，門口是他走出去的方向，不是從門口走到講台。
         「離開講台，走到小安旁邊」後來有地方去，不算。「站在門口，看著小安走出去」走的是小安 */
      const own = (names.find((x) => x.id === who) || {}).name, exit = firstOf(OUT, part, own), goes = firstOf(GO, part, own), gone = !!exit && spot < exit.index;
      const door = (id) => id && /門|入口|電梯/.test((spots.find((x) => x.id === id) || {}).name || ""), to = gone ? (door(a) && a) || (door(b) && b) || "" : "", verb = Math.min(...[exit, goes].map((x) => (x ? x.index : part.length))) % part.length;      /* 從第幾個字開始走 */
      const turn = does[0] === "sit_left" || way === "左" ? "l" : does[0] === "sit_right" || way === "右" ? "r" : "";
      out.push({ who, from: to === a ? "" : a, to: b, exit: to, pre: part.slice(0, verb).split(/[，,、]/).slice(0, -1).join("，"), early: did.till > 0 && did.till <= verb, any, left, same, next: aside, near, opp, chair: CHAIR.test(part), by, seat, turn, eye: turn ? "" : eye, take: TAKE.test(part), stop: did.stop, up: did.up, drop: did.drop, glue: GLUED.test(part), brief: /hold$/.test(does[0]) && SMALL.test(part) && !SHEET.test(part), down: /down$|head$/.test(does[0]) && !/稿|紙|書|文件|報表|筆記|資料|桌/.test(part), side: away ? "" : side, go: !!goes || !!(a && b), lean: DOES[0][0].test(part), rise: RISE.test(part) && !SIT.test(part.split(RISE).pop()), full: /接|拿|抱|抓|遞|穿|捧/.test(part), sit: SIT.test(part), sat: SAT.test(part), stand: (aside || /站(在|著|到|定|住)/.test(part)) && !SIT.test(part) && !SAT.test(part), gone, does });
    }
    return { moves: out, last: lead || last };
  };

  /* 整場走一遍，把每個 cut 的站位（block）和畫面裡有誰（who）填好。回傳要提醒的事：走到這個機位拍不到的地方。
     K 是場景（SD.kit）。自己拍的照片沒有站位表，只算誰一開始就在、誰走進來，位置平均排開。alias 是劇本裡的叫法 → 角色編號（「主播」就是「林主播」） */
  /* log：給一個空的陣列，會記下每個 cut 裡誰動了、從第幾秒開始（看分鏡用） */
  SD.stage = (scene, acts, people, K, alias = {}, ratio = "", trial = false, log = null) => {
    const raw = trial ? [] : scene.lines.map((l) => ({ ...l }));                                  /* 排的時候會改「朝哪邊講」，試排要用原本的 */
    const notes = [], cams = K ? K.S.cams : [], marks = K ? K.S.marks : [], room = (id) => (cams.find((c) => c.id === id) || {}).room || "", mark = (id) => marks.find((m) => m.id === id), short = (m) => m.name.split(/[，,]/)[0];
    const names = [...people.filter((p) => p.name).map((p) => ({ id: p.id, name: p.name })), ...Object.entries(alias).filter(([n, id]) => n && id && !people.some((p) => p.name === n)).map(([name, id]) => ({ id, name }))];
    const spots = marks.filter((m, i) => marks.findIndex((x) => short(x) === short(m)) === i).map((m) => ({ id: m.id, name: short(m), mark: true })), sexOf = (id) => (people.find((p) => p.id === id) || {}).sex, tall = (id) => (people.find((p) => p.id === id) || {}).height || 165;
    for (const x of K ? SD.ST.calls(K.S.id || "SET01") : []) { const same = spots.find((s) => s.name === x.name); if (same) same.any = x.any; else if (x.any.every(mark)) spots.push({ ...x, id: x.any[0], first: !!mark(x.any[0]).sit, seat: x.any.every((id) => mark(id).sit) }); }      /* seat：全部都是椅子，站著的人就站在旁邊 */
    const poses = (m) => K.poses(m).map((p) => p.key), now = new Map(), far = (a, b) => Math.hypot(mark(a).at[0] - mark(b).at[0], mark(a).at[1] - mark(b).at[1]);
    /* 同一種位置才能互相頂替：座位換座位、桌子左邊換桌子前面。行員不會跑去客人那邊，客人也不會坐到行員的椅子上 */
    const ROLE = /(行員|店員|人員|專員|客人|訪客|教練|警衛)$/, kind = (id) => { const n = short(mark(id)); return (ROLE.exec(n) || /座位$/.exec(n) || [n.replace(/的?(左邊|右邊|前面?|後面|旁邊.*|另一.*|對面)$/, "")])[0]; }, kin = (a, b) => kind(a) === kind(b) || (far(a, b) <= 1.2 && !ROLE.test(kind(a) + "｜" + kind(b)) && !ROLE.test(kind(a)));
    /* 這個人在這個 cut 裡最後一句在鏡頭前講的話 */
    const says = (c, id) => SD.linesIn(scene.lines, c.in, c.out).filter((l) => l.kind === "say" && l.who === id && !l.face.startsWith("off")).pop();
    /* 旁白和心裡的話（offm）別人聽不到：不算在對話裡，沒有人會轉頭去聽。整個 cut 只有這種話，就照上一句：兩個人本來看著對方，還是看著對方 */
    const inCut = (c) => { const l = SD.linesIn(scene.lines, c.in, c.out).filter((x) => x.kind === "say"), said = l.filter((x) => x.face !== "offm"), was = !said.length && l.length > 0 && order.filter((x) => x.at < c.in).pop(), from = was && scene.cuts.find((x) => was.at >= x.in && was.at < x.out); return from && from.cam === c.cam ? [was] : said; }, order = [...scene.lines].filter((l) => l.kind === "say" && l.face !== "offm" && (l.who || l.name)).sort((a, b) => a.at - b.at);
    /* 這句是對誰講的：劇本寫了「（對小安）」就是他（to，不在選角板上的寫名字），他不在畫面裡就不看別人；沒寫的，台詞裡叫了名字的那個人；不然是上一個講話的人，沒有就下一個；都不知道，旁邊只有一個人就是他。
       here(編號) 問那個人現在在哪裡：在畫面裡、在畫面外但知道站哪，都算；人不在就換下一個猜。回傳 here 給的，或 { side }：只知道聲音從畫面哪一邊來 */
    const partner = (line, seen, here) => {
      if (line.to && line.to !== line.who) { const off = order.find((x) => (x.who || x.name) === line.to && /^off/.test(x.face)); return here(line.to) || (off ? { side: off.face === "offr" ? "r" : "l" } : null); }
      const k = order.indexOf(line), other = (x) => x.who !== line.who || (!x.who && x.name !== line.name), called = names.find((n) => n.id !== line.who && n.name.length > 1 && (line.text || "").includes(n.name));
      for (const [x, next] of [[called && { who: called.id, face: "" }], [order.slice(0, Math.max(0, k)).reverse().find(other)], [order.slice(k + 1).find(other), true]]) {
        if (!x || (next && !seen.includes(x.who) && !/^off/.test(x.face))) continue;                     /* 還沒開口、也還沒進畫面的人：這句是自言自語，不要看著空的地方 */
        const at = x.who && here(x.who);
        if (at) return at;
        if (/^off/.test(x.face)) return { side: x.face === "offr" ? "r" : "l" };
      }
      const rest = seen.filter((id) => id !== line.who);
      return rest.length === 1 ? here(rest[0]) : null;
    };
    /* 這個 cut 裡誰看著誰：開口的人看對方，對方也看他。對著鏡頭播報的人，旁邊有人講話也不轉頭。end 是看結束那一刻 */
    const gaze = (c, id, end) => {
      const l = inCut(c), mine = l.filter((x) => x.who === id && !x.face.startsWith("off")), line = end ? mine[mine.length - 1] : mine[0];
      if (line) return { line };
      const heard = l.filter((x) => x.who !== id), to = end ? heard[heard.length - 1] : heard[0], own = order.filter((x) => x.who === id && x.at < c.out).pop() || order.find((x) => x.who === id);
      return to && own && own.face !== "cam" ? { line: to, listen: true } : {};
    };
    /* 沒有特別動作的時候：坐的位置坐著，站的位置站著，有講話就是站著講話，講話轉頭的就轉頭 */
    const rest = (m, talk, up) => { const ok = poses(m), l = m.sit && !up ? [talk && TURN[talk.face], "sit_read", "sit_hands", "sit"] : [talk ? "stand_talk" : "stand", "stand"]; return l.find((k) => ok.includes(k)) || ok[0]; };
    /* 坐著的人只挑坐著做得到的，擺不出來就照平常坐著。脫外套、鞠躬才會站起來 */
    /* 一開場的樣子：拍桌、打巴掌要從還沒打的時候開始，不然這個 cut 裡只有手已經放在桌上，沒有「拍」的那一下 */
    const ready = (m, does, up) => { const k = act(m, does, up); return /^(slam|slap)/.test(k || "") ? "" : k; };
    const act = (m, does, up) => { const l = (does || []).filter((k) => poses(m).includes(k)), sat = (k) => /^sit/.test(k); return !m.sit ? l[0] : up ? l.find((k) => !sat(k)) : l.find(sat) || l.find((k) => /^(jacket|bow)/.test(k)); };
    /* 這個人該往哪裡看：回傳 here 給的位置、{ side: 畫面的左右 }，或 null（照平常的樣子）。ids 是畫面裡有誰 */
    const aim = (c, id, end, ids, here) => {
      const { line, listen } = gaze(c, id, end);
      if (!line) return null;
      if (listen) return line.face === "cam" || partner(line, ids, (x) => (x === id ? "me" : ids.includes(x) && "other")) !== "me" ? null : /^off/.test(line.face) ? { side: line.face[3] } : here(line.who);
      return line.face === "mate" ? partner(line, ids, here) : /^(left|right)$/.test(line.face) ? { side: line.face[0] } : null;
    };
    /* 兩個人擠在同一個位置，畫的時候有一個會讓開半步：真的擺一次才知道誰在哪一邊。其他的照站位表就知道 */
    const footOf = (p) => { const m = mark(p.mark); return m.sit && !/^sit/.test(p.pose) && m.up ? m.up : m.at; }, laid = new Map(), feet = (l, C) => {
      if (!l.some((p, i) => l.some((q, j) => j < i && far(p.mark, q.mark) < 0.4))) return l.map(footOf);
      const key = JSON.stringify([C.id, l]);
      if (!laid.has(key)) laid.set(key, ((cast) => (K.S.rooms ? SD.ST.scene(K.S, cast, C, "L1", true) : K.scene(cast, C, scene.light || "L1")))(l.map((p) => ({ ...p, who: { height: tall(p.who), sex: sexOf(p.who) || "F", hair: "short", build: {} } }))).spots.map((s) => s.head));
      return laid.get(key);
    };
    /* 講話的人看對方、對方看他：身體照站位的方向，頭轉過去。差不到 40 度的不用轉，轉了鏡頭就看不到臉的也不轉。was 是那一刻每個人在哪裡 */
    const both = (m, key) => [key + "_l", key + "_r"].filter((k) => poses(m).includes(k));                 /* 手上有事也能轉頭的姿勢 */
    const heads = (l, was, c, end) => {
      const C = cams.find((x) => x.id === c.cam) || cams[0], ids = l.map((p) => p.who); let at = null;
      const foot = (id) => (at = at || feet(l, C))[ids.indexOf(id)], here = (id) => { if (ids.includes(id)) return foot(id); const q = was.get(id); return q && !q.out && q.mark && (mark(q.mark).room || "") === room(C.id) ? footOf(q) : null; };
      return l.map(({ turn, eye, ...p }) => {
        const m = mark(p.mark), mine = LEVEL.has(p.pose) ? null : both(m, p.pose), to = (!mine || mine.length > 0) && (turn ? { side: turn } : (eye && here(eye)) || aim(c, p.who, end, ids, here));
        if (!to) return p;
        const me = foot(p.who), B = SD.PV.basis(C), k = to.side === "r" ? 2 : -2, pt = to.side ? [me[0] + B.r[0] * k - B.f[0] * 0.6, me[1] + B.r[1] * k - B.f[1] * 0.6] : to;
        const want = (Math.atan2(me[0] - pt[0], pt[1] - me[1]) * 180) / Math.PI - m.yaw, head = (key) => { const q = K.pose(key); return q.hy + q.twist; }, miss = (key) => Math.abs(turnBy(want - head(key))), face = (key) => Math.abs(SD.PV.toward(C, me, m.yaw + head(key))), sat = /^sit/.test(p.pose);
        const best = miss(p.pose) > 40 && poses(m).filter((key) => (mine ? mine.includes(key) : HEADS.has(key)) && /^sit/.test(key) === sat && face(key) <= Math.max(100, face(p.pose))).sort((a, b) => miss(a) - miss(b))[0];
        return best && miss(best) < miss(p.pose) - 10 ? { ...p, pose: best } : p;
      });
    };
    /* 整場講話都看不到表情的人：臉太小，或一直背對鏡頭。有一句看得清楚就不提，只講一句的路人也不提。一個機位講一次。
       all 是整場改用哪個機位，講話的人臉都看得清楚（最多請一個站著的人換位置）；沒有這種機位，每個人的 try 是拍他拍得清楚的機位 */
    const like = (p) => ({ ...p, who: { height: tall(p.who), sex: sexOf(p.who) || "F", hair: "short", build: {} } }), clear = (C, who, x) => K.sees(C.id, x.id) && SD.PV.faces(K.S, [like({ who, mark: x.id, pose: x.sit ? "sit" : "stand" })], C, ratio)[0] === "";
    /* 他在那裡，還有哪個機位拍得到：臉看得清楚的排前面 */
    const others = (cam, who, spot, up) => cams.filter((C) => C.id !== cam && K.sees(C.id, spot) && K.head(C.id, spot, mark(spot).sit && !up ? 0 : tall(who))).map((C) => [C.id, clear(C, who, mark(spot))]).sort((a, b) => b[1] - a[1]).map((x) => x[0]);
    const faint = () => {
      const rows = new Map(), out = [];
      for (const c of scene.cuts) {
        const C = cams.find((x) => x.id === c.cam) || cams[0], l = SD.linesIn(scene.lines, c.in, c.out).filter((x) => x.kind === "say" && x.who && !x.face.startsWith("off")), cast = c.block.last.filter((p) => l.some((x) => x.who === p.who));
        if (cast.length) SD.PV.faces(K.S, cast.map(like), C, ratio).forEach((why, i) => { const p = cast[i], r = rows.get(p.who) || { who: p.who, mark: p.mark, sat: /^sit/.test(p.pose), said: new Set(), looks: [] }; l.filter((x) => x.who === p.who).forEach((x) => r.said.add(x.id)); r.looks.push({ cut: c.id, cam: C.id, why }); rows.set(p.who, r); });
      }
      /* 換了機位，沒寫位置的人會跟著換地方站：整場真的重排一次，講話的人臉都看得清楚才建議 */
      const works = (a, from) => !SD.stage({ ...scene, lines: raw.map((l) => ({ ...l })), cuts: scene.cuts.map((c) => ({ ...c, cam: a.cam })) }, a.who ? acts.map((x) => ({ ...x, text: x.text.split(short(mark(from))).join(short(mark(a.mark))) })) : acts, people, K, alias, ratio, true).some((x) => x.faint || x.half || x.none || x.moved);
      for (const r of rows.values()) {
        const bad = r.looks.filter((x) => x.why === "small" || x.why === "back");                      /* 頭在畫面外的，前面已經講過了（half） */
        if (r.said.size < 2 || !bad.length || r.looks.some((x) => !x.why)) continue;
        const { cut, cam } = bad[0], one = { who: r.who, mark: r.mark, why: bad.filter((x) => x.why === "small").length * 2 >= bad.length ? "small" : "back", try: trial ? [] : cams.filter((C) => clear(C, r.who, mark(r.mark))).map((C) => C.id) };
        const o = out.find((x) => x.cam === cam); if (o) o.faint.push(one); else out.push({ cut, cam, faint: [one] });
      }
      if (trial) return out;
      const all = [...rows.values()], used = all.map((r) => r.mark);
      for (const o of out) o.all = cams.filter((C) => (C.room || "") === room(o.cam)).map((C) => {
        const off = all.filter((r) => !clear(C, r.who, mark(r.mark))); if (!off.length) return { cam: C.id };
        const to = off.length === 1 && !off[0].sat && K.marks(C.id).filter((x) => !x.sit && !used.includes(x.id) && clear(C, off[0].who, x)).sort((a, b) => far(a.id, off[0].mark) - far(b.id, off[0].mark))[0];
        return to ? { cam: C.id, who: off[0].who, mark: to.id } : null;
      }).filter(Boolean).sort((a, b) => !!a.who - !!b.who).find((a) => works(a, a.who && all.find((r) => r.who === a.who).mark)) || null;
      return out;
    };
    let last = null;
    /* 先把每個 cut 裡誰動了、誰講話讀出來，再照順序走 */
    const beats = scene.cuts.map((c) => {
      const said = SD.linesIn(scene.lines, c.in, c.out).filter((l) => l.who && l.kind !== "room"), talk = said.filter((l) => !l.face.startsWith("off")).map((l) => l.who), mind = said.filter((l) => l.face === "offm").map((l) => l.who);      /* mind：在心裡講話的人，人在畫面裡，嘴巴不動 */
      const moves = acts.filter((x) => { const m = x.at + x.dur / 2; return m >= c.in && m < c.out; }).flatMap((x) => { const r = read(x.text, names, spots, sexOf, last); last = r.last; return r.moves.map((m) => ({ ...m, t0: x.at, sec: x.dur, lead: Math.max(0, Math.min(SD.secOf(m.pre || ""), x.dur - 0.5)), fast: /衝|跑|奔|撲/.test(x.text), at: x.at + x.dur / 2, side: m.side || (m.go && !m.from && ((order.filter((l) => l.who === m.who && l.at < x.at).pop() || {}).face || "").match(/^off[lr]$/) || [""])[0].slice(3) })); });      /* 剛剛在畫面外左邊出聲的人，走進來就是從左邊進來 */
      return { talk, moves, seen: [...new Set([...moves.map((m) => m.who), ...talk, ...mind])] };
    });
    const tell = () => log && scene.cuts.forEach((c, n) => log.push(...beats[n].moves.map((m) => ({ cut: c.id, who: m.who, t0: m.t0, sec: m.sec, from: m.from || m.was || "", to: (m.gone ? m.exit : m.to) || "", side: m.side || "", go: !!(m.go || m.from || m.gone), lead: m.lead, early: m.early, fast: m.fast, does: m.does.length > 0 || !!m.turn || !!m.sit || !!m.rise, pose: m.pose || "", once: BRIEF.has(m.pose) || ONCE.has(m.pose) }))));
    /* 從門口、電梯出來的，還有衝進來的，一開始不在畫面裡。從桌子右邊走過來的，是本來就站在那裡 */
    const comes = (m) => !!m && !m.gone && (m.from ? /門|入口|電梯/.test(short(mark(m.from))) : m.go && !m.rise);
    /* 同一個機位從這個 cut 開始，連著拍到哪個 cut 為止 */
    const until = (n) => { let k = n; while (scene.cuts[k + 1] && scene.cuts[k + 1].cam === scene.cuts[n].cam) k++; return k; }, starts = (n) => !n || scene.cuts[n - 1].cam !== scene.cuts[n].cam;
    /* 自己拍的照片：誰在、坐著還是站著。同一個人從頭到尾都在同一個地方，不會多一個人進來就跳位 */
    const hides = (id, n) => { const l = beats.slice(0, until(n) + 1).flatMap((b) => b.moves).filter((m) => m.who === id); return l.length > 0 && l.every((m) => m.away); };      /* 到這裡為止都在畫面外 */
    const snap = new Map(), onPhoto = (n, c) => {
      const { talk, moves } = beats[n], able = (does, sat) => (does || []).find((k) => SD.PV.ANY.includes(k) && (sat ? /^sit/ : /^(?!sit)/).test(k)), still = (id, sat) => (sat ? "sit" : says(c, id) ? "stand_talk" : "stand");
      if (starts(n)) {
        snap.clear();
        for (let k = n; k <= until(n); k++) for (const id of beats[k].seen) if (!snap.has(id) && snap.size < 3 && !hides(id, n)) { const m = beats[k].moves.find((x) => x.who === id), sat = !!m && m.sat && !m.sit; snap.set(id, { in: !comes(m) && !(m && m.away), sat, side: comes(m) ? m.side : "", pose: (k === n && m && able(m.does, sat)) || "" }); }
        const row = { l: -1, r: 1 };
        [...snap.values()].sort((a, b) => (row[a.side] || 0) - (row[b.side] || 0)).forEach((p, k) => { p.x = SD.SPREAD[snap.size - 1][k]; });
      }
      const shot = () => [...snap].filter(([, p]) => p.in).map(([who, p]) => ({ who, pose: p.pose || still(who, p.sat), x: p.x })), first = shot();
      for (const m of moves) { const p = snap.get(m.who); if (!p) continue; const sat = m.rise ? false : m.sat || (p.sat && !m.go), does = able(m.does, sat); snap.set(m.who, { ...p, in: !m.gone && !m.away, sat, pose: does && !(BRIEF.has(does) && says(c, m.who)) ? does : "" }); }
      const last = shot(), all = [...new Set([...talk, ...first.map((p) => p.who), ...last.map((p) => p.who)])].filter((id) => snap.has(id));
      c.who = all;
      const turned = (l, end) => l.map((p) => { const to = ["stand", "stand_talk", "sit"].includes(p.pose) && aim(c, p.who, end, l.map((q) => q.who), (id) => l.find((q) => q.who === id)); return to && to !== p ? { ...p, turn: (to.side ? to.side === "r" : to.x > p.x) ? "fr" : "fl" } : p; });
      for (const l of SD.linesIn(scene.lines, c.in, c.out)) if (l.kind === "say" && !l.face.startsWith("off") && hides(l.who, n)) l.face = (moves.concat(beats.flatMap((b) => b.moves)).find((m) => m.who === l.who && m.side) || {}).side === "r" ? "offr" : "offl";
      c.block = { first: turned(first, false), last: turned(last, true) };
    };
    for (const [n, c] of scene.cuts.entries()) {
      const cam = c.cam || (cams[0] || {}).id, off = new Set(), { talk, moves, seen } = beats[n];
      if (!K) { onPhoto(n, c); continue; }
      const sees = (id) => K.sees(cam, id), at = (p) => !p.out && p.mark && sees(p.mark), on = (id, not) => [...now].find(([who, p]) => who !== not && !p.out && p.mark && far(p.mark, id) < 0.4);      /* 誰站在那裡。兩個位置離不到 40 公分算同一個 */
      const spare = (sit) => { const l = K.spare(cam); return (sit && [...l, ...K.marks(cam).map((m) => [m.id])].find(([id]) => mark(id).sit && !on(id) && sees(id))) || l.find(([id]) => !on(id) && sees(id)) || l.find(([id]) => !on(id)) || l[0]; };
      /* 位子上已經坐了人，後來的站在旁邊 */
      const taken = (q, id) => { const by = q.sit && on(q.id, id); return !!by && !by[1].up; };
      /* 從畫面左邊來的，站在別人旁邊也站左邊。記的是棚裡的方向（幾度），換機位才不會跳到另一邊 */
      const wayOf = (side) => { const c = cams.find((x) => x.id === cam); if (!side || !c) return undefined; const r = SD.PV.basis(c).r; return (Math.round((Math.atan2(r[1], r[0]) / Math.PI) * 180) + (side === "l" ? 540 : 360)) % 360; };
      /* 只寫「第一張桌」：挑那一桌空的位子，已經坐在那裡的不動。「坐到她對面、旁邊」：找她正對面的椅子，旁邊就先找跟她同一邊的，兩人桌只有對面那張也可以；背對背的不算 */
      const pick = (m) => {
        const p = m && now.get(m.who), at = p && !p.out ? p.mark : "", open = (x) => !on(x, m.who), best = (l, ok = m.next ? () => true : open) => { const fit = l.filter((x) => !!mark(x).sit === !!m.chair), k = fit.length ? fit : l; return k.includes(at) ? at : k.find((x) => ok(x) && sees(x)) || (m.same ? m.to : k.find(ok)) || k[0]; };
        if (!m || !(m.any || m.left || (m.near && m.chair && !m.to))) return m;
        if (m.any || m.left) { const to = m.any ? best(m.any) : m.to; return { ...m, to, from: m.left ? (m.left.includes(at) ? at : m.left.find(open) || m.from) : m.from, seat: m.seat && to }; }
        const q = now.get(m.near), h = q && !q.out && mark(q.mark); if (!h) return m;
        const way = (x) => Math.abs(turnBy((Math.atan2(h.at[0] - x.at[0], x.at[1] - h.at[1]) * 180) / Math.PI - h.yaw)), turned = (x) => Math.abs(turnBy(x.yaw - h.yaw)) > 90, face = (x) => way(x) < 60 && turned(x);
        const l = marks.filter((x) => x.sit && x.id !== h.id && (x.room || "") === (h.room || "") && open(x.id) && far(x.id, h.id) < (m.opp ? 2.5 : 1.8) && (!h.sit || face(x) || (!m.opp && Math.abs(way(x) - 90) < 46 && !turned(x)))).sort((x, y) => (m.opp ? 0 : face(x) - face(y)) || far(x.id, h.id) - far(y.id, h.id)), to = (l.find((x) => x.id === at) || l[0] || {}).id;
        return to ? { ...m, to, near: "" } : m;
      };
      const seat = (id, m) => { const [mk, pose] = spare(m && m.chair && !m.stand && !m.rise), up = taken(mark(mk), id); now.set(id, { mark: mk, up, pose: (!up && pose) || rest(mark(mk), says(c, id), up), guess: true }); };
      /* 已經在場的人，換到一個拍不到他那裡的機位，又有事要做：移到最近、看得到臉的空位。站著的還是站著，不會變成坐在主播位上。
         他的位置是劇本講好的：只能換到同一種位置，換了提醒一聲；沒有就留在原地，後面會講這個機位拍不到 */
      const shift = (id, p) => {
        const stood = !/^sit/.test(p.pose), cost = (x) => far(x.id, p.mark) + (!!x.sit === stood ? 1.5 : 0) + (K.head(cam, x.id, stood ? tall(id) : 0) ? 0 : 1), q = K.marks(cam).filter((x) => sees(x.id) && !on(x.id, id) && (p.guess || kin(x.id, p.mark))).sort((a, b) => cost(a) - cost(b))[0];
        if (!q) return;
        const up = !!q.sit && stood;
        if (!p.guess) notes.push({ cut: c.id, who: id, mark: p.mark, cam, moved: q.id });
        now.set(id, { mark: q.id, up, pose: rest(q, says(c, id), up), guess: true });
      };
      const dull = (who, x) => (clear(cams.find((C) => C.id === cam) || cams[0], who, x) ? 0 : 0.8);      /* 站那裡看不看得到臉：看不到的當作遠 80 公分 */
      /* 走進來了，沒說停在哪個位置，或說「走到主播旁邊」。先挑站著、空著、頭在畫面裡的位置，離他要找的人最近（說了「旁邊」就要一步以內），差不多近的挑不會背對鏡頭的；
         沒有就站到那個人旁邊，畫的時候會讓開半步。回傳 [位置, 是不是擠在別人旁邊] */
      const enter = (m) => {
        const all = K.marks(cam).filter((x) => sees(x.id)), free = all.filter((x) => !on(x.id, m.who)), who = now.get(m.near || m.by), w = who && !who.out && sees(who.mark) ? who.mark : "", to = w || m.from;
        const mid = to ? K.side(cam, to) : 0, wrong = (x) => (m.side && (K.side(cam, x.id) < mid) !== (m.side === "l") ? 1 : 0), cost = (x) => (to ? far(x.id, to) : 0) + dull(m.who, x), close = (x, y) => wrong(x) - wrong(y) || cost(x) - cost(y), good = free.filter((x) => !x.sit && K.head(cam, x.id) && !(m.near && w && (far(x.id, w) > 1.2 || x.id === m.from || wrong(x)))).sort(close)[0];      /* 從門口走到他旁邊，就不能還站在門口 */
        if (m.lean && w) return [w, true];                                                            /* 湊到耳邊：就站在他旁邊 */
        if (good) return [good.id, false];
        const full = w || (all.find((x) => on(x.id, m.who)) || {}).id;
        return full ? [full, true] : [(free.sort((x, y) => !!x.sit - !!y.sit || close(x, y))[0] || {}).id || (spare() || [])[0], false];
      };
      /* 要去的地方已經有人：那個人的位置是猜的就讓開（站到剛空出來的地方）。不是猜的，一步以內有空位就站那裡，沒有就跟他擠同一個位置，畫的時候會讓開半步。
         不要派到遠的空位去，不然插隊的客人會跑去坐在行員的椅子上 */
      const room2 = (to, id, left, side) => {
        const by = on(to, id), wrong = (m) => (side && (K.side(cam, m.id) < K.side(cam, to)) !== (side === "l") ? 1 : 0);
        if (!by) return to;
        if (by[1].guess) { const free = left && left !== to && !on(left, id) ? left : (K.marks(cam).filter((m) => far(m.id, to) >= 0.4 && !on(m.id, id)).sort((a, b) => far(a.id, to) - far(b.id, to))[0] || {}).id; if (free) { const up = !!mark(free).sit && !/^sit/.test(by[1].pose); now.set(by[0], { ...by[1], mark: free, up, pose: rest(mark(free), says(c, by[0]), up) }); return to; } }
        const near = K.marks(cam).filter((m) => sees(m.id) && !m.sit && !on(m.id, id) && far(m.id, to) < 1.2).sort((a, b) => wrong(a) - wrong(b) || far(a.id, to) + dull(id, a) - far(b.id, to) - dull(id, b))[0];
        return near && !(dull(id, near) && !mark(to).sit && !dull(id, mark(to))) ? near.id : to;      /* 空位只拍得到背影、跟他擠反而看得到臉的，就擠：走上講台找老師，不要站到黑板前 */
      };
      const beside = (id, m, later) => { const [k, by] = enter(m), q = mark(k), up = q.sit && (by || taken(q, id)); now.set(id, { mark: k, up, way: by ? wayOf(m.side) : undefined, pose: (!later && ready(q, m.does, up)) || rest(q, !later && says(c, id), up) }); };
      /* 這個人本來在哪裡。b 是他出現的那一段，還沒輪到（later）就先站好、不做動作 */
      const settle = (id, b, later) => {
        const m = pick(b.moves.find((x) => x.who === id)); let p = now.get(id);
        if (p && starts(n) && m && m.to && m.to !== p.mark && sees(m.to) && !(m.from || m.go || m.sit || m.gone || m.away)) { now.delete(id); p = null; }      /* 換了機位才講他「坐在」哪裡、「在」哪裡：一開始就在那裡，不是走過去的 */
        if (!p) {
          if (m && m.away) { if (!later) now.set(id, { mark: "", pose: "", out: true, side: m.side }); return; }
          if (comes(m)) { if (!later) now.set(id, { mark: m.from || m.to || "", pose: "", out: true, side: m.side }); return; }
          const to = m && (m.from || (!m.rise && m.to) || m.exit);
          if (!to && m && m.near) return beside(id, m, later);      /* 「在主播旁邊翻稿子」 */
          if (!to) return seat(id, m);                                                                   /* 沒說在哪裡：本來就在位子上 */
          const q = mark(sees(to) ? room2(to, id, "", m && m.side) : to), line = !later && !m.from && says(c, id), up = !!q.sit && (taken(q, id) || !!m.stand);
          now.set(id, { mark: q.id, up, pose: (!later && !m.from && ready(q, m.does, up)) || rest(q, line, up) });
        } else if (!p.out && !at(p)) {      /* 有做動作卻拍不到，或換到隔壁那間了：走過來的從外面進來，其他的移到這個機位拍得到的地方 */
          const away = room(cam) !== ((mark(p.mark) || {}).room || "");
          if (!m ? !away : m.from || m.to || m.gone) return;
          if (m && m.near && !comes(m)) beside(id, m, later); else if (away || (p.guess && /^sit/.test(p.pose))) seat(id, m); else if (!comes(m)) shift(id, p); else if (!later) now.set(id, { ...p, out: true, side: m.side });
        }
      };
      /* 剛換機位：這個機位連著拍的幾個 cut 會用到誰，沒說是走進來的，就是一開始就在，不會到第二個 cut 才憑空冒出來。有講位置的先站，沒講的再補空位 */
      const run = new Map(seen.map((id) => [id, [beats[n], false]]));
      if (starts(n)) for (let k = n + 1; k <= until(n); k++) for (const id of beats[k].seen) if (!run.has(id)) run.set(id, [beats[k], true]);
      const told = ([id, [b]]) => { const m = b.moves.find((x) => x.who === id); return !!(m && (m.from || m.to || m.exit)); };
      for (const [id, [b, later]] of [...run].sort((x, y) => told(y) - told(x))) settle(id, b, later);
      const shot = () => [...now].filter(([, p]) => at(p)).map(([who, p]) => ({ who, mark: p.mark, pose: p.pose, ...(p.way === undefined ? {} : { way: p.way }), ...(p.turn ? { turn: p.turn } : {}), ...(p.eye ? { eye: p.eye } : {}) }));
      const hush = () => { for (const [id, p] of now) if (p.pose === "stand_talk" && !says(c, id)) now.set(id, { ...p, pose: rest(mark(p.mark), null, p.up) }); };      /* 話講完了就不要再擺成在講話 */
      if (starts(n)) hush();
      const first = shot(), before = new Map(now), log = [];                                                 /* log：誰在這個 cut 的什麼時候進來、出去 */
      for (const step of moves) {
        const m = pick(step), p = now.get(m.who);
        step.was = p.out ? "" : p.mark;                                            /* 從哪裡走過來的（看分鏡用） */
        log.push([m.who, m.at, !!p.out, p]);
        if (p.mark && !p.out) step.pose = act(mark(p.mark), m.does, p.up);          /* 做了什麼姿勢（看分鏡用）：要走掉的，在原地做完才走 */
        if (m.gone || m.away) { now.set(m.who, { ...p, out: true, side: m.side || (m.away ? p.side : m.exit ? (K.side(cam, m.exit) > 0 ? "r" : "l") : "") }); continue; }
        let to = m.to || p.mark, by = false;
        if (!m.to && (m.go || (m.lean && m.near)) && (m.near || p.out || !p.mark || (m.from && p.mark === m.from))) { const [k, side] = enter(m); if (k) { to = k; by = side; } }
        if (!mark(to)) continue;
        const bound = !m.to && !by && (m.does || []).find((k) => BOUND.has(k)), spot = bound && !poses(mark(to)).includes(bound) && K.marks(cam).filter((x) => sees(x.id) && poses(x).includes(bound) && !on(x.id, m.who) && far(x.id, to) < 2.5).sort((a, b) => far(a.id, to) - far(b.id, to))[0];
        if (spot) to = spot.id;                                                    /* 「轉身擦黑板」：從講台走到黑板前面 */
        if (!by && (to !== p.mark || p.out)) to = room2(to, m.who, p.out ? "" : p.mark, m.side);
        const q = mark(to), up = q.sit ? (by || m.rise || m.stand || taken(q, m.who) ? true : m.sit || to !== p.mark ? false : !!p.up) : false, line = says(c, m.who);
        /* 「她愣住」「她沒動」沒說換動作，手上正在滑手機、打字的就還在做 */
        const was = p.does || "", low = q.sit && !up, same = to === p.mark && !!p.up === !!up, tel = TEL.test(was);
        /* 手上拿著的（手機、紙、麥克風）沒說放下，抬頭、轉頭、走開都還拿著。手機：低頭就是看它，抬頭、轉頭、走開就拿著不看 */
        const grip = (tel || CARRY.has(was)) && !p.brief && !m.drop && (!m.does.length || !!m.turn || m.down), held = !grip ? "" : !tel ? [low ? "sit_" + was.replace(/^sit_/, "") : was.replace(/^sit_/, "")].find((k) => CARRY.has(k)) : m.down || (same && !/up$/.test(was) && !m.up && !m.turn && !m.eye) ? (low ? "sit_phone" : "stand_phone") : RAISED[low ? 0 : 1];
        const still = grip ? held : !was || BRIEF.has(was) || m.does.length || m.stop || ((m.turn || m.eye) && !both(q, was).length) ? "" : same ? was : "", keep = poses(q).includes(still) ? still : "", does = (grip && keep) || act(q, m.does, up) || keep;
        step.pose = act(q, m.does, up);
        /* 動作做完才開口：最後的樣子是在講話 */
        const done = does && BRIEF.has(does) && line && line.at >= m.at - 0.1;
        if (m.seat && !mark(m.seat).sit && !notes.some((x) => x.chair && x.who === m.who && x.mark === m.seat)) notes.push({ cut: c.id, who: m.who, mark: m.seat, cam, chair: true });      /* 那裡沒有椅子 */
        /* 手機被拿走：本來拿著的人就沒有了。「抓回手機」是從拿走的那個人手上拿 */
        if (m.take && does && TEL.test(does)) for (const [id, q] of now) if (id !== m.who && TEL.test(q.pose) && (id === m.by || q.took === m.who)) now.set(id, { ...q, does: "", took: "", pose: rest(mark(q.mark), null, q.up) });
        now.set(m.who, { mark: to, up, way: by ? wayOf(m.side) : to === p.mark ? p.way : undefined, turn: line || (does && !CARRY.has(does)) ? "" : m.turn, eye: line && line.at >= m.at - 0.1 ? "" : m.eye, took: m.take && does ? m.by : "", looked: grip && !m.does.length && !m.down && p.looked !== undefined ? p.looked : m.at, glue: m.glue || (grip && !m.does.length && !!p.glue), brief: m.brief && !!does, does: does && !done ? does : "", guess: !m.to && (p.guess || p.out), pose: (!done && does) || (m.rise && !m.full && poses(q).includes("stand_desk") ? "stand_desk" : rest(q, line, up)) });
        if (m.to && !sees(m.to) && !(m.go && at(p)) && !notes.some((x) => x.who === m.who && x.mark === m.to && x.cam === cam)) notes.push({ cut: c.id, who: m.who, mark: m.to, cam, go: !!(m.from || m.go), try: others(cam, m.who, m.to, up) });      /* 本來在畫面裡、走到拍不到的地方，就是走出畫面，不用提醒 */
      }
      /* 上一個 cut 的小動作做完了，這個 cut 只有在講話：回到平常的樣子 */
      for (const [id, p] of now) if ((p.eye || p.turn) && CARRY.has(p.does) && talk.includes(id) && !moves.some((m) => m.who === id)) now.set(id, { ...p, turn: "", eye: "" });      /* 東西還拿著，要看誰就看這句是對誰講的 */
      for (const [id, p] of now) if (p.mark && !moves.some((m) => m.who === id) && (ONCE.has(p.does) || p.brief || (talk.includes(id) && (BRIEF.has(p.does) || !p.does)))) now.set(id, { ...p, does: "", brief: false, turn: "", eye: "", pose: rest(mark(p.mark), says(c, id), p.up) });
      /* 低頭看手機，講完一句還在跟人講：下一句頭就抬起來，手機還在手上。「頭也不抬」「一直滑」的照樣低著 */
      for (const [id, p] of now) if (/(^|_)phone$/.test(p.does) && !p.glue && !moves.some((m) => m.who === id && (m.away || m.does.length || m.down))) {
        const l = order.filter((x) => x.who === id && !x.face.startsWith("off") && x.at >= p.looked - 0.1 && x.at < c.out - 0.3), ids = shot().map((q) => q.who), up = RAISED[/^sit/.test(p.does) ? 0 : 1];
        if (l.length > 1 && says(c, id) === l[l.length - 1] && l[l.length - 1].face === "mate" && partner(l[l.length - 1], ids, (x) => ids.includes(x) && "here") && poses(mark(p.mark)).includes(up)) now.set(id, { ...p, does: up, pose: up });
      }
      hush();
      const end = shot(), here = [...new Set([...talk, ...first.map((p) => p.who), ...end.map((p) => p.who)])].filter((id) => first.concat(end).some((p) => p.who === id));
      /* 一個畫面最多放三個人：在講話的、在動的、心裡在講話的先，再來是上一個和下一個開口的（大家正在看他），剩下的才照順序 */
      const first3 = [...talk, ...seen, ...[order.filter((l) => l.at < c.in).pop(), order.find((l) => l.at >= c.out)].map((l) => l && l.who)], all = here.length > 3 ? [...new Set([...first3.filter((id) => here.includes(id)), ...here])] : here, some = (l) => l.filter((p) => all.indexOf(p.who) < 3);
      for (const id of new Set(talk)) if (now.has(id) && !all.includes(id)) off.add(id);
      c.block = { first: some(first), last: some(end) }; c.who = all.slice(0, 3);                    /* 拍不到人就是空景，不要塞一個人進去 */
      if (!all.length) { const lost = talk.find((id) => now.has(id) && !now.get(id).out), spot = lost && now.get(lost).mark; if (spot && !notes.some((x) => x.who === lost && x.mark === spot && x.cam === cam)) notes.push({ cut: c.id, who: lost, mark: spot, cam, none: true, try: others(cam, lost, spot, now.get(lost).up) }); }
      /* 站在這個機位拍不到的地方還做了動作：機器不會畫（home/prompt.py 的 acts 會拿掉，不然會多畫一個人），所以要講出來。劇本自己寫「畫面外」的、走掉的不用講 */
      for (const m of moves) { const p = now.get(m.who); if (p && !c.who.includes(m.who) && !m.away && !m.gone && !p.out && p.mark && !notes.some((x) => x.who === m.who && x.cam === cam && x.mark === p.mark)) notes.push({ cut: c.id, who: m.who, mark: p.mark, cam, unseen: true, try: others(cam, m.who, p.mark, p.up) }); }
      /* 拍得到身體、頭在畫面外的人在講話：講一聲，同一個位置只講一次。整個機位都只拍手的（桌面特寫）本來就是要這樣，不用講 */
      if (K.marks(cam).some((m) => K.head(cam, m.id))) for (const id of new Set(talk)) { const p = end.find((q) => q.who === id); if (p && all.includes(id) && !K.head(cam, p.mark, /^(sit|lean_in)/.test(p.pose) ? 0 : tall(id)) && !notes.some((x) => x.half && x.who === id && x.mark === p.mark && x.cam === cam)) notes.push({ cut: c.id, who: id, mark: p.mark, cam, half: true }); }
      /* 鏡頭拍不到的人在講話：那句改成畫面外，方向照他站的地方 */
      /* 還沒走進來就先出聲、走出去之後才講的，也是畫面外 */
      for (const l of scene.lines) if (now.has(l.who) && l.kind === "say" && !l.face.startsWith("off") && l.at + l.dur / 2 >= c.in && l.at + l.dur / 2 < c.out) { const next = log.find((x) => x[0] === l.who && x[1] > l.at), p = next ? next[3] : now.get(l.who); if (!off.has(l.who) && !p.out) continue; l.face = (p.side || (p.mark && K.side(cam, p.mark) > 0 ? "r" : "l")) === "r" ? "offr" : "offl"; }
      c.block = { first: heads(c.block.first, before, c, false), last: heads(c.block.last, now, c, true) };
    }
    tell();
    return K ? notes.concat(faint()) : notes;
  };
})();
