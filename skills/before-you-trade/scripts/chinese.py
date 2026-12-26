"""Chinese names for the results table and the chart. A rule that is missing here is shown in English."""

SAYINGS = {
    "dip": ("跌了就買", "單日跌 20% 以上"),
    "winners": ("強者恆強", "30 天漲幅排進所有幣的前 10%"),
    "down_90": ("都跌九成了，還能跌到哪", "比歷史最高收盤價低 90% 以上"),
    "pump": ("不要追高", "單日漲 50% 以上"),
    "listing": ("新幣上市必跌", "上市交易第 7 天"),
    "cheap": ("單價不到一美分，漲的空間大", "一顆不到 0.01 美元"),
    "blue_sky": ("創新高後上面沒有壓力", "交易滿 90 天後創歷史收盤新高"),
    "rsi_low": ("RSI 低於 30 是超賣", "14 日 RSI 低於 30"),
    "rsi_high": ("RSI 高於 70 是超買", "14 日 RSI 高於 70"),
    "golden_cross": ("黃金交叉", "50 日均線向上穿過 200 日均線"),
    "death_cross": ("死亡交叉", "50 日均線向下穿過 200 日均線"),
    "macd_up": ("MACD 金叉", "MACD（12、26、9）向上穿過訊號線"),
    "bollinger": ("碰到布林通道下緣就會彈", "收盤低於 20 日均線減 2 個標準差"),
    "squeeze": ("布林收窄後會有大行情", "布林通道是 120 天來最窄"),
    "breakout": ("突破就追", "收盤創 20 天新高"),
    "three_green": ("連三紅", "連漲三天，每天至少 1%"),
    "hammer": ("錘子線是底部", "7 天跌 10% 後出現長下影線"),
    "fibonacci": ("0.618 會有支撐", "60 天內漲 50% 後，回吐超過漲幅的 61.8%"),
    "quiet_volume": ("量先價行", "成交量是平常的 3 倍，但價格變動不到 3%"),
    "funding_high": ("資金費率太高，快到頂了", "資金費率年化超過 50%"),
    "funding_negative": ("負費率會軋空", "資金費率年化低於 −50%"),
    "laggards": ("落後的幣會補漲", "比特幣漲 3% 以上，這個幣漲不到它的一半"),
    "alts_follow": ("比特幣先漲，山寨幣跟上", "比特幣單日漲 5% 以上"),
    "weekend": ("週末會跌", "週六和週日兩天（UTC）"),
    "uptober": ("十月必漲", "十月的每一天"),
    "new_moon": ("新月買、滿月賣", "新月那天買進"),
}
GROUPS = {"Proverbs": "俗語", "Indicators": "技術指標", "Patterns": "線型", "Other traders": "看別人怎麼做", "Timing": "時間"}
CHART = {
    "title": "每條說法比直接持有其他幣好多少？",
    "note": "每筆交易的百分點，方向以說法為準。線是 95% 區間，還沒有因為試了很多條而調整。",
    "fair": "公平測法", "usual": "一般測法", "works": "有效", "no": "無效",
    "better": "比其他幣好", "worse": "比其他幣差", "luck": "跨過 0，可能是運氣",
}
VERDICTS = {"Holds up": "站得住", "Hint": "有一點跡象", "No evidence": "看不出效果", "Backwards": "剛好相反", "Not enough data": "資料不夠"}
