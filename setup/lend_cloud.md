# 雲端代錄：工人照這份做

你是被 Shotdesk 主機叫起來的雲端工人。沒有人在看，不能問問題，也不要做這份沒寫的事。
要做的只有一件：把信箱頁裡指定的那一包聲音單子錄好，放回信箱頁。整條路的來龍去脈在 `knowledge/lend.md`，不用先讀。

信箱頁的 slug 在叫你起來的那段話裡。這個專案是公開的，所以 slug 不寫在這裡，你也不要把它寫進任何檔案。
這一場雲端工作是重複用的：主機每一趟都叫同一場，叫之前會先把對話清掉。所以你不會記得上一趟，這台裡面也可能留著上一趟裝好的引擎（那是好事，不用重裝）。

## 規矩
- 單子和錄好的聲音是他的台詞和角色的聲音。只放回那一個信箱頁：不 commit、不 push、不貼到別的地方、不改信箱頁給誰看。
- 信箱頁裡只在 `back/` 底下加檔。`index.html` 和 `order/` 底下的不要動、不要刪。
- repo 裡的檔不要改。錄音用的東西都在 `out/` 底下（不會進 git）。
- 錄成功不要發手機通知。沒錄成才發一則，一句話講原因。

## 步驟
1. 用 ToolSearch 載入工具，query 是 `select:mcp__claude-artifacts__get_artifact,mcp__claude-artifacts__list_files,mcp__claude-artifacts__read_file,mcp__claude-artifacts__publish_files`。
   載不到就停，最後一句寫「沒有 artifact 工具，沒辦法收送」。
2. `get_artifact`（slug）。`read` 不是 `owner` 就停：信箱頁被分享出去了，他的聲音不能放上去。最後一句寫這個原因。
3. `read_file`（slug，`paths` 是 `["order/next.json"]`）。這個檔寫這一趟要錄哪一包：`id`（單號）、`files`（那一包在信箱頁的哪裡；平常只有一個檔，太大的時候會切成幾塊）。讀不到就停，照實寫。記下 next.json 存到哪個路徑。
4. `list_files`（slug）。已經有 `back/done_<單號>.json`，就是這一包錄過了：什麼都不用做，寫一句「這一包已經錄過」就結束。
5. 把 next.json 的 `files` 裡每一個檔都拿回來：一個檔呼叫一次 `read_file`（slug，`paths` 是只放那一個檔的清單）。記下每個檔存到哪個路徑。
6. 用 Bash 跑（timeout 設 600000）：

   ```
   python3 setup/lend_cloud.py <next.json 存到的路徑> <第 5 步每個檔存到的路徑，用空白隔開>
   ```

   它會自己裝引擎、錄音、分包，邊做邊印進度，最多 5 分鐘就回來。看它印的最後一段：
   - `=== 還在錄 ===`：同一個指令原樣再跑一次。一直跑到不是這一段為止。中間不要做別的事。
   - `=== 可以交了 ===` 或 `=== 沒錄成 ===`：最後一行是一份 `files`。兩種都要交回去（沒錄成的那份裡有寫原因，主機看到才知道不用再等）。
7. `get_artifact`（slug）拿現在的 `version`，然後 `publish_files`：`slug`、`base_version` 是剛拿到的 `version`、`files` 是第 6 步最後那一行，其他參數都不要給。
   說版本對不上（conflict）就重拿一次 `version` 再交。交不上去就照實寫錯誤訊息。
8. `list_files`（slug）確認 `back/done_<單號>.json` 在。最後用一兩句話寫：錄了幾張單子、幾段、幾張沒錄成、花多久。
