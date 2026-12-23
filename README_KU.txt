MCH SNR PRO AUTO — XAUUSD / OANDA
================================

ئەم پڕۆژەیە وەشانی بنەڕەتیی خۆکارە بۆ شیکاری، نەک ئۆردەرکردن.
- داتای شەمەندەفەری OANDA v20 (XAU_USD) بۆ کندڵی M5 و M15
- دۆزینەوەی swing و ناوچەی SNR بە شێوەی سەرەتایی
- فلتەری ئاراستەی M15 و پشتڕاستکردنەوەی M5
- BUY / SELL / NO SIGNAL، Entry، SL و TP1-TP3
- هیچ API ـیەک بۆ ناردنی ئۆردەر نییە.

پێویستییەکان:
1) OANDA v20 account ـێک کە API access ـی هەبێت.
2) API token و account ID. ئەمانە تەنها لە سێرڤەری خۆت دابنێ؛ لە ChatGPT یان کەسێکی تر مەینێرە.
3) Python 3.11+

دامەزراندن:
  python -m venv .venv
  source .venv/bin/activate     (Windows: .venv\Scripts\activate)
  pip install -r requirements.txt
  cp .env.example .env
  # .env بکەرەوە و OANDA_TOKEN و OANDA_ACCOUNT_ID تێدا دابنێ
  uvicorn app:app --host 0.0.0.0 --port 8000

پاشان لە browser بکەرەوە:
  http://localhost:8000

بۆ بەکارهێنانی لە دەرەوەی ماڵ:
- پێویستە سێرڤەر/VPS یان hosting ـێکی HTTPS هەبێت.
- ئەم فایلانە بە تەنها لە iPhone کار ناکەن؛ backend دەبێت لە سێرڤەرێک بەردەوام بێت.
- API token لە .env لە backend دابنێ، نەک لە JavaScript یان app ـی مۆبایل.
- سەرەتا لە demo/test environment تاقی بکەرەوە.

تێبینی:
OANDA API لە هەموو وڵات و جۆری هەژمارێکدا بەردەست نییە. هەروەها instrument ـی XAU_USD دەبێت لە هەژمارەکەت بەردەست بێت. ئەگەر API access ـت نییە، ئەم پڕۆژەیە ناتوانێت خۆکارانە نرخ وەربگرێت.
