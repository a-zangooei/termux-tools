# i.sla

از سند Scribus (`.sla` یا `.sla.gz`) دو گزارش می‌سازد که برای دادن به هوش مصنوعی مناسب‌اند:

- `name.report.md`
- `name.report.json`

پیش‌نیاز: `pkg install python` (خود Scribus لازم نیست)

## استفاده

```sh
i.sla book.sla                 # هر دو گزارش، کنار فایل
i.sla book.sla -o reports/     # در پوشهٔ دیگر
i.sla book.sla -c md           # ساخت فایل‌ها + کپی (یا json)
i.sla book.sla -p md           # فقط چاپ
i.sla book.sla -n              # بدون متن سند
i.sla book.sla -r              # JSON با همهٔ ویژگی‌های خام
```

برای کپی: `pkg install termux-api` و برنامهٔ Termux:API.

## محتوا

مشخصات سند، لایه‌ها، Master Pageها، صفحه‌ها و همهٔ اشیا با مکان و اندازه (mm)،
متن به تفکیک پاراگراف و استایل (فریم‌های متصل یک بار)، جدول‌ها، استایل‌ها، فونت‌ها،
رنگ‌ها و ایرادهای احتمالی (تصویر گمشده، PPI پایین، فریم خالی و ...).

همچنین: ظاهر و رفتار اشیا (رنگ، خط، قفل، Text Flow)، لینک‌ها (Annotation)، Bookmarks،
Sections، پاورقی‌ها، Guides، استایل‌های جدول و خط، و تنظیمات PDF.

مستند رسمیِ به‌روزی از قالب SLA پیدا نشد؛ مرجع این ابزار کد ذخیره‌سازی خود Scribus است
(`scribus/plugins/fileloader/scribus150format/scribus150format_save.cpp` در
`github.com/scribusproject/scribus`). برای چیزی که گزارش نشده، `-r` همهٔ ویژگی‌های خام
اشیا، استایل‌ها و سند را به JSON اضافه می‌کند.

تصویرها نسبت به پوشهٔ فایل `.sla` جستجو می‌شوند؛ اگر پوشهٔ تصویرها را همراه سند
نیاورده باشید، «پیدا نشد» گزارش می‌شود. سرریز متن (Overflow) قابل تشخیص نیست.

آزمایش‌شده با فایل Scribus 1.6.1.

تست: `python -m unittest discover -s tests` (داخل پوشهٔ `i.sla`)
