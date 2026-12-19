# hebrew-calendar-mcp 📅

שרת MCP ללוח השנה העברי: המרת תאריכים, חגים קרובים, פרשת השבוע וספירת ימים עד חג.
עובד מקומית לגמרי (בלי אינטרנט ובלי מפתח API) בעזרת הספרייה [`pyluach`](https://pypi.org/project/pyluach/).

## הכלים

| כלי | מה הוא עושה | דוגמה לשאלה |
|---|---|---|
| `convert_to_hebrew` | תאריך לועזי ← עברי (+ יום בשבוע וחג) | "איזה תאריך עברי זה 14.12.2026?" |
| `convert_to_gregorian` | תאריך עברי ← לועזי | "מתי ט״ו בשבט תשפ״ז?" |
| `get_upcoming_holidays` | חגים וצומות בטווח ימים | "אילו חגים יש בחודשיים הקרובים?" |
| `get_parasha` | פרשת השבוע לשבת הקרובה | "מה פרשת השבוע?" |
| `days_until` | כמה ימים עד חג או תאריך | "כמה זמן נשאר לפורים?" |

## מבנה הפרויקט

```
main.py              # שכבת MCP: הגדרת הכלים (FastMCP) + ה-descriptions שהמודל קורא
calendar_service.py  # הלוגיקה עצמה, בלי שום קשר ל-MCP
models.py            # Pydantic: ולידציה של קלט, ErrorCode, ומעטפת תשובה אחידה
utils.py             # עזרים טהורים: ניקוי שמות, פענוח תאריכים, טבלאות חודשים וחגים
tests/               # 54 טסטים (pytest)
pyproject.toml       # תלויות, מטא-דאטה, הגדרות pytest ו-ruff
mcp.example.json            # דוגמת config ל-Claude Desktop / Cursor / Claude Code
.vscode/mcp.example.json    # דוגמת config ל-VS Code (GitHub Copilot)
```

כל כלי מחזיר את אותו מבנה:

```json
{ "ok": true,  "data": { ... }, "error": null }
{ "ok": false, "data": null, "error": { "code": "AMBIGUOUS_MONTH", "message": "...", "hint": "..." } }
```

קודי השגיאה מוגדרים כ-Enum (`ErrorCode` ב-`models.py`):

| קוד | מתי |
|---|---|
| `VALIDATION_ERROR` | קלט לא עבר ולידציה (פורמט תאריך, טווח מספרים) |
| `UNKNOWN_MONTH` | שם חודש לא מוכר |
| `AMBIGUOUS_MONTH` | "אדר" בשנה מעוברת: צריך לשאול אם א׳ או ב׳ |
| `INVALID_DATE` | תאריך שלא קיים, למשל ל׳ טבת |
| `UNKNOWN_TARGET` | `days_until` קיבל משהו שאינו תאריך ואינו חג מוכר |
| `INTERNAL_ERROR` | באג לא צפוי (נרשם ב-stderr; חריגה גולמית אף פעם לא יוצאת החוצה) |

## התקנה

דרישות: Python 3.11 ומעלה, ו-Node.js (רק בשביל MCP Inspector).

```bash
python -m venv venv
venv\Scripts\activate          # Windows (CMD)
# source venv/bin/activate     # macOS / Linux
pip install -e ".[dev]"        # מתוך pyproject.toml, כולל pytest ו-ruff
# או: pip install -r requirements-dev.txt
```

> הפרויקט משתמש ב-`mcp` גרסה 1.x (שבה המחלקה נקראת `FastMCP`), כמו בשיעור.
> בגרסה 2.x היא שונתה ל-`MCPServer`, ולכן התלות היא `mcp<2`.

**אם ההתקנה בתוך ה-venv נכשלת** עם `Could not find a version ... (from versions: none)`:
זה קרה בפיתוח עם ה-Python של Microsoft Store, שבו ה-venv לא הצליח להוריד חבילות.
הפתרון: להתקין בלי venv (`python -m pip install -r requirements-dev.txt`), ולהשתמש בנתיב
המלא של הפייתון הכללי בקובץ ה-config. את הנתיב מקבלים כך (מחוץ ל-venv):

```bash
python -c "import sys; print(sys.executable)"
```

## הרצת הטסטים ובדיקת סגנון

```bash
python -m pytest     # 54 טסטים
ruff check .         # סגנון ושגיאות נפוצות
```

הטסטים לא צריכים רשת, קבצים או הגדרות מיוחדות.

| קובץ | מה נבדק |
|---|---|
| `test_utils.py` | ניקוי שמות (גרש/גרשיים/רווחים), שנה מעוברת, פענוח תאריכים |
| `test_calendar_service.py` | המרות, אדר בשנה מעוברת ורגילה, ל׳ בחודש של 29 יום, חג רב-יומי כרשומה אחת, ישראל מול חו״ל, פרשה בשבת של חג, `days_until` באמצע חג, תאריך בעבר, ושגיאות |
| `test_main.py` | שכבת ה-MCP: תשובה תקינה, `VALIDATION_ERROR`, וחריגה לא צפויה שהופכת ל-`INTERNAL_ERROR` ונרשמת בלוג |
| `test_mcp_integration.py` | מקצה לקצה: מריץ את `main.py` כתהליך-בן, `initialize` + `tools/list` (בודק "Use when" ו-description לכל פרמטר) + `tools/call` |

**Mocking:** כשלא שולחים תאריך, הכלים משתמשים ב"היום". בטסטים מחליפים את `utils.today()` בתאריך קבוע
(fixture בשם `frozen_today` ב-`tests/conftest.py`), כך שהתוצאות לא משתנות לפי היום שבו מריצים אותם.

## בדיקה ב-MCP Inspector

```bash
npx @modelcontextprotocol/inspector python main.py
```

Connect ← Tools ← List Tools ← בוחרים כלי ← Run Tool.

## חיבור ל-VS Code (GitHub Copilot), כפי שהודגם

מעתיקים את `.vscode/mcp.example.json` ל-`.vscode/mcp.json` (ב-VS Code המפתח נקרא `servers`):

```json
{
  "servers": {
    "hebrew-calendar": {
      "type": "stdio",
      "command": "C:/Users/YOUR_NAME/AppData/Local/Microsoft/WindowsApps/PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0/python.exe",
      "args": ["${workspaceFolder}/main.py"]
    }
  }
}
```

את `command` מחליפים בנתיב שהדפיסה הפקודה `sys.executable` (אפשר לכתוב `/` במקום `\`).

1. **Ctrl+Shift+P ← MCP: List Servers ← hebrew-calendar ← Start Server.**
   ב-**Show Output** אמור להופיע שהתגלו 5 כלים.
2. פותחים צ'אט חדש (**Ctrl+L**) ובוחרים את הסוכן **Local**.
3. שואלים, למשל: "כמה זמן נשאר לפורים, ומה פרשת השבוע?"
4. ה-Host מבקש אישור לפני כל כלי (**Allow Once**). זה ה-Host ששומר על המשתמשת, כמו שנלמד בשיעור.

**תוצאת ההדגמה:** Copilot הפעיל את `days_until` ואת `get_parasha` ושילב את שתי התוצאות לתשובה אחת:
פורים בעוד 94 ימים (23.3.2027, י״ד אדר ב׳ תשפ״ז), ופרשת השבוע ויגש.

## חיבור ל-Hosts אחרים

הקוד של השרת לא משתנה. משתנה רק קובץ ההגדרות של ה-Host.

**Claude Desktop:** ב-**Settings ← Developer ← Edit Config** מוסיפים את התוכן של `mcp.example.json` (בקובץ הזה צריך `\\` כפולים):

```json
{
  "mcpServers": {
    "hebrew-calendar": {
      "command": "C:\\path\\to\\python.exe",
      "args": ["C:\\path\\to\\hebrew-calendar-mcp\\main.py"]
    }
  }
}
```

ואז סוגרים את Claude Desktop **לגמרי** (גם מה-tray) ופותחים מחדש.

**Claude Code:** קובץ `.mcp.json` בשורש הפרויקט, באותו מבנה `mcpServers`, או:

```bash
claude mcp add hebrew-calendar -- /path/to/python /path/to/main.py
```

## החלטות עיצוב (קשורות לעקרונות מהשיעור)

- **‏description כ-prompt:** לכל כלי יש מה / Use when / פרמטרים / מה חוזר / שגיאות. לכל פרמטר יש גם description משלו ב-inputSchema.
- **המודל ממיר, השרת בודק:** השרת מקבל רק `YYYY-MM-DD` ושנה כמספר (5787). ה-description מורה למודל להמיר בעצמו "14/12/2026" או "תשפ״ז", ואם הוא שוכח, הוא מקבל `VALIDATION_ERROR` עם hint ומתקן.
- **שאלה במקום ניחוש:** "אדר" בשנה מעוברת מחזיר `AMBIGUOUS_MONTH`, וה-hint מורה למודל לשאול את המשתמשת אם הכוונה לאדר א׳ או לאדר ב׳.
- **הגבלת גודל תוצאה:** `days_ahead` עד 366 ו-`max_results` עד 30. חג של כמה ימים (פסח, חנוכה) מוחזר כרשומה אחת עם `start` ו-`end`, ולא כרשומה לכל יום.
- **ברירת מחדל: ישראל.** חגים של יום אחד ופרשות לפי מנהג ארץ ישראל. אפשר לשלוח `israel=false` לחו״ל.
- **בלי `print`:** כל הלוגים נכתבים ל-stderr דרך `logging`.
- **הפרדת שכבות:** `main.py` (MCP) ← `calendar_service.py` (לוגיקה) ← `utils.py` (עזרים). הלוגיקה לא מכירה את MCP, ולכן אפשר לבדוק אותה בפייתון רגיל.
- **חג שקורה עכשיו:** `days_until("פסח")` באמצע פסח מחזיר `ongoing: true`, באיזה יום של החג אנחנו, ומתי פסח הבא, במקום "0 ימים" מטעה.
- **אבטחה:** השרת לא מריץ פקודות מערכת, לא ניגש לקבצים או לרשת ולא צריך סודות. כל החישובים מקומיים ומיידיים, ולכן אין צורך ב-timeout.
- **קבצי config אישיים ב-`.gitignore`:** `.vscode/mcp.json` ו-`.mcp.json` מכילים נתיבים מהמחשב שלך, ולכן רק קבצי ה-`*.example.json` נכנסים ל-Git.

## עמידה בדרישות המשימה

| דרישה | איפה |
|---|---|
| שרת FastMCP שרץ ב-stdio | `main.py` (`mcp.run()`) |
| לפחות 3 כלים בשמות `verb_noun` | 5 כלים |
| ‏description לכל כלי: מה, Use when, פרמטרים, מה חוזר | `main.py`, ונבדק ב-`test_tools_list` |
| ‏Type hints + ולידציה ב-Pydantic | `main.py` + `models.py` |
| שגיאות מובנות (`ok / error.code / hint`) | `models.py` (`ToolResult` + Enum בשם `ErrorCode`) |
| הגבלת גודל תוצאות | `days_ahead` ≤ 366, `max_results` ≤ 30 |
| בלי `print`, לוגים ל-stderr | `logging` ב-`main.py` |
| טסטים | `tests/` (54 טסטים, כולל mocking של "היום") |
| נבדק ב-MCP Inspector | ✍ להריץ ולצרף צילום מסך |
| מחובר ל-Host עם הדגמה חיה | ✅ VS Code + GitHub Copilot (ראו "חיבור ל-VS Code") |
| ‏README עם קטע config להעתקה | הקובץ הזה + `mcp.example.json` + `.vscode/mcp.example.json` |

## מגבלות

- ימים לאומיים (יום העצמאות, יום הזיכרון) לא נכללים.
- אין זמני היום (הדלקת נרות, שקיעה), כי אלה דורשים מיקום גאוגרפי.
